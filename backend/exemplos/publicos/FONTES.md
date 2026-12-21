# Exemplos públicos de notas (coletados em 2026-12-21)

Regra: só material público. CPF de pessoa sempre removido ou mascarado (`00000000000`). Conferido por busca automática: nenhum CPF real nos arquivos desta pasta.

## 1. NF-e (XML) em `nfe/`

| Arquivo | Fonte | Licença | O que mostra |
|---|---|---|---|
| `nfe-sp-alimentos-6itens.xml` | [akretion/nfelib](https://github.com/akretion/nfelib/blob/master/nfelib/nfe/samples/v4_0/leiauteNFe/35180834128745000152550010000474281920007498-nfe.xml) | MIT | 6 alimentos (quinoa, granola, grãos, matcha), NCM 1008/1904/1006/0902: bom para testar cesta básica e redução de 60%. CPF do destinatário mascarado |
| `nfe-pa-reforma-ibscbs-is.xml` | [akretion/nfelib](https://github.com/akretion/nfelib/blob/master/nfelib/nfe/samples/v4_0/leiauteNFe/nfe_reforma_tributaria.xml) | MIT | Leiaute da reforma: grupo IBSCBS + Imposto Seletivo, cClassTrib 000001, polpa de fruta com ICMS-ST |
| `nfe-am-2027-ibscbs.xml` | [Hercules-NET/ZeusFiscal](https://github.com/Hercules-NET/ZeusFiscal/blob/master/NFe.Utils.Testes/NT2025002.Base.xml) | LGPL-2.1 | Nota datada de 2027 com vCBS 9,00 e vIBS 0,10 sobre R$ 100: já mostra a conta de 2027 (homologação, fictícia) |
| `nfe-sc-exportacao-fornos.xml` | [akretion/nfelib](https://github.com/akretion/nfelib/blob/master/nfelib/nfe/samples/v4_0/leiauteNFe/42220575277525000178550030000292481295366801-procNFe.xml) | MIT | Exportação de SC (fornos industriais, NCM 8514): imunidade, sem IBS/CBS na saída |
| `nfe-pr-homologacao-informatica.xml` | [akretion/nfelib](https://github.com/akretion/nfelib/blob/master/nfelib/nfe/samples/v4_0/leiauteNFe/41170706117473000150550010000463202612756525-procNFe.xml) | MIT | Nota de homologação com 1 item de informática (NCM 8471), CST 99: caso simples para teste |

Descartados: exemplos do `nfephp-org/sped-nfe` com grupo IBS/CBS (licença ok, mas os campos são "string", gerados do XSD, sem valores).

## 2. NFC-e do RS: links de QR (SVRS)

Os 5 links de teste ficam só na máquina de desenvolvimento (`backend/exemplos/locais/`, fora do Git): foram publicados em repositórios sem licença declarada, então não são redistribuídos aqui.

## 3. NFS-e padrão nacional (XML) em `nfse/`

| Arquivo | Fonte | Licença | O que mostra |
|---|---|---|---|
| `nfse-sc-2026-ibscbs.xml` | [akretion/nfelib](https://github.com/akretion/nfelib/blob/master/nfelib/nfse/samples/v1_0/nfse-ibscbs.xml) | MIT | NFS-e de SC (03/2026): desenvolvimento de software, R$ 1.000, ISS + CBS de teste 0,9% (R$ 9,00) |
| `dps-2026-ibscbs-ajustebc.xml` | [Unimake/Uninfe](https://github.com/Unimake/Uninfe/blob/master/exemplos%20xml/NFSe/NACIONAL/1.01/DPS-AjusteBC.xml) | MIT | DPS (pedido de emissão) de 10/2026 com grupo IBS/CBS e ajuste da base de cálculo |
| `dps-regime-normal-iss.xml` | [akretion/nfelib](https://github.com/akretion/nfelib/blob/master/nfelib/nfse/samples/v1_0/dps-regime-normal.xml) | MIT | DPS antiga (2023), só ISS: o "hoje" para comparar com 2027 |

## 4. Cupom fiscal (imagem) em `cupom/`

| Arquivo | Fonte | O que mostra |
|---|---|---|
| `manual-danfe-nfce-exemplo1-sem-consumidor.png` | Recorte do Exemplo 1 do Manual de Padrões Técnicos do DANFE NFC-e e QR Code v4.2 (ENCAT/SEFAZ, 2017), [cópia usada](https://migrate.info/desenvolvedores/web/BR/InvoiCy/Brasil/Documentos/Manual_DANFE_NFCe_Versao4.2.pdf) | Cupom hipotético oficial, 4 itens, desconto e troco, "consumidor não identificado". O QR é ilustrativo (não abre nota) |

**Cupons reais da Câmara: todos descartados.** Os 3 cupons de SC (2023 e 2024) e 7 cupons de 2026 com texto legível trazem CPF, porque o deputado se identifica para pedir reembolso. Os outros 21 de 2026 são imagem escaneada; olhei 6 deles (restaurante, cooperativa e 4 postos, RS, SP, MG e DF) e todos trazem o CPF do consumidor, às vezes sem pontuação ("CONSUMIDOR FINAL" + 11 dígitos). Conclusão: cupom de reembolso da Câmara sempre identifica o deputado, então essa fonte não serve. Pendente: achar 1 ou 2 cupons reais sem CPF (fonte oficial) ou usar foto de cupom do próprio Erik.
