# Respostas gravadas da calculadora oficial

Gravadas em 2026-12-21 da calculadora `ReceitaFederal/calculadora-rtc-regime-regular` (commit `0d4b073`, banco V0074) rodando local, endpoint `POST /api/calculadora/observabilidade/regime-geral`, fato gerador 2027-03-10, RS/Porto Alegre, CBS 10,4% + IBS 0,05% + 0,05%.

| Arquivo | Itens |
|---|---|
| `resposta_arroz_refri_2027.json` | 1: arroz 5 kg R$ 27,90 (NCM 10063021, CST 200, cClassTrib 200003, cesta básica). 2: refrigerante 2 x R$ 9,49 (NCM 22021000, CST 000, cClassTrib 000001; IS CST 200 / 200007, venda no varejo de bem tributado antes) |
| `resposta_refri_sem_is_2027.json` | Mesmo pedido sem o grupo do IS: item 2 volta `INCONSISTENCIA_ENTRADA` (REG-013) |
