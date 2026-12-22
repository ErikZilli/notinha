# Notinha

Leitor de nota fiscal brasileira com IA local, que organiza os gastos e estima quanto de imposto federal a compra paga hoje e quanto pagaria em 2027, com a reforma tributária (CBS + IBS).

> Projeto de portfólio (demonstração). Cadastro simplificado, sem verificação de e-mail. Não use uma senha que você usa em outro lugar.

## O que faz

- **Lê a nota de vários jeitos:** foto do cupom (IA de visão rodando local, via Ollama), XML de NF-e e NFS-e, link/QR da NFC-e do RS e chave de 44 dígitos (decodifica a chave e busca a empresa pelo CNPJ).
- **Classifica cada item** (NCM e cClassTrib) em camadas: dicionário, busca semântica em 31 mil descrições reais e um modelo de texto escolhendo de uma lista fechada. A correção do usuário vira regra da conta.
- **Compara o imposto federal hoje x 2027:** PIS/Cofins de hoje (lucro real ou presumido) contra CBS + IBS de teste, com cesta básica zerada e Imposto Seletivo, usando a calculadora oficial da Receita Federal rodando localmente. Tudo marcado como estimativa, com as premissas na tela.
- **Meus gastos:** total do mês, categorias e variação de preço do mesmo produto entre compras.
- **Testar sem cadastro:** conta de demonstração com notas de exemplo, em 1 clique.

## Números

| Medida | Resultado |
|---|---|
| Leitura da foto (4 cupons de teste) | 100% dos campos |
| NCM, 4 dígitos (164 itens reais) | 33% → 81% com a classificação em camadas |
| cClassTrib | 54% → 87% |
| Testes automáticos | backend (pytest) + E2E (Playwright) |

## Stack

- **Backend:** Python, FastAPI, argon2 (senha), Ollama (qwen2.5vl para foto, qwen3 + bge-m3 para classificação).
- **Frontend:** Next.js + TypeScript, Playwright.
- **Calculadora:** API oficial da Receita (Java 25 + Spring Boot), em `calculadora/`.

## Rodar local

```powershell
# 1. Calculadora oficial (JDK 25)
powershell -ExecutionPolicy Bypass -File calculadora\setup.ps1      # sobe em :8080

# 2. Backend
cd backend
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m uvicorn app.main:app --port 8000

# 3. Frontend
cd ..\frontend
npm install
npm run dev                                                          # http://localhost:3000
```

Detalhes da API em [`backend/README.md`](backend/README.md). Decisões e limites (por que só o RS no QR, por que sem certificado digital) em [`docs/viabilidade.md`](docs/viabilidade.md) e [`docs/spec.md`](docs/spec.md).

## Limites honestos

- A SEFAZ de SC, SP e PR bloqueia consulta automática do QR; o projeto não contorna isso.
- Cupom não traz NCM: a classificação é estimada e sempre rotulada assim.
- Alíquota do Imposto Seletivo ainda não está definida em lei.

Dados de exemplo são públicos (Portal da Transparência) ou fictícios. Nenhum CPF real.
