from datetime import datetime
from decimal import Decimal

import pytest

from app.parsers.nfe_xml import NotaInvalida, parse_nfe_xml


def test_procnfe_cabecalho(fixture_bytes):
    nota = parse_nfe_xml(fixture_bytes("nfe/procnfe_sped_nfe.xml"))
    assert nota.chave == "43180906929383000163550010000000261000010301"
    assert nota.modelo == "55"
    assert nota.origem == "xml"
    assert nota.uf == "RS"
    assert nota.emitente.cnpj == "06929383000163"
    assert nota.emitente.nome == "UMA RAZAO SOCIAL DE TESTE QUALQUER"
    assert nota.data_emissao == datetime.fromisoformat("2018-09-25T00:00:00-03:00")
    assert nota.total == Decimal("500.00")


def test_procnfe_item_com_csosn_e_pis_cofins(fixture_bytes):
    nota = parse_nfe_xml(fixture_bytes("nfe/procnfe_sped_nfe.xml"))
    assert len(nota.itens) == 1
    item = nota.itens[0]
    assert item.numero == 1
    assert item.descricao == "UM PRODUTO TESTE QUALQUER"
    assert item.codigo == "11007"
    assert item.ncm == "64011000"
    assert item.cfop == "6101"
    assert item.cst_icms == "202"  # CSOSN do Simples cai no mesmo campo
    assert item.cst_pis == "49"
    assert item.cst_cofins == "49"
    assert item.quantidade == Decimal("10.0000")
    assert item.unidade == "UN"
    assert item.valor_unitario == Decimal("50")
    assert item.valor_total == Decimal("500.00")
    assert item.v_pis == Decimal("0.00")
    assert item.v_cofins == Decimal("0.00")
    assert item.ibscbs is None


def test_nfe_com_grupo_ibscbs(fixture_bytes):
    nota = parse_nfe_xml(fixture_bytes("nfe/nfe_com_ibscbs_receita.xml"))
    assert nota.chave == "21250911111111000111558890000000051003360290"
    assert nota.uf == "MA"
    assert nota.emitente.municipio_ibge == "2111300"
    item = nota.itens[0]
    assert item.cst_icms == "00"
    assert item.v_icms == Decimal("0.00")
    assert item.cst_pis == "09"
    assert item.v_pis is None
    g = item.ibscbs
    assert g is not None
    assert g.cst == "200"
    assert g.c_class_trib == "200022"
    assert g.v_bc == Decimal("100.00")
    assert g.p_ibs_uf == Decimal("10.00")
    assert g.p_ibs_mun == Decimal("5.00")
    assert g.p_cbs == Decimal("2.00")
    assert g.p_red_cbs == Decimal("100.00")
    assert g.v_cbs == Decimal("0.00")
    assert g.v_ibs == Decimal("0.00")


@pytest.mark.parametrize(
    "conteudo",
    [b"", b"nao e xml", b"<html><body>oi</body></html>", b"<NFe xmlns='x'><infNFe/></NFe>"],
)
def test_xml_invalido_levanta_erro(conteudo):
    with pytest.raises(NotaInvalida):
        parse_nfe_xml(conteudo)


def test_xml_com_entidade_externa_nao_resolve(tmp_path):
    segredo = tmp_path / "segredo.txt"
    segredo.write_text("SEGREDO")
    xxe = (
        f'<?xml version="1.0"?><!DOCTYPE x [<!ENTITY e SYSTEM "file:///{segredo.as_posix()}">]>'
        '<NFe xmlns="http://www.portalfiscal.inf.br/nfe"><infNFe Id="NFe1"><emit><xNome>&e;</xNome>'
        "</emit></infNFe></NFe>"
    ).encode()
    try:
        nota = parse_nfe_xml(xxe)
    except NotaInvalida:
        return
    assert "SEGREDO" not in (nota.emitente.nome or "")
