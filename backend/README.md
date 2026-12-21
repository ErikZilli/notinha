# backend

API em FastAPI que lê NF-e (XML), NFC-e (QR do RS) e foto de cupom (provedor demo por enquanto), e compara a parte federal do imposto hoje (PIS/Cofins) com 2027 (CBS + IBS de teste + IS), usando a calculadora oficial da Receita.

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

| Método | Rota | O que faz |
|---|---|---|
| POST | `/notas/xml` | multipart `arquivo` (XML da NF-e/NFC-e) |
| POST | `/notas/qr` | `{"url": "<URL do QR ou chave>", "regime": "lucro_real"}`. Só RS é buscado; outro estado volta 422 com `chave` e `uf` |
| POST | `/notas/foto` | multipart `arquivo` (imagem). Provedor `demo` devolve nota fictícia |
| GET | `/notas/{id}?regime=lucro_presumido` | nota salva; com `regime`, recalcula |

Erros seguem RFC 7807 (`application/problem+json`), com `detail` em pt-BR.

## Configuração (variáveis de ambiente)

`NFIA_DB_PATH`, `NFIA_CALCULADORA_URL` (padrão `http://localhost:8080`), `NFIA_PROVEDOR_VISAO` (`demo`), `NFIA_REGIME_PADRAO` (`lucro_real`), `NFIA_CBS_2027` (10.4), `NFIA_IBS_UF_2027` (0.05), `NFIA_IBS_MUN_2027` (0.05), `NFIA_CORS` (`http://localhost:3000`).
