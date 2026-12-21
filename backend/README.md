# backend

> Projeto de portfólio (demonstração). Cadastro simplificado, sem verificação de e-mail. Não use uma senha que você usa em outros lugares e não envie notas com dados pessoais.

API em FastAPI que lê NF-e e NFS-e (XML), NFC-e (QR do RS), chave de 44 dígitos e foto de cupom (IA local ou demo), e compara a parte federal do imposto hoje (PIS/Cofins) com 2027 (CBS + IBS de teste + IS), usando a calculadora oficial da Receita.

## Rodar

```powershell
# 1. Calculadora oficial (JDK 25: winget install --id EclipseAdoptium.Temurin.25.JDK -e)
powershell -ExecutionPolicy Bypass -File calculadora\setup.ps1        # sobe em :8080
powershell -ExecutionPolicy Bypass -File calculadora\setup.ps1 -Stop  # para

# 2. Backend
cd backend
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m uvicorn app.main:app --port 8000   # docs em http://localhost:8000/docs

# 3. Testes
.venv\Scripts\python -m pytest              # unitários (offline)
.venv\Scripts\python -m pytest -m calculadora  # integração com a calculadora em :8080
```

## Endpoints

Tudo em `/notas` e `/gastos` exige `Authorization: Bearer <token>`. A conta demo é só leitura: rotas que gravam respondem 403.

| Método | Rota | O que faz |
|---|---|---|
| POST | `/auth/cadastro` | `{nome, email, senha}` (senha mín. 8, argon2) -> 201 `{token, usuario}`; 409 e-mail já usado |
| POST | `/auth/login` | `{email, senha}` -> `{token, usuario}`; 401 se errado |
| POST | `/auth/demo` | entra na conta demo (só leitura; volta ao estado original) |
| GET | `/auth/eu` | usuário do token |
| POST | `/auth/sair` | invalida o token (204) |
| GET | `/conta` | `{id, nome, email, demo, criado_em, total_notas}` |
| PATCH | `/conta` | `{nome?, email?, senha_atual?}`: trocar o e-mail exige a senha atual (401 se errada); 409 e-mail já usado |
| PUT | `/conta/senha` | `{senha_atual, senha_nova}` -> `{token, usuario}`: todas as sessões antigas param de valer |
| DELETE | `/conta` | corpo `{senha}`: apaga a conta, as notas e as sessões (204) |
| GET | `/notas?limite=20&offset=0&busca=&de=&ate=` | lista do usuário (`de`/`ate` AAAA-MM-DD, inclusivos) (cabeçalho `X-Total-Count`); `busca` filtra por loja ou item, sem diferença de acento |
| DELETE | `/notas/{id}` | apaga a nota (204; 404 se não for sua) |
| PATCH | `/notas/{id}/itens/{n}` | `{ncm?, c_class_trib?, categoria?, nome?}`: corrige o item (conferido na tabela oficial), recalcula e vira regra da conta |
| GET | `/notas.csv?de=&ate=&busca=` | uma linha por item, `;`, decimal com vírgula, UTF-8 com BOM |
| GET | `/ncm?busca=&limite=20` | busca na tabela NCM oficial por código (prefixo) ou texto |
| GET | `/exemplos` | exemplos públicos reais (`backend/exemplos/publicos/`, fontes no `FONTES.md` de lá): título, tipo, fonte, destaque, itens e total |
| POST | `/exemplos/{id}/ler?regime=` | processa o exemplo como se o usuário tivesse enviado (na demo não grava) |
| GET | `/gastos?mes=AAAA-MM` | total do mês, por categoria, variação de preço do mesmo produto, dica |
| POST | `/notas/exemplo?regime=` | processa uma nota fictícia de exemplo |
| POST | `/notas/chave` | `{chave, regime?}`: decodifica a chave (UF, AAMM, CNPJ, modelo, série, número, DV), busca a empresa na BrasilAPI (cache 30 dias, timeout 5 s) e, se for NFC-e do RS, completa pelo SVRS. Outros casos voltam `status: parcial` |
| POST | `/notas/xml` | multipart `arquivo` (XML da NF-e/NFC-e ou da NFS-e do padrão nacional) |
| POST | `/notas/qr` | `{"url": "<URL do QR ou chave>", "regime": "lucro_real"}`. Só RS é buscado; outro estado volta 422 com `chave` e `uf` |
| POST | `/notas/foto` | multipart `arquivo` (imagem, até 5 MB). Provedor `ollama` lê de verdade; `demo` devolve nota fictícia |
| GET | `/notas/{id}?regime=lucro_presumido` | nota salva; com `regime`, recalcula |

Erros seguem RFC 7807 (`application/problem+json`), com `detail` em pt-BR.

## NFS-e (padrão nacional)

Leiaute 1.01, confirmado no XSD oficial publicado pela Receita no repositório da calculadora (`src/main/resources/xml/nfse/originais/tiposComplexos_v1.01.xsd`); a página de documentação do gov.br não informa a versão. O `/notas/xml` detecta a NFS-e pelo namespace e extrai prestador, tomador (CPF nunca exposto: vira "CPF oculto"), código de tributação nacional, NBS, ISS (base, alíquota, valor, retido ou não) e retenções (IRRF, CSLL, CP, PIS, Cofins). O ISS fica igual em 2027; a comparação é PIS/Cofins da nota contra CBS + IBS de 2027 calculados pelo NBS. Serviço sem grupo IBS/CBS é tratado como tributação integral (000001), com aviso.

Fixtures: 2 XML de exemplo da Receita (MIT) e 1 FICTÍCIO montado a partir do XSD (tomador pessoa física, ISS retido, retenções). Fontes em `tests/fixtures/nfse/FONTES.md`.

## IA local (provedor `ollama`)

Grátis, roda na máquina (RTX 4060, 8 GB): Ollama com `qwen2.5vl:7b` (lê a foto), `bge-m3` (embedding) e `qwen3:8b` (texto). Um modelo por vez na GPU.

```powershell
winget install Ollama.Ollama
ollama pull qwen2.5vl:7b; ollama pull bge-m3; ollama pull qwen3:8b
.venv\Scripts\python scripts\indexar_ncm.py          # tabela NCM oficial (calculadora em :8080) -> data/ncm_indice.json
.venv\Scripts\python scripts\indexar_semantico.py    # vetores da tabela NCM -> data/ncm_semantico.*
# vizinhos: baixe um mês de https://portaldatransparencia.gov.br/download-de-dados/notas-fiscais/AAAAMM (diferente do teste)
.venv\Scripts\python scripts\montar_exemplos_semanticos.py <zip>   # -> data/exemplos_semanticos.* (~31 mil descrições)
$env:NFIA_PROVEDOR_VISAO = "ollama"
```

Nota com NCM mas sem grupo IBS/CBS (as NF-e de hoje) não usa IA: o NCM é cruzado com a tabela oficial da calculadora (`app/impostos/por_ncm.py`). Atenção: 200009, 200013 e 200032 (medicamentos e absorventes) não têm lista de NCM na tabela, a calculadora aceita qualquer NCM; aqui elas só valem nos capítulos 30 e 9619. CFOP 7xxx é exportação (410004, imune; PIS/Cofins zero hoje também). Cada item traz `motivo_2027` (exportação, cesta básica, hortifrúti, redução de 60%...).

### Classificação do item de cupom (NCM e cClassTrib), em camadas

Tudo de lista fechada, nada inventado (`app/classificacao/`):

1. **Dicionário** (`dicionario_ncm.json`, 4.781 frases): descrição normalizada (abreviações de cupom como REFRIG, BISC, SAB PO, PCT, LT) e frase comum com NCM de consenso de 3 ou mais emitentes em dados abertos de NF-e. Consenso forte (80% e 5 emitentes) responde sozinho.
2. **Vizinhos**: `bge-m3` local compara a descrição com ~31 mil descrições reais já classificadas por consenso e vota por NCM (10 candidatos). Buscar direto no texto legal da tabela NCM rendia pouco (11% em 4 dígitos no treino): o vocabulário é outro.
3. **Modelo de texto**: `qwen3:8b` escolhe o NCM entre os candidatos (texto oficial + exemplo real), com confiança e motivo.
4. **Tabela oficial**: a cClassTrib sai do NCM escolhido pela calculadora (não pela IA).
5. **Aprende com você**: `PATCH /notas/{id}/itens/{n}` corrige um item, e a correção vira regra da conta para a mesma descrição nas próximas notas.

### Precisão medida (2026-12-21)

**Base**: 360 descrições reais de NF-e (dados abertos do Portal da Transparência, 10/2024), NCM de consenso de 2 ou mais emitentes; 164 no teste, 196 no treino (`tests/fixtures/classificacao/`, fontes no `FONTES.md`). Dicionário e vizinhos vêm de OUTRO mês (09/2024) e sem nenhuma descrição do teste. Regras ajustadas só no treino; o teste rodou uma vez. Medição: `scripts/avaliar_classificacao.py --modo <camada>`.

| Camada (teste, 164 itens) | NCM exato | NCM 4 dígitos | cClassTrib | Certo entre os 10 candidatos | Tempo por item |
|---|---|---|---|---|---|
| Antes: provedor antigo (qwen2.5vl, busca por palavras) | 22 (13%) | 54 (33%) | 89 (54%)* | - | 6,0 s |
| 1. Só dicionário (responde 82% dos itens) | 98 (60%) | 112 (68%) | 121 (74%) | - | 0 s |
| 2. Só vizinhos | 101 (62%) | 121 (74%) | 134 (82%) | 152 (93%) | < 0,1 s |
| 1 + 2 | 103 (63%) | 124 (76%) | 136 (83%) | 150 (91%) | < 0,1 s |
| **1 + 2 + 3 (completo)** | **110 (67%)** | **133 (81%)** | **142 (87%)** | 150 (91%) | 1,7 s |
| Completo, sem os 8 itens de gabarito errado (156) | 110 (71%) | 133 (85%) | 142 (91%) | | |

\* No "antes", a cClassTrib também sai do NCM previsto pela tabela oficial (o que favorece o provedor antigo); 11 itens ficaram sem resposta porque o modelo devolveu JSON quebrado.

No treino o completo deu 85% em NCM 4 dígitos e 93% em cClassTrib.

**Gabarito errado**: depois de medir, auditei os erros do teste. 8 itens têm NCM de consenso claramente errado (pirarucu como flor cortada, muçarela como banha, pão de forma como chocolate...); a lista está em `tests/fixtures/classificacao/auditoria_teste.md`. A linha "sem os 8" só tira esses itens do total, sem contá-los como acerto.

**Leitura honesta**: a meta (85% e 85%) foi batida na cClassTrib (87% bruto) e, em NCM de 4 dígitos, só no número auditado (81% bruto, 85% auditado). Erros reais que sobram: peixe fresco x preparado, óleo de girassol x soja, "milho verde" (grão x conserva), produto de limpeza (desinfetante x hipoclorito). A base é de NF-e (descrição mais longa que a de cupom); os 33 itens reais de cupom do RS não entraram no gabarito porque o SVRS não mostra NCM.

**Leitura da foto** (4 cupons fictícios, 21 itens, `scripts/avaliar_ollama.py`): loja, CNPJ, total, descrição, quantidade e valor 100%, cerca de 8 s por cupom.

## Configuração (variáveis de ambiente)

`NFIA_DB_PATH`, `NFIA_CALCULADORA_URL` (padrão `http://localhost:8080`), `NFIA_PROVEDOR_VISAO` (`demo`), `NFIA_REGIME_PADRAO` (`lucro_real`), `NFIA_CBS_2027` (10.4), `NFIA_IBS_UF_2027` (0.05), `NFIA_IBS_MUN_2027` (0.05), `NFIA_CORS` (`http://localhost:3000`), `NFIA_OLLAMA_URL` (`http://localhost:11434`), `NFIA_OLLAMA_MODELO` (`qwen2.5vl:7b`), `NFIA_OLLAMA_MODELO_TEXTO` (`qwen3:8b`), `NFIA_INDICE_NCM` (`data/ncm_indice.json`), `NFIA_EXEMPLOS` (`exemplos/publicos`).
