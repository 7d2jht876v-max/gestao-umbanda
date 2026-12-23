# NFS-e — primeira etapa da homologação no notebook

A emissão real continua desabilitada no Gestão Umbanda. Este utilitário é local e separado do aplicativo web. Não cria uma DPS, não calcula tributos e não gera assinatura XML. Confere um A1 local e, opcionalmente, transmite uma DPS **já assinada**, preparada e validada pelo contador/integrador no ambiente de teste.

## Configuração fiscal confirmada
- São Jorge Loja Omim Mare Ltda. — matriz 51.512.410/0001-52.
- Trabalhos espirituais — Passo Fundo/RS.
- Código nacional 04.09.01 (040901 no XML), NBS 123019900, conforme orientação da Prefeitura de Passo Fundo de 21/12/2026. ISSQN recolhido pelo Simples Nacional.
- A1 validade informada: 07/08/2027 (a ferramenta lê a validade real).
- Alíquota nominal do Simples de 6% informada pelo contribuinte (não equivale à alíquota isolada do ISSQN); parâmetros fiscais efetivos, regime e leiaute XML vigente precisam ser validados antes da integração. Não usar os códigos anteriores 99.01.01 e 126060000.

## No notebook Windows
1. Com o contador, disponibilize o A1 (.pfx/.p12) em pasta privada diferente da pasta do aplicativo, fora do GitHub.
2. No notebook, instale/atualize o ambiente do Gestão Umbanda usando INSTALAR.bat. O utilitário usa a dependência cryptography já prevista.
3. Abra o terminal na pasta do servidor e rode:
   
   `.venv\Scripts\python.exe nfse_homologacao.py "C:\CAMINHO-PRIVADO\certificado.pfx"`
   
   A senha é solicitada no próprio terminal e não é gravada. Nunca envie o A1 ou a senha por chat, formulário web ou GitHub.
4. Para conferir uma DPS fictícia previamente validada contra o XSD vigente e assinada, sem dados de tomador/intermediário, acrescente `--dps "C:\CAMINHO-PRIVADO\teste.xml"`. Isso não transmite.
5. Somente após preparar e conferir a DPS de teste, acrescente `--transmitir-teste`. A ferramenta usa mTLS e o host fixo da SEFIN de produção restrita, sem repetição automática. Em caso de erro ou resposta incerta, consultar a DPS antes de reenviar.

## Consulta de parâmetros municipais (somente leitura)
O formulário de configuração não substitui a confirmação municipal de código local, regime especial, alíquota e regras aplicáveis à competência. Não confundir alíquota nominal do Simples Nacional com alíquota do ISS isoladamente. Não preencher códigos desconhecidos por aproximação.

Após disponibilizar o A1, execute a consulta separadamente de uma DPS:

`.venv\Scripts\python.exe nfse_homologacao.py "C:\CAMINHO-PRIVADO\certificado.pfx" --consultar-parametros 2026-12-23`

A ferramenta realiza exclusivamente GET no ADN de produção restrita para o município IBGE 4314100 e o serviço 040901, buscando convênio, serviços municipais, alíquota e regimes especiais. Retornos HTTP 200 não confirmam, por si só, o enquadramento individual: confira o conteúdo e compare com o portal/contador, inclusive se cTribMun é exigido. Não use respostas de homologação como autorização em produção. Se houver erro de formato, autenticação ou endpoint, conferir a documentação vigente antes de repetir; não há nova tentativa automática. Nenhum certificado, senha ou resposta é salvo ou enviado ao GitHub. A consulta não cria ou transmite DPS.

Documentação: https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/apis-prod-restrita-e-producao

## Limites e próximas etapas
A pré-validação local confirma o CNPJ, a validade temporal, a chave privada RSA e o uso de assinatura. **Não valida cadeia ICP-Brasil, revogação, XSD ou a assinatura XML criptograficamente**; a assinatura e o XSD devem ser validados pelo integrador antes de transmitir e pelo serviço oficial. O utilitário bloqueia produção, CNPJ divergente, códigos divergentes, substituições e grupos de tomador/intermediário. Nenhum teste foi feito com certificado real ou com a API real. Os testes automatizados usam certificados fictícios e não acessam a rede. A versão web não envia notas automaticamente: falta construir a DPS com os parâmetros fiscais confirmados, assinar, integrar a fila de vendas com idempotência e guardar as respostas autorizadas.

Referências oficiais:
- https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/apis-prod-restrita-e-producao/apis-prod-restrita-e-producao
- https://www.gov.br/nfse/pt-br/perguntas-frequentes
- https://www.gov.br/nfse/pt-br/biblioteca/manuais-e-tutoriais/manual-integrado-nfse
