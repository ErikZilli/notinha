# Notinha (frontend)

> **Projeto de portfólio (demonstração). Cadastro simplificado, sem verificação de e-mail. Não use uma senha que você usa em outros lugares e não envie notas com dados pessoais.**

Next.js 16 + TypeScript. Três telas (Ler nota, Resultado da nota, Meus gastos) e cadastro/login simples com o botão **Testar sem cadastro** (conta de demonstração, só leitura). Visual: `../design/mockup.html`.

## Telas

Ler nota (foto, câmera direta no celular, XML, link do QR, chave de 44 dígitos e exemplos públicos),
Resultado da nota (corrigir nome, categoria e NCM pela tabela oficial; a correção vale para as próximas notas),
Meus gastos (mês a mês, CSV), Minhas notas (busca, período, paginação, CSV, excluir com desfazer),
Minha conta (dados, senha, sair, excluir) e a página 404.

O selo do tratamento em 2027 usa o `motivo_2027` que o backend manda (exportação imune, cesta básica,
hortifrúti, redução de 60%...), nunca a alíquota zero sozinha.
Os exemplos públicos do modo mock saem de `backend/exemplos/publicos` (`python scripts/gerar_exemplos.py`).

## Rodar

```bash
cd frontend
npm install
npm run dev          # http://localhost:3000
```

**App instalável (PWA):** `src/app/manifest.ts`, ícones em `public/` (`python scripts/gerar_icones.py`) e
`public/sw.js`, que só guarda a página "Sem conexão" (nenhum dado de nota fica em cache). O service worker
só é registrado em produção (`npm run build && npm start`); o botão "Instalar o app" aparece quando o
navegador oferece a instalação.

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

Os testes e prints usam a porta **3001** (a 3000 fica livre para quem estiver testando o app à mão) e
uma pasta de build separada, `.next-testes`, para rodar ao lado do `npm run dev` da 3000.

```bash
npx playwright install chromium   # uma vez
npm run test:e2e                   # sobe o next na 3001 (modo mock) e testa tudo em 1440 e 390 px
node e2e/prints.mjs                # com o next da 3001 no ar: prints do mockup e do app em e2e/prints/ (app: só o app)
node e2e/http-smoke.mjs            # com o next da 3001 em modo http: fluxo contra o backend real (use a API na 8001)
```

Para subir o servidor de testes à mão: `NEXT_PUBLIC_API_MODE=mock NEXT_DIST_DIR=.next-testes npx next dev --port 3001`.
