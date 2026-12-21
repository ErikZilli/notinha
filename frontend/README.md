# Notinha (frontend)

> **Projeto de portfólio (demonstração). Cadastro simplificado, sem verificação de e-mail. Não use uma senha que você usa em outros lugares e não envie notas com dados pessoais.**

Next.js 16 + TypeScript. Três telas (Ler nota, Resultado da nota, Meus gastos) e cadastro/login simples com o botão **Testar sem cadastro** (conta de demonstração, só leitura). Visual: `../design/mockup.html`.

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
| `misto` | Foto, XML, link do QR e recálculo por regime no backend real (`NEXT_PUBLIC_API_URL`, padrão `http://localhost:8000`); login, nota de exemplo, lista e gastos ainda no mock. |
| `http` | Tudo no backend (quando `/auth/*`, `/notas/exemplo`, `GET /notas` e `/gastos` existirem). |

Exemplo: `NEXT_PUBLIC_API_MODE=misto npm run dev` com o backend rodando (`cd backend; .venv\Scripts\python -m uvicorn app.main:app --port 8000`).

## Testes

```bash
npx playwright install chromium   # uma vez
npm run test:e2e                   # fluxo demo, demo só leitura e cadastro, em 1440 e 390 px
node e2e/prints.mjs                # com o dev server no ar: prints do mockup e do app em e2e/prints/
```
