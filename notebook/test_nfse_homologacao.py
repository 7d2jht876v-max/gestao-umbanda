import base64, datetime as dt, gzip, json, unittest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID
import nfse_homologacao as nfse
from unittest.mock import patch, MagicMock

NOW = dt.datetime.now(dt.timezone.utc)
PASSWORD = b"test-only"
def fixture(cnpj=nfse.CNPJ, expired=False):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "TESTE LOCAL SEM VALIDADE")])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before(NOW-dt.timedelta(days=2))
            .not_valid_after(NOW+dt.timedelta(days=-1 if expired else 1))
            .add_extension(x509.SubjectAlternativeName([x509.OtherName(nfse.CNPJ_OID,b"\x0c\x0e"+cnpj.encode())]),False)
            .add_extension(x509.KeyUsage(True,False,False,False,False,False,False,False,False),True)
            .sign(key,hashes.SHA256()))
    pfx=pkcs12.serialize_key_and_certificates(b"test",key,cert,None,serialization.BestAvailableEncryption(PASSWORD))
    return pfx,cert

def xml(cert, env="2", cnpj=nfse.CNPJ, code="040901", nbs="123019900", extra=""):
    b64=base64.b64encode(cert.public_bytes(serialization.Encoding.DER)).decode()
    # Intentionally not cryptographically signed. Tests shape only; never transmitted.
    return (f'<DPS xmlns="{nfse.NS["n"]}"><infDPS Id="DPS-TEST"><tpAmb>{env}</tpAmb>'
            f'<prest><CNPJ>{cnpj}</CNPJ></prest><serv><cServ><cTribNac>{code}</cTribNac><cNBS>{nbs}</cNBS>'
            f'</cServ></serv>{extra}</infDPS><Signature xmlns="{nfse.NS["s"]}"><SignedInfo>'
            f'<Reference URI="#DPS-TEST"/></SignedInfo><SignatureValue>TESTE</SignatureValue>'
            f'<KeyInfo><X509Data><X509Certificate>{b64}</X509Certificate></X509Data></KeyInfo></Signature></DPS>').encode()

class Guards(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pfx,cls.cert=fixture()
    def test_local_valid(self):
        key,cert,chain=nfse.check_a1(self.pfx,PASSWORD,NOW)
        self.assertEqual(nfse.cert_cnpj(cert),nfse.CNPJ)
        self.assertTrue(nfse.tls_context(key,cert,chain).check_hostname)
    def test_municipal_paths(self):
        paths = nfse.municipal_paths("2026-12-23")
        self.assertEqual(paths["convenio"], "/parametrizacao/4314100/convenio")
        self.assertEqual(paths["servicos"], "/parametrizacao/4314100/2026-12-23T00:00:00/servicos")
        self.assertIn("/040901/", paths["aliquota"])
        for invalid in ("20261223", "2026-02-30", "../prod", "2026-12-23/123"):
            with self.assertRaises(ValueError):
                nfse.municipal_paths(invalid)

    @patch("nfse_homologacao.http.client.HTTPSConnection")
    def test_municipal_read_only(self, connection):
        client = connection.return_value
        reply = client.getresponse.return_value
        reply.status = 200
        reply.read.return_value = b'{"teste": true}'
        results = nfse.consult_municipal("2026-12-23", MagicMock())
        self.assertEqual(len(results), 4)
        self.assertTrue(all(v["dados"] == {"teste": True} for v in results.values()))
        self.assertEqual(client.request.call_count, 4)
        for call in client.request.call_args_list:
            self.assertEqual(call.args[0], "GET")
        for call in connection.call_args_list:
            self.assertEqual(call.args[0], "adn.producaorestrita.nfse.gov.br")
        self.assertEqual(client.close.call_count, 4)

    @patch("nfse_homologacao.http.client.HTTPSConnection")
    def test_municipal_http_failure(self, connection):
        reply = connection.return_value.getresponse.return_value
        reply.status = 404
        reply.read.return_value = b'{}'
        results = nfse.consult_municipal("2026-12-23", MagicMock())
        self.assertTrue(all(v == {"http": 404, "dados": None} for v in results.values()))

    def test_wrong_password(self):
        with self.assertRaises(ValueError): nfse.check_a1(self.pfx,b"wrong",NOW)
    def test_wrong_company(self):
        with self.assertRaises(ValueError): nfse.check_a1(fixture("00000000000000")[0],PASSWORD,NOW)
    def test_expired(self):
        with self.assertRaises(ValueError): nfse.check_a1(fixture(expired=True)[0],PASSWORD,NOW)
    def test_envelope(self):
        raw=xml(self.cert)
        payload=json.loads(nfse.prepare_dps(raw,self.cert))
        self.assertEqual(gzip.decompress(base64.b64decode(payload["dpsXmlGZipB64"])),raw)
    def test_production_blocked(self):
        with self.assertRaises(ValueError): nfse.prepare_dps(xml(self.cert,env="1"),self.cert)
    def test_wrong_tax_code(self):
        with self.assertRaises(ValueError): nfse.prepare_dps(xml(self.cert,code="000000"),self.cert)
    def test_previous_tax_code_blocked(self):
        with self.assertRaises(ValueError): nfse.prepare_dps(xml(self.cert,code="990101"),self.cert)
    def test_previous_nbs_blocked(self):
        with self.assertRaises(ValueError): nfse.prepare_dps(xml(self.cert,nbs="126060000"),self.cert)
    def test_wrong_nbs(self):
        with self.assertRaises(ValueError): nfse.prepare_dps(xml(self.cert,nbs="000000000"),self.cert)
    def test_wrong_emitter(self):
        with self.assertRaises(ValueError): nfse.prepare_dps(xml(self.cert,cnpj="00000000000000"),self.cert)
    def test_customer_data_blocked(self):
        with self.assertRaises(ValueError): nfse.prepare_dps(xml(self.cert,extra="<toma/>"),self.cert)
    def test_substitution_blocked(self):
        with self.assertRaises(ValueError): nfse.prepare_dps(xml(self.cert,extra="<subst/>"),self.cert)
    def test_other_signature_cert_blocked(self):
        with self.assertRaises(ValueError): nfse.prepare_dps(xml(fixture()[1]),self.cert)

if __name__ == "__main__": unittest.main()
