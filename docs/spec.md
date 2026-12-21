# Spec: nota-fiscal-ia (v1)

> Projeto de portfólio público do Erik Zilli no GitHub. Base: `docs/viabilidade.md`. Decidido em 2026-12-21.

## O que é
App web que transforma cupom fiscal (NFC-e) e nota de fornecedor (NF-e) em dados organizados, mostra os gastos e estima quanto de imposto federal a compra paga hoje e quanto pagaria em 2027 com a reforma tributária (CBS/IBS).

## Entradas
1. **Foto do cupom** (principal): um modelo de visão lê loja, CNPJ, data, itens (descrição, qtde, unidade, valor) e total.
2. **Link/QR da NFC-e do RS (SVRS)**: busca direta no HTML público, sem captcha. Outros estados: NÃO acessar por servidor (bloqueiam robô). Só extrair a chave do QR.
3. **XML da NF-e**: parser local; traz NCM, CFOP, CST e, quando houver, grupos IBS/CBS.
4. **NFS-e (nota de serviço)** (Erik pediu, 2026-12-21): XML no padrão nacional (Ambiente Nacional da NFS-e) e PDF da DANFSe lido pela IA. Extrai prestador, tomador (sem expor CPF), código do serviço (cTribNac/NBS), valor, ISS e retenções. Reforma: serviço usa NBS na calculadora oficial; mostrar ISS hoje (fica até 2028) e CBS 2027. Confirmar o layout atual antes de implementar.

## Chave de 44 dígitos (decidido em 2026-12-21)
- Campo "cole a chave". Sem certificado digital (Erik não tem e não vai fazer): o sistema decodifica a chave (UF, ano/mês, CNPJ do emitente, modelo, série, número, dígito verificador), busca o nome e o endereço da empresa por CNPJ numa API pública gratuita (ex.: BrasilAPI) e, se for NFC-e do RS, puxa a nota completa no SVRS. Nos outros casos, mostra o que a chave revela e pede a foto ou o XML para completar.
- Fora do escopo: consulta por certificado A1 (distribuição DF-e) e serviços pagos que quebram captcha.

## Provedores de IA (plugáveis, nunca gastar sem OK do Erik)
- `ollama` (padrão no desenvolvimento): modelo de visão local e gratuito (ex.: qwen2.5vl:7b), roda na RTX 4060 de 8 GB.
- `anthropic`: opcional, só com chave do próprio usuário em `.env`. Nunca commitar chave.
- `demo`: notas de exemplo já processadas, para o site público funcionar sem IA nem custo.

## Classificação fiscal
O cupom não traz NCM. A IA escolhe NCM e cClassTrib de uma LISTA FECHADA (tabelas da calculadora oficial). Cada item guarda: código escolhido, confiança e motivo curto. Tudo marcado como "estimativa".

## Cálculo
- Hoje (parte federal): PIS/Cofins conforme premissa de regime (padrão: lucro real, 9,25%; mostrar a premissa e deixar trocar).
- 2027: CBS 10,4% efetiva (referência 10,5%, Res. Senado 61/2026) + IBS de teste 0,05% + 0,05%, com reduções da LC 214 (cesta básica zero, 60%, Imposto Seletivo). Motor: calculadora oficial da Receita (`ReceitaFederal/calculadora-rtc-regime-regular`, Java 25, MIT) rodando como serviço local; o backend Python chama por HTTP. Item que a calculadora recusa vira aviso, não erro.
- ICMS não muda em 2027: a tela explica isso.

## Telas (visual: Veryfi + Copilot Money, ver `design/referencias/`)
1. **Ler nota**: arrasta a foto, o XML ou cola o link. Animação do cupom à esquerda e itens "saltando" organizados à direita.
2. **Resultado da nota**: itens com categoria e classificação, total, bloco "imposto federal hoje x 2027" com selo de estimativa e premissas.
3. **Meus gastos**: total do mês, categorias em ícones redondos, variação de preço do mesmo produto entre compras, dica curta da IA.

## Login (decidido em 2026-12-21)
- Cadastro SIMPLES (Erik, 2026-12-21: "é apenas um produto para catálogo"): nome, e-mail e senha. Sem Google, sem confirmação de e-mail, sem recuperação de senha. Cada pessoa vê só as notas dela.
- Deixar isso EXPLÍCITO: aviso fixo na tela de cadastro e no README: "Projeto de portfólio (demonstração). Cadastro simplificado, sem verificação de e-mail. Não use uma senha que você usa em outros lugares e não envie notas com dados pessoais."
- Botão "Testar sem cadastro": entra numa conta de demonstração com notas de exemplo, sem precisar criar nada (recrutador testa em 1 clique). A conta demo é só leitura e volta ao estado original.
- Implementação no próprio backend (FastAPI): senha com hash (argon2), sessão por token, testes de acesso (um usuário não lê nota de outro).

## Stack
- `backend/`: Python 3.12, FastAPI, pydantic, httpx, SQLite, pytest (TDD).
- `frontend/`: Next.js + TypeScript.
- `calculadora/`: script que baixa, compila e sobe a calculadora oficial (não versionar o código dela).

## Regras
- Sem dado pessoal real: nada de CPF; notas de exemplo só de fonte pública ou fictícias marcadas como fictícias.
- Commits com autor Erik Zilli (já configurado no repo) + trailer Co-Authored-By. Sem push.
- Texto em pt-BR, sem travessão.
