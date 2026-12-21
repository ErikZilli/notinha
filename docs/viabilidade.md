# Viabilidade: app de nota fiscal com IA e simulação da reforma tributária

> Pesquisa do jet-pesquisador, 2026-12-21. Testes feitos com requisições reais (curl) a partir da máquina do Kauã. Nenhuma conta criada, nenhum gasto.

## Veredito em 5 linhas

1. **Ler a NFC-e pelo QR funciona, mas depende do estado.** RS (SVRS) devolve itens, valores, CNPJ e data em HTML puro, sem captcha. SC, SP e PR têm barreira anti-robô.
2. **A calculadora oficial da Receita é usável:** Java 25 + Spring Boot, licença MIT, API REST local. Um backend Python chama por HTTP sem problema.
3. **2027:** CBS de 10,4% efetiva (referência 10,5% menos 0,1 ponto), IBS de teste 0,1%. PIS/Cofins somem, ICMS continua igual até 2028.
4. **Originalidade:** ninguém junta "leitor de cupom + gastos + simulação CBS/IBS" em projeto aberto que eu tenha achado. As peças separadas existem aos montes.
5. **Maior risco técnico:** o HTML público da NFC-e não traz NCM nem CST. A IA vai ter que inferir NCM e cClassTrib pela descrição do produto, e isso é estimativa, não cálculo oficial.

---

## 1. Consulta pública da NFC-e pelo QR code

### Como testei
- URLs de QR reais, nunca inventadas. Fontes: QR decodificado de cupons de SC publicados no portal de transparência da Câmara (cota parlamentar, ex.: [PDF](https://www.camara.leg.br/cota-parlamentar/documentos/publ/2987/2024/7735493.pdf)); URLs de exemplo publicadas em READMEs e fixtures de projetos abertos no GitHub (ex.: [brunopenso/python-nfce-get](https://github.com/brunopenso/python-nfce-get), [frade-op/invoice-searcher-api](https://github.com/frade-op/invoice-searcher-api), [nfephp-org/sped-da](https://github.com/nfephp-org/sped-da)); exemplo do [Manual do DANFE NFC-e e QR Code](https://www.sefaz.rr.gov.br/Manual_do_DANFE_NFC-e_QR_Code.pdf).
- Formato do QR (versão 2): `https://<sefaz>/...?p=<chave44>|2|<ambiente>|<idCSC>|<hash>`. Já existe a versão 3 (NT 2025.001), mais curta: `?p=<chave44>|3|<ambiente>`. O parser tem que aceitar as duas.

### Resultado por estado

| UF | Endpoint do QR | Captcha / bloqueio | Dá pra ler itens? | Evidência |
|---|---|---|---|---|
| **SC** | `sat.sef.sc.gov.br/nfce/consulta?p=...` | **Sim.** Redireciona para `SecurityVerify.aspx` com Cloudflare Turnstile ("Efetue a validação de segurança"). `robots.txt`: `Disallow: /` | Só depois do captcha. A página final (`Nfe_PrintPrincipal.aspx`) mostra itens, quantidade, valor, CNPJ, ICMS | Teste real com QR de cupom de 2024 caiu no Turnstile. Impressão da página de resultado de 2023 (no mesmo portal da Câmara) mostra os campos |
| **RS** (SVRS) | `dfe-portal.svrs.rs.gov.br/Dfe/QrCodeNFce?p=...` | **Não.** HTML simples, resposta em ~1 s | **Sim:** razão social, CNPJ, endereço, cada item (descrição, código interno, qtde, unidade, valor unit., total), total, desconto, forma de pagamento, data/hora de emissão, protocolo, "tributos aproximados (Lei 12.741/IBPT)" | 3 notas reais (2021, 2025 e outubro/2026) retornaram tudo. Nota de 2021 ainda consultável |
| **SP** | `www.nfce.fazenda.sp.gov.br/qrcode?p=...` | **Sim, WAF (F5):** "Request Rejected" para cliente HTTP comum. Homologação responde e valida o QR sem captcha | Produção não testada com sucesso (não tentei contornar o WAF) | Teste real |
| **PR** | `www.fazenda.pr.gov.br/nfce/qrcode?p=...` | **Sim, desafio JavaScript anti-bot (F5 TSPD).** Uma requisição passou e respondeu "Url do QRCode mal formatado"; as seguintes caíram no desafio | Não confirmado | Teste real |

**Importante:** em nenhum estado o HTML público traz **NCM, CFOP ou CST por item** (no RS conferi a nota de 2026: só código interno do lojista). O "imposto de hoje" que aparece é um total aproximado do IBPT (ex.: "R$ 16,84 (25,12%)"), sem separar PIS, Cofins e ICMS.

### Termos de uso
- Não achei um "termo de uso" formal da consulta de NFC-e em nenhum dos 4 estados.
- Mas a intenção das Sefaz é clara: a SEF/SC escreveu que mudou a consulta de NF-e para "restringir o acesso por robôs ou serviços de quebra de captcha" usados para montar bases de dados ([SEF/SC, NF-e](https://www.sef.sc.gov.br/servicos/servico/62/NFE_-_Nota_Fiscal_Eletr%C3%B4nica)). O `robots.txt` do SAT/SC proíbe tudo.
- **Leitura honesta:** scraping em massa no servidor (backend batendo na Sefaz) é zona cinzenta e, em SC/SP/PR, exigiria burlar anti-bot. Isso não é caminho.
- **Caminho limpo:** o app abre a URL do QR **no próprio celular do usuário** (WebView), o usuário resolve o captcha se aparecer, e o app lê o HTML que já está na tela dele. É o mesmo acesso que ele faria pela câmera. No RS dá pra buscar direto. Volume baixo, 1 nota por vez, iniciado pelo dono da nota.

### NF-e de fornecedor (DANFE)
- O código de barras do DANFE só carrega a chave. A consulta pública de NF-e tem captcha e o XML completo exige certificado digital.
- **Melhor entrada:** importar o **XML da NF-e** (o fornecedor é obrigado a enviar ao destinatário). O XML traz NCM, CFOP, CST, valores de ICMS/PIS/Cofins por item e, desde 2026, os grupos de IBS/CBS. Ou seja: para NF-e o cálculo fica muito mais preciso que para o cupom.

---

## 2. Repositórios oficiais da Receita Federal

| | [calculadora-rtc-regime-regular](https://github.com/ReceitaFederal/calculadora-rtc-regime-regular) | [calculadora-rtc-simples-nacional](https://github.com/ReceitaFederal/calculadora-rtc-simples-nacional) |
|---|---|---|
| Linguagem | Java 25, Spring Boot 4.1.2, SQLite, Flyway | Java 25, Spring Boot |
| Licença | MIT | MIT |
| Popularidade | ~1.460 estrelas, 450 forks, último push 26/11/2026 | ~970 estrelas, 320 forks |
| Como roda | `mvnw flyway:migrate` (gera o banco SQLite) + `mvnw spring-boot:run` perfil `offline`, ou `java -jar`. Porta 8080, Swagger em `/api/swagger-ui.html` | Mesmo esquema, porta 8082 |
| Docker | **Não há Dockerfile oficial** no README. Fácil de empacotar (imagem JDK 25 + jar + banco) | Idem |
| O que calcula | CBS, IBS (UF e município) e Imposto Seletivo; base de cálculo unificada NF-e/NFC-e; gera e valida o XML dos grupos IBS/CBS; tabelas abertas (NCM, NBS, CST, cClassTrib, alíquotas) | CBS/IBS de optante do Simples, por atividade e anexo |

**Entradas do cálculo** (`POST /api/calculadora/regime-geral` ou `/observabilidade/regime-geral`), conforme [docs/exemplos.md](https://github.com/ReceitaFederal/calculadora-rtc-regime-regular/blob/main/docs/exemplos.md):
- Cabeçalho: `dhFatoGerador`, `municipio` (código IBGE), `uf`.
- Por item: `ncm` (ou `nbs` para serviço), `cst` do IBS/CBS, `cClassTrib`, `baseCalculo`, `quantidade`, `unidade`.
- A partir de 2027, `aliquotasNominais` (cbs, ibsEstadual, ibsMunicipal) é **obrigatório**; o resultado sai como `CALCULO_SIMULADO`.
- O endpoint de observabilidade devolve erro por item sem derrubar a nota (ex.: "NCM não vinculada à cClassTrib"). Bom para o app: item que a IA classificou mal vira aviso, não quebra.

**Python:** sim. Sobe a calculadora como serviço (container ao lado do backend) e chama por HTTP com `httpx`/`requests`. Não precisa reescrever nada em Java.

**Atenção:** o cálculo pede **cClassTrib e CST**, que não existem no cupom. A IA precisa mapear "COCA COLA 2L ZERO" para NCM e para a classificação (cesta básica com redução de 100%, redução de 60%, alíquota cheia, Imposto Seletivo em bebida açucarada etc.). As próprias tabelas da calculadora (`/dados-abertos/ncm`, `/classificacoes-tributarias`) servem de lista fechada para a IA escolher, o que reduz alucinação.

---

## 3. Alíquotas de 2027 (fonte oficial)

| Tributo | 2026 | 2027 | Fonte |
|---|---|---|---|
| CBS (federal) | 0,9% (teste, compensável) | **10,4%** efetiva = referência **10,5%** menos 0,1 ponto | [Resolução do Senado 61/2026](https://www2.camara.leg.br/legin/fed/ressen/2026/resolucao-61-10-dezembro-2026-800467-publicacaooriginal-182479-pl.html), art. 1º; [LC 214/2025](https://www2.camara.leg.br/legin/fed/leicom/2025/leicomplementar-214-16-janeiro-2025-796905-normaatualizada-pl.pdf), arts. 346 e 347; [Senado Notícias](https://www12.senado.leg.br/noticias/materias/2026/12/09/senado-fixa-em-10-5-a-aliquota-de-referencia-da-cbs-novo-tributo-para-2027) |
| IBS (estados e municípios) | 0,1% (teste) | **0,05% estadual + 0,05% municipal** (teste, 2027 e 2028) | LC 214/2025, arts. 343 e 344 |
| PIS/Cofins | 9,25% não cumulativo ou 3,65% cumulativo | **Extintos** | EC 132/2023 (art. 126 do ADCT) |
| IPI | normal | Zerado, exceto produtos com industrialização na Zona Franca | EC 132/2023 |
| Imposto Seletivo | não existe | Começa (cigarro, bebida alcoólica, bebida açucarada, veículos etc.) | LC 214/2025 |
| ICMS / ISS | normais | **Sem mudança** até 2028; cai 10% ao ano de 2029 a 2032; acaba em 2033 | EC 132/2023 (art. 128 do ADCT) |

Reduções que a IA tem de aplicar por item: cesta básica nacional com alíquota zero, redução de 60% (alimentos, saúde, educação etc.), redução de 30% (profissionais), conforme a LC 214.

**Cuidado com a comparação "2027 x hoje":**
- Para o consumidor, a troca de 2027 é só a parte federal: sai PIS/Cofins (e IPI), entra CBS. O ICMS fica igual. Então o número honesto é "parte federal hoje x CBS + IBS teste em 2027", não "imposto total hoje x 2027".
- CBS é "por fora" e não cumulativa; PIS/Cofins atual é "por dentro" e o percentual real depende do regime do lojista (Simples, presumido, real). O cupom não diz o regime. A tela tem que mostrar "estimativa" e explicar a premissa.
- O "imposto de hoje" disponível no cupom é o total do IBPT (Lei 12.741), que é aproximado.

---

## 4. Originalidade (honesto)

**Já existe, e muito:**
- Leitor de QR de NFC-e para extrair itens: dezenas de repos e TCCs. Ex.: [pynfce](https://github.com/matheuscas/pynfce), [python-nfce-get](https://github.com/brunopenso/python-nfce-get), [dot-net-qr-leitura-doc-fiscal](https://github.com/alexandresanlim/dot-net-qr-leitura-doc-fiscal), pacote Dart [nfe_decoder](https://pub.dev/documentation/nfe_decoder), app [app-consumos](https://github.com/rafaelbrutscher/app-consumos), além de trabalhos acadêmicos (ex.: [UTFPR](https://repositorio.utfpr.edu.br/jspui/bitstream/1/27831/1/sistemacontrolecomprasnfce.pdf), [SBC/WCGE](https://sol.sbc.org.br/index.php/wcge/article/download/36315/36102)).
- Controle de gastos lendo cupom: apps comerciais e projetos de faculdade.
- Wrappers da calculadora da Receita: [nota-aberta](https://github.com/thiagopatzdorf/nota-aberta) (NFS-e + calculadora, 58 estrelas), [CalculadoraRTC](https://github.com/andre-djsystem/CalculadoraRTC), [ModelagemRTC](https://github.com/andre-djsystem/ModelagemRTC) (determina cClassTrib), [ReformaTributaria2025](https://github.com/fraurino/ReformaTributaria2025).

**Não achei:** projeto aberto que junte cupom do consumidor + categorização por IA + simulação CBS/IBS por item. Buscas no GitHub por "nfce reforma tributaria", "nfce cbs ibs" e código que use a calculadora junto com URL de QR voltaram vazias.

**Onde o projeto fica forte (e não genérico):**
1. **IA que infere NCM e cClassTrib pela descrição**, escolhendo de lista fechada vinda da calculadora oficial, com nota de confiança por item. Isso é o diferencial técnico de verdade.
2. **Calculadora oficial da Receita rodando dentro do projeto** (não uma fórmula caseira). Dá credibilidade de portfólio.
3. **Ler NF-e por XML** para o lado empresa (preciso) e NFC-e por QR para o lado consumidor (estimativa).
4. **Leitura do QR no próprio celular** (WebView), respeitando o captcha, em vez de scraping no servidor.

**Ponto fraco a assumir:** a parte "leitor de cupom + gráfico de gastos" sozinha é básica. O valor está na camada fiscal.

---

## Riscos e recomendações

| Risco | Mitigação |
|---|---|
| Captcha/WAF em SC, SP, PR | WebView no app; usuário resolve; nada de quebra de captcha |
| Sem NCM no cupom | IA + lista fechada da calculadora + aviso de confiança; usuário corrige |
| Regime do lojista desconhecido | Premissa explícita na tela ("lojista no regime X"); permitir trocar |
| Layout HTML diferente por UF | Um parser por UF; começar por RS (aberto) e SC (estado do Erik, via WebView) |
| Calculadora em Java 25 | Container separado; backend Python fala por HTTP |
| Alíquota de 2028 em diante muda por resolução anual | Alíquotas em configuração, não no código |

## Fontes principais
- Receita Federal no GitHub: [regime regular](https://github.com/ReceitaFederal/calculadora-rtc-regime-regular), [Simples Nacional](https://github.com/ReceitaFederal/calculadora-rtc-simples-nacional), [exemplos da API](https://github.com/ReceitaFederal/calculadora-rtc-regime-regular/blob/main/docs/exemplos.md)
- [Resolução do Senado 61/2026](https://www2.camara.leg.br/legin/fed/ressen/2026/resolucao-61-10-dezembro-2026-800467-publicacaooriginal-182479-pl.html)
- [LC 214/2025, texto atualizado (Câmara)](https://www2.camara.leg.br/legin/fed/leicom/2025/leicomplementar-214-16-janeiro-2025-796905-normaatualizada-pl.pdf)
- [Senado Notícias, CBS 10,5% em 2027](https://www12.senado.leg.br/noticias/materias/2026/12/09/senado-fixa-em-10-5-a-aliquota-de-referencia-da-cbs-novo-tributo-para-2027)
- [Tecnoblog, Receita publica código no GitHub](https://tecnoblog.net/noticias/receita-federal-publica-pela-primeira-vez-codigos-no-github/)
- [SEF/SC, serviço NFC-e](https://www.sef.sc.gov.br/servicos/servico/136/NFC-e) e [SEF/SC, NF-e (restrição a robôs)](https://www.sef.sc.gov.br/servicos/servico/62/NFE_-_Nota_Fiscal_Eletr%C3%B4nica)
- [Manual do DANFE NFC-e e QR Code](https://www.sefaz.rr.gov.br/Manual_do_DANFE_NFC-e_QR_Code.pdf)
