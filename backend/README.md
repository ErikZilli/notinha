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
| GET | `/notas?limite=20&offset=0&busca=` | lista do usuário (cabeçalho `X-Total-Count`); `busca` filtra por loja ou item, sem diferença de acento |
| DELETE | `/notas/{id}` | apaga a nota (204; 404 se não for sua) |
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

Grátis, roda na máquina: Ollama + `qwen2.5vl:7b` (6 GB, cabe em 8 GB de VRAM).

```powershell
winget install Ollama.Ollama
ollama pull qwen2.5vl:7b
.venv\Scripts\python scripts\indexar_ncm.py   # índice da tabela NCM oficial (calculadora em :8080), gera data/ncm_indice.json
$env:NFIA_PROVEDOR_VISAO = "ollama"
```

Nota com NCM mas sem grupo IBS/CBS (as NF-e de hoje) não usa IA: o NCM é cruzado com a tabela oficial da calculadora (`app/impostos/por_ncm.py`). Atenção: 200009, 200013 e 200032 (medicamentos e absorventes) não têm lista de NCM na tabela, a calculadora aceita qualquer NCM; aqui elas só valem nos capítulos 30 e 9619. CFOP 7xxx é exportação (410004, imune).

Como a IA classifica foto de cupom (tudo de lista fechada, nada inventado): (1) o modelo traduz a descrição do cupom para termos da Tabela NCM; (2) uma busca local no índice oficial devolve 12 NCM candidatos e o modelo escolhe um; (3) a calculadora diz quais cClassTrib da lista valem para aquele NCM e o modelo escolhe entre elas. Toda classificação sai como estimativa, com confiança e motivo.

### Precisão medida (2026-12-21)

4 cupons FICTÍCIOS gerados por `scripts/gerar_cupons.py` (21 itens, fonte de cupom, ruído e rotação), gabarito conferido na calculadora. Medição: `scripts/avaliar_ollama.py`. RTX 4060 8 GB.

| Métrica | Acerto |
|---|---|
| Loja, CNPJ, total da nota | 4/4 (100%) |
| Itens encontrados | 21/21 |
| Descrição, quantidade e valor do item | 21/21 (100%) |
| NCM exato | 7/21 (33%) |
| NCM na posição certa (4 dígitos) | 11/21 (52%) |
| cClassTrib (tratamento na reforma) | 8/21 (38%) |
| Categoria | 8/21 (38%) |
| Item sem classificação | 2/21 (10%) |

Tempo: leitura cerca de 8 s por cupom; classificação cerca de 26 s por cupom (o primeiro pedido carrega o modelo e leva mais de 1 min).

Leitura honesta: a leitura da foto é confiável; a classificação fiscal com um modelo de 7B não é. Antes da busca no índice o acerto de NCM era 0% (o modelo inventava códigos). Erros típicos: escolhe 000001 quando a tabela permite a redução (manteiga, açúcar, creme dental) e confunde NCM vizinho (sabonete, ovos). Por isso a nota com XML ou QR usa a classificação da própria nota, e a da IA aparece marcada como estimativa.

## Configuração (variáveis de ambiente)

`NFIA_DB_PATH`, `NFIA_CALCULADORA_URL` (padrão `http://localhost:8080`), `NFIA_PROVEDOR_VISAO` (`demo`), `NFIA_REGIME_PADRAO` (`lucro_real`), `NFIA_CBS_2027` (10.4), `NFIA_IBS_UF_2027` (0.05), `NFIA_IBS_MUN_2027` (0.05), `NFIA_CORS` (`http://localhost:3000`), `NFIA_OLLAMA_URL` (`http://localhost:11434`), `NFIA_OLLAMA_MODELO` (`qwen2.5vl:7b`), `NFIA_INDICE_NCM` (`data/ncm_indice.json`), `NFIA_EXEMPLOS` (`exemplos/publicos`).
