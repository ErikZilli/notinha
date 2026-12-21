# Notinha (frontend)

> **Projeto de portfólio (demonstração). Cadastro simplificado, sem verificação de e-mail. Não use uma senha que você usa em outros lugares e não envie notas com dados pessoais.**

Next.js 16 + TypeScript. Três telas (Ler nota, Resultado da nota, Meus gastos) e cadastro/login simples com o botão **Testar sem cadastro** (conta de demonstração, só leitura). Visual: `../design/mockup.html`.

## Telas

Ler nota (foto, XML, link do QR, chave de 44 dígitos e exemplos públicos), Resultado da nota, Meus gastos,
Minhas notas (busca, abrir, excluir), Minha conta (dados, senha, sair, excluir) e a página 404.
Os exemplos públicos do modo mock saem de `backend/exemplos/publicos` (`python scripts/gerar_exemplos.py`).

## Rodar

```bash
cd frontend
npm install
npm run dev          # http://localhost:3000
```

## API

As telas só falam com `src/lib/api` (`NotinhaApi`, tipos em `types.ts` iguais ao contrato do backend). O modo vem de `NEXT_PUBLIC_API_MODE`:

| Modo | O que faz |
|---|---|
| `mock` (padrão) | Tudo no navegador, com os dados fictícios do mockup. Contas ficam no `localStorage` deste navegador. |
| `http` | Backend real em `NEXT_PUBLIC_API_URL` (padrão `http://localhost:8000`). Enquanto `GET /gastos` não existir, a tela de gastos monta o básico (total, curva e últimas notas) a partir de `GET /notas`. |

Exemplo, com o backend rodando (`cd backend; .venv\Scripts\python -m uvicorn app.main:app --port 8000`):

```powershell
$env:NEXT_PUBLIC_API_MODE="http"; npm run dev
```

## Testes

```bash
npx playwright install chromium   # uma vez
npm run test:e2e                   # fluxo demo, demo só leitura e cadastro, em 1440 e 390 px
node e2e/prints.mjs                # com o dev server no ar: prints do mockup e do app em e2e/prints/ (app: só o app)
node e2e/http-smoke.mjs            # com o app em modo http: cadastro, exemplos, notas e conta contra o backend real
```
