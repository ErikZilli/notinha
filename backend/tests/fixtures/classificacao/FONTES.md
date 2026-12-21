# Base de teste da classificação (NCM e cClassTrib)

- **Origem:** dados abertos do Portal da Transparência, "Notas Fiscais", outubro/2024
  (https://portaldatransparencia.gov.br/download-de-dados/notas-fiscais/202410). São itens de NF-e
  emitidas para órgãos federais. Dado público, Lei de Acesso à Informação.
- **O que fica:** só a descrição do produto (como o emitente escreveu), o NCM, o CFOP, a UF e o número
  de emitentes que concordaram. Nada de CNPJ, razão social, chave ou CPF. Descrição com 11 dígitos
  seguidos ou com "CPF" é descartada.
- **Gabarito do NCM:** consenso. A mesma descrição precisa vir de 2 ou mais emitentes diferentes, e
  vale o NCM informado pela maioria (pelo menos 60%). Isso filtra o NCM errado de um emitente só, mas
  não todo erro: a base ainda tem algum ruído (ex.: "COCO SECO" em 2306).
- **Gabarito da cClassTrib:** derivado do NCM do gabarito pela tabela oficial da calculadora
  (`app/impostos/por_ncm.py`).
- **Treino e teste:** sorteio fixo pelo hash da descrição. Regras e dicionário são ajustados só olhando o
  treino; os números do README são do teste.
- **Limite:** a descrição de NF-e é mais longa que a de cupom (menos abreviação). Os 33 itens dos cupons
  públicos do RS não entram no gabarito porque a página do SVRS não mostra NCM.

Gerado por `scripts/montar_base_classificacao.py <zip> 14`.
