"""Ferramenta local do Gestão Umbanda: pré-validação do A1 e envio de DPS
JÁ assinada ao ambiente de testes. Nenhum acesso à produção.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import getpass
import gzip
import http.client
import json
import os
import secrets
import ssl
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import ExtensionOID, ObjectIdentifier

CNPJ = "51512410000152"
CNPJ_OID = ObjectIdentifier("2.16.76.1.3.3")
HOST = "sefin.producaorestrita.nfse.gov.br"
PATH = "/API/SefinNacional/nfse"
NS = {"n": "http://www.sped.fazenda.gov.br/nfse", "s": "http://www.w3.org/2000/09/xmldsig#"}
LIMIT = 2_000_000


def cert_cnpj(cert):
    """OID oficial ICP-Brasil; aceita strings DER curtas de 14 dígitos."""
    try:
        names = cert.extensions.get_extension_for_oid(ExtensionOID.SUBJECT_ALTERNATIVE_NAME).value
    except x509.ExtensionNotFound:
        raise ValueError("Certificado sem identificador de CNPJ ICP-Brasil.") from None
    found = []
    for name in names.get_values_for_type(x509.OtherName):
        if name.type_id == CNPJ_OID:
            v = name.value
            if len(v) == 16 and v[0] in (4, 12, 19, 22) and v[1] == 14 and v[2:].isdigit():
                found.append(v[2:].decode("ascii"))
    if len(found) != 1:
        raise ValueError("CNPJ ICP-Brasil ausente ou ambíguo.")
    return found[0]


def check_a1(pfx, password, now=None):
    """Checagem local de titular, datas e chave; não comprova confiança/revogação."""
    if len(pfx) > LIMIT:
        raise ValueError("Arquivo A1 excede tamanho permitido.")
    try:
        key, cert, chain = pkcs12.load_key_and_certificates(pfx, password)
    except ValueError:
        raise ValueError("Não foi possível abrir o A1: confira o arquivo e a senha.") from None
    if cert is None or not isinstance(key, rsa.RSAPrivateKey) or key.key_size < 2048:
        raise ValueError("A1 sem certificado/chave RSA de pelo menos 2048 bits.")
    if cert_cnpj(cert) != CNPJ:
        raise ValueError("O A1 não pertence ao CNPJ matriz configurado.")
    if key.public_key().public_numbers() != cert.public_key().public_numbers():
        raise ValueError("Chave privada incompatível com o certificado.")
    instant = now or dt.datetime.now(dt.timezone.utc)
    if not cert.not_valid_before_utc <= instant < cert.not_valid_after_utc:
        raise ValueError("Certificado fora do período de validade.")
    try:
        usage = cert.extensions.get_extension_for_class(x509.KeyUsage).value
        if not usage.digital_signature:
            raise ValueError("Certificado não permite assinatura digital.")
    except x509.ExtensionNotFound:
        raise ValueError("Certificado sem extensão de uso da chave.") from None
    return key, cert, chain or []


def prepare_dps(xml, cert):
    """Confere escopo de testes e dados básicos; validação XSD/XMLDSig fica pendente.
    A SEFIN faz a validação criptográfica integral da assinatura recebida.
    Não assina nem cria DPS e não corrige os dados fiscais.
    """
    if len(xml) > LIMIT or b"\0" in xml or b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper():
        raise ValueError("XML inválido, inseguro ou grande demais.")
    try:
        xml.decode("utf-8")
        root = ET.fromstring(xml)
    except (UnicodeError, ET.ParseError):
        raise ValueError("DPS XML UTF-8 inválida.") from None
    def one(parent, path):
        fields = parent.findall(path, NS)
        if len(fields) != 1:
            raise ValueError("Campo ausente ou duplicado na DPS: " + path)
        return fields[0]
    def value(parent, path):
        return (one(parent, path).text or "").strip()
    if root.tag != "{"+NS["n"]+"}DPS":
        raise ValueError("O XML não é uma DPS nacional.")
    inf = one(root, "n:infDPS")
    if value(inf, "n:tpAmb") != "2":
        raise ValueError("Bloqueado: somente homologação (tpAmb=2).")
    if value(inf, "n:prest/n:CNPJ") != CNPJ:
        raise ValueError("CNPJ da DPS diferente da matriz configurada.")
    if value(inf, "n:serv/n:cServ/n:cTribNac") != "040901" or value(inf, "n:serv/n:cServ/n:cNBS") != "123019900":
        raise ValueError("Códigos do serviço não correspondem aos confirmados.")
    if inf.find("n:subst", NS) is not None:
        raise ValueError("Substituição de NFS-e bloqueada neste utilitário.")
    # Não trafegar dados de tomadores ou intermediários neste teste inicial.
    if inf.find("n:toma", NS) is not None or inf.find("n:interm", NS) is not None:
        raise ValueError("Use DPS de teste sem dados de tomador/intermediário.")
    ref = one(root, "s:Signature/s:SignedInfo/s:Reference")
    if not inf.get("Id") or ref.get("URI") != "#" + inf.get("Id"):
        raise ValueError("Assinatura não referencia a DPS.")
    value(root, "s:Signature/s:SignatureValue")
    encoded = value(root, "s:Signature/s:KeyInfo/s:X509Data/s:X509Certificate")
    try:
        signed_cert = x509.load_der_x509_certificate(base64.b64decode("".join(encoded.split()), validate=True))
    except ValueError:
        raise ValueError("Certificado da assinatura inválido.") from None
    if signed_cert.public_bytes(serialization.Encoding.DER) != cert.public_bytes(serialization.Encoding.DER):
        raise ValueError("DPS assinada com certificado diferente do A1 informado.")
    return json.dumps({"dpsXmlGZipB64": base64.b64encode(gzip.compress(xml, mtime=0)).decode("ascii")}).encode("ascii")


def tls_context(key, cert, chain):
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    # A chave temporária permanece cifrada e é removida logo após carregar o contexto.
    password = secrets.token_bytes(32)
    with tempfile.TemporaryDirectory(prefix="nfse-a1-") as directory:
        key_path, cert_path = Path(directory)/"key.pem", Path(directory)/"cert.pem"
        with key_path.open("xb") as stream:
            key_path.chmod(0o600)
            stream.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                           serialization.BestAvailableEncryption(password)))
        cert_path.write_bytes(b"".join(c.public_bytes(serialization.Encoding.PEM) for c in [cert, *chain]))
        context.load_cert_chain(cert_path, key_path, password)
    return context


def send_test(payload, context):
    """Destino fixo, sem redirecionamentos nem tentativas automáticas."""
    conn = http.client.HTTPSConnection(HOST, context=context, timeout=30)
    try:
        conn.request("POST", PATH, body=payload, headers={"Content-Type": "application/json", "Accept": "application/json"})
        reply = conn.getresponse()
        body = reply.read(LIMIT + 1)
        if len(body) > LIMIT:
            raise ValueError("Resposta excede limite; consulte a DPS antes de tentar novamente.")
        return reply.status, body
    finally:
        conn.close()



def municipal_paths(competencia):
    """Consulta somente leitura, para Passo Fundo e o serviço configurado."""
    if not isinstance(competencia, str) or len(competencia) != 10:
        raise ValueError("Informe a competência como AAAA-MM-DD.")
    try:
        day = dt.date.fromisoformat(competencia)
    except ValueError:
        raise ValueError("Competência inválida; use AAAA-MM-DD.") from None
    if competencia != day.isoformat():
        raise ValueError("Informe a competência como AAAA-MM-DD.")
    base = "/parametrizacao/4314100"
    stamp = day.isoformat() + "T00:00:00"
    return {
        "convenio": base + "/convenio",
        "servicos": base + "/" + stamp + "/servicos",
        "aliquota": base + "/040901/" + stamp + "/aliquota",
        "regimes_especiais": base + "/040901/" + stamp + "/regimes_especiais",
    }


def consult_municipal(competencia, context):
    """GET no ADN de homologação, sem criar DPS, redirecionar ou alterar parâmetros."""
    results = {}
    for name, path in municipal_paths(competencia).items():
        conn = http.client.HTTPSConnection("adn.producaorestrita.nfse.gov.br", context=context, timeout=30)
        try:
            conn.request("GET", path, headers={"Accept": "application/json"})
            reply = conn.getresponse()
            body = reply.read(LIMIT + 1)
            if len(body) > LIMIT:
                raise ValueError("Resposta municipal acima do limite.")
            if reply.status == 200:
                try:
                    payload = json.loads(body)
                except (UnicodeError, json.JSONDecodeError):
                    payload = None
                results[name] = {"http": reply.status, "dados": payload}
            else:
                results[name] = {"http": reply.status, "dados": None}
        finally:
            conn.close()
    return results


def read_limited(path):
    with Path(path).open("rb") as stream:
        data = stream.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("Arquivo acima do limite permitido.")
    return data


def main():
    parser = argparse.ArgumentParser(description="NFS-e Gestão Umbanda: somente homologação, sem emissão real.")
    parser.add_argument("a1", type=Path, help="A1 local (.pfx/.p12)")
    parser.add_argument("--dps", type=Path, help="DPS fictícia já assinada, ambiente 2")
    parser.add_argument("--transmitir-teste", action="store_true", help="Enviar APENAS ao ambiente de homologação")
    parser.add_argument("--consultar-parametros", metavar="AAAA-MM-DD", help="Consultar parâmetros de Passo Fundo no ADN de TESTES (somente leitura)")
    args = parser.parse_args()
    if args.consultar_parametros and (args.dps or args.transmitir_teste):
        parser.error("A consulta municipal deve ser executada separadamente do envio de DPS.")
    if args.consultar_parametros:
        try:
            municipal_paths(args.consultar_parametros)
        except ValueError as exc:
            parser.error(str(exc))
    if args.transmitir_teste and not args.dps:
        parser.error("--transmitir-teste exige --dps")
    if not os.isatty(0):
        parser.error("Use um terminal interativo para digitar a senha sem exibi-la.")
    try:
        password = getpass.getpass("Senha local do certificado A1: ").encode("utf-8")
        key, cert, chain = check_a1(read_limited(args.a1), password)
        del password
        print("Pré-validação local OK. CNPJ matriz correspondente. Vencimento:", cert.not_valid_after_utc.date().isoformat())
        print("Cadeia ICP-Brasil e revogação ainda precisam da validação pelo serviço oficial.")
        if args.consultar_parametros:
            results = consult_municipal(args.consultar_parametros, tls_context(key, cert, chain))
            print(json.dumps(results, indent=2, ensure_ascii=False))
            complete = all(r["http"] == 200 and isinstance(r["dados"], (dict, list)) for r in results.values())
            print("Consulta somente de homologação; conferir os parâmetros com a contabilidade. Nenhuma DPS transmitida.")
            if not complete:
                print("Consulta incompleta. Não use os resultados como confirmação fiscal.")
            return 0 if complete else 1
        if args.dps:
            payload = prepare_dps(read_limited(args.dps), cert)
            print("Conferência básica de DPS de teste OK. Não substitui XSD/XMLDSig.")
            if args.transmitir_teste:
                status, body = send_test(payload, tls_context(key, cert, chain))
                # Resposta de teste pode conter dados fiscais: não imprima XML ou dados pessoais.
                try:
                    result = json.loads(body)
                except (UnicodeError, json.JSONDecodeError):
                    result = {}
                if not isinstance(result, dict):
                    result = {}
                if status == 201 and result.get("tipoAmbiente") == 2 and result.get("chaveAcesso"):
                    print("NFS-e de HOMOLOGAÇÃO gerada, sem validade jurídica.")
                    return 0
                print("Resposta HTTP", status, "sem confirmação de sucesso. Confira no ambiente de testes antes de reenviar.")
                return 1
        print("Nenhuma DPS foi transmitida.")
        return 0
    except (ValueError, OSError, http.client.HTTPException) as exc:
        print("Operação interrompida:", str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
