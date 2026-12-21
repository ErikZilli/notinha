from datetime import datetime
from decimal import Decimal

import pytest

from app.parsers.nfe_xml import NotaInvalida
from app.parsers.nfse_xml import eh_nfse, parse_nfse_xml
from app.parsers.xml_nota import parse_xml_nota


def test_detecta_nfse_pelo_namespace(fixture_bytes):
    assert eh_nfse(fixture_bytes("nfse/nfse_com_ibscbs_receita.xml")) is True
    assert eh_nfse(fixture_bytes("nfe/procnfe_sped_nfe.xml")) is False


def test_nfse_com_ibscbs(fixture_bytes):
    nota = parse_nfse_xml(fixture_bytes("nfse/nfse_com_ibscbs_receita.xml"))
    assert nota.modelo == "nfse"
    assert nota.origem == "xml"
    assert nota.chave == "41137002211111111000111000000000022826054848833960"
    assert nota.numero == "228"
    assert nota.uf == "PR"
    assert nota.emitente.cnpj == "11111111000111"
    assert nota.emitente.nome == "EMPRESA EMITENTE EXEMPLO LTDA"
    assert nota.emitente.municipio_ibge == "4113700"
    assert nota.data_emissao == datetime.fromisoformat("2026-05-18T18:20:52-03:00")
    assert nota.total == Decimal("1000.00")
    item = nota.itens[0]
    assert len(nota.itens) == 1
    assert item.descricao == "Análise e desenvolvimento de sistemas."
    assert item.nbs == "101011100"
    assert item.valor_total == Decimal("1000.00")
    assert item.ibscbs.cst == "000" and item.ibscbs.c_class_trib == "000001"
    s = nota.servico
    assert s.codigo_tributacao_nacional == "010101"
    assert s.municipio_incidencia == "Londrina"
    assert s.competencia == "2026-04-29"
    assert s.simples_nacional is False  # opSimpNac 1 = não optante
    assert s.tomador_nome == "TOMADOR EXEMPLO LTDA"
    assert s.tomador_documento == "22222222000122"
    assert s.iss_base == Decimal("1000.00")
    assert s.iss_aliquota == Decimal("5.00")
    assert s.iss_valor == Decimal("50.00")
    assert s.iss_retido is False
    assert s.cbs_informada == Decimal("8.55")
    assert s.ibs_informado == Decimal("0.95")


def test_nfse_tomador_cpf_fica_oculto_e_retencoes(fixture_bytes):
    nota = parse_nfse_xml(fixture_bytes("nfse/nfse_ficticia_cpf_retencoes.xml"))
    s = nota.servico
    assert s.tomador_documento == "CPF oculto"
    assert "11144477735" not in nota.model_dump_json()
    assert s.iss_retido is True
    assert s.retencoes.irrf == Decimal("15.00")
    assert s.retencoes.csll == Decimal("10.00")
    assert s.retencoes.pis == Decimal("6.50")
    assert s.retencoes.cofins == Decimal("30.00")
    assert s.retencoes.total == Decimal("111.50")
    assert s.valor_liquido == Decimal("888.50")
    item = nota.itens[0]
    assert item.v_pis == Decimal("6.50") and item.v_cofins == Decimal("30.00")
    assert item.ibscbs is None


def test_despachante_escolhe_parser(fixture_bytes):
    assert parse_xml_nota(fixture_bytes("nfse/nfse_sem_ibscbs_receita.xml")).modelo == "nfse"
    assert parse_xml_nota(fixture_bytes("nfe/procnfe_sped_nfe.xml")).modelo == "55"


def test_nfse_sem_infnfse():
    with pytest.raises(NotaInvalida):
        parse_nfse_xml(b'<NFSe xmlns="http://www.sped.fazenda.gov.br/nfse"><x/></NFSe>')


def test_dps_sem_envelope_da_nfse(fixture_bytes):
    nota = parse_nfse_xml(fixture_bytes("nfse/dps_regime_normal_nfelib.xml"))
    assert nota.modelo == "nfse"
    assert nota.uf == "SC"  # do cLocEmi 4202404
    assert nota.total == Decimal("20.00")
    assert nota.servico.iss_valor is None
    assert nota.servico.retencoes.cp == Decimal("0.40")
    assert any("DPS" in a for a in nota.avisos)
