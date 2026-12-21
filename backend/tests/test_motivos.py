"""Regressão do bug do forno exportado (selo de cesta básica, PIS/Cofins hoje em exportação) e dos motivos."""
from decimal import Decimal

import pytest

from app.impostos.motivos import motivo_2027
from app.impostos.motor import comparar, premissas_padrao
from app.impostos.por_ncm import ClassificadorPorNcm
from app.models import Item, Nota
from app.parsers.nfe_xml import parse_nfe_xml
from tests.fakes import CalcFalsa


@pytest.fixture
def settings(tmp_path):
    from app.config import Settings

    return Settings(db_path=tmp_path / "t.db")


class Validador:
    async def par_valido(self, ncm, cct, data):
        return False


async def test_exportacao_zero_hoje_e_2027_com_motivo_certo(settings, fixture_bytes):
    nota = parse_nfe_xml(fixture_bytes("nfe/nfe_sc_exportacao_nfelib.xml"))
    for item in nota.itens:  # como o serviço faz: NCM da nota pela tabela; CFOP 7xxx -> 410004
        item.classificacao = await ClassificadorPorNcm(Validador()).classificar(item.ncm, item.cfop)
    res = await comparar(nota, CalcFalsa(), premissas_padrao(settings))
    assert res.total_hoje == Decimal("0.00") and res.total_2027 == Decimal("0.00") and res.diferenca == Decimal("0.00")
    for linha in res.itens:
        assert linha.hoje == Decimal("0.00") and linha.fonte_hoje == "nota"
        assert linha.tratamento_2027 == "zero"
        assert linha.motivo_2027.codigo == "exportacao_imune"
        assert linha.motivo_2027.rotulo == "exportação, imune"
        assert any("Exportação" in a for a in linha.avisos)
    assert res.motivo_sem_imposto == "Exportação: imune a PIS/Cofins hoje e a CBS/IBS em 2027."


async def test_cst_pis_sem_debito_zera_hoje(settings):
    item = Item(numero=1, descricao="X", ncm="84714900", cst_pis="06", valor_total=Decimal("100"))
    item.classificacao = await ClassificadorPorNcm(Validador()).classificar("84714900")
    res = await comparar(Nota(origem="xml", itens=[item]), CalcFalsa(), premissas_padrao(settings))
    assert res.itens[0].hoje == Decimal("0.00")
    assert any("CST 06" in a for a in res.itens[0].avisos)
    assert res.motivo_sem_imposto is None  # 2027 não é zero


async def test_pis_do_xml_continua_valendo(settings):
    item = Item(numero=1, descricao="X", ncm="84714900", cst_pis="01", v_pis=Decimal("1.65"), v_cofins=Decimal("7.60"),
                valor_total=Decimal("100"))
    item.classificacao = await ClassificadorPorNcm(Validador()).classificar("84714900")
    res = await comparar(Nota(origem="xml", itens=[item]), CalcFalsa(), premissas_padrao(settings))
    assert res.itens[0].hoje == Decimal("9.25") and res.itens[0].motivo_2027.codigo == "padrao"


@pytest.mark.parametrize("cst,cct,cfop,trat,red,codigo", [
    ("200", "200003", "5102", "zero", Decimal("100"), "cesta_basica"),
    ("200", "200014", "5102", "zero", Decimal("100"), "hortifruti"),
    ("410", "410004", "7101", "zero", None, "exportacao_imune"),
    ("200", "200003", "7101", "zero", Decimal("100"), "exportacao_imune"),  # CFOP de exportação vence
    ("410", "410999", "5102", "zero", None, "imune"),
    ("400", "400001", "5102", "zero", None, "isento"),
    ("200", "200034", "5102", "reduzida", Decimal("60"), "alimentos_reducao_60"),
    ("200", "200035", "5102", "reduzida", Decimal("60"), "higiene_limpeza_reducao_60"),
    ("200", "200099", "5102", "reduzida", Decimal("30"), "reducao_30"),
    ("200", "200098", "5102", "reduzida", Decimal("60.00"), "reducao_60"),
    ("000", "000001", "5102", "padrao", None, "padrao"),
    ("000", "000001", "5102", "seletivo", None, "seletivo"),
    ("200", "200097", "5102", "zero", Decimal("100"), "aliquota_zero"),
])
def test_cada_motivo_e_distinto(cst, cct, cfop, trat, red, codigo):
    m = motivo_2027(cst, cct, cfop, trat, red)
    assert m.codigo == codigo and m.rotulo and m.detalhe


def test_sem_tratamento_sem_motivo():
    assert motivo_2027("000", "000001", None, None, None) is None


def test_origem_das_notas(tmp_path, fixture_bytes):
    import shutil

    from fastapi.testclient import TestClient

    from app.config import Settings
    from app.main import create_app

    pasta = tmp_path / "pub" / "nfe"
    pasta.mkdir(parents=True)
    from tests.conftest import FIXTURES

    shutil.copy(FIXTURES / "nfe/nfe_sc_exportacao_nfelib.xml", pasta / "nfe-sc-exportacao-fornos.xml")
    with TestClient(create_app(Settings(db_path=tmp_path / "t.db", exemplos_dir=tmp_path / "pub"),
                               calculadora=CalcFalsa())) as c:
        t = c.post("/auth/cadastro", json={"nome": "A", "email": "a@b.com", "senha": "senha-forte-1"}).json()["token"]
        h = {"Authorization": f"Bearer {t}"}
        pub = c.post("/exemplos/nfe-sc-exportacao/ler", headers=h).json()
        assert (pub["origem"], pub["ficticia"]) == ("exemplo_publico", False)
        assert c.post("/notas/exemplo", headers=h).json()["origem"] == "ficticia"
        assert c.get("/notas", headers=h).json()[0]["origem"] == "exemplo_publico"
        xml = c.post("/notas/xml", headers=h, files={"arquivo": ("n.xml", fixture_bytes("nfe/nfe_com_ibscbs_receita.xml"),
                                                                 "application/xml")}).json()
        assert (xml["origem"], xml["ficticia"]) == ("usuario", False)


def test_nfe_traz_numero_serie_e_composicao_do_total(fixture_bytes):
    nota = parse_nfe_xml(fixture_bytes("nfe/nfe_sc_exportacao_nfelib.xml"))
    assert (nota.numero, nota.serie) == ("29248", "3")
    assert nota.soma_itens == Decimal("56640.02")
    c = nota.composicao_total
    assert c.produtos == Decimal("56640.02") and c.frete == Decimal("7597.02") and c.total == Decimal("64237.04")
    assert c.diferenca == Decimal("7597.02")
    assert c.explicacao == "O total inclui frete de R$ 7.597,02, que não está nos itens."


def test_composicao_sem_diferenca_nao_explica(fixture_bytes):
    nota = parse_nfe_xml(fixture_bytes("nfe/nfe_com_ibscbs_receita.xml"))
    assert nota.composicao_total is None or nota.composicao_total.explicacao is None


async def test_notas_das_premissas_dependem_dos_itens(settings, fixture_bytes):
    nota = parse_nfe_xml(fixture_bytes("nfe/nfe_sc_exportacao_nfelib.xml"))
    for item in nota.itens:
        item.classificacao = await ClassificadorPorNcm(Validador()).classificar(item.ncm, item.cfop)
    notas = (await comparar(nota, CalcFalsa(), premissas_padrao(settings))).premissas.notas
    assert not any("Cesta básica" in n for n in notas)
    assert not any("por IA" in n for n in notas)
    assert not any("9.25" in n for n in notas)
    assert any("Exportação" in n for n in notas)
    arroz = Item(numero=1, descricao="ARROZ", ncm="10063021", valor_total=Decimal("10"))
    arroz.classificacao = (await ClassificadorPorNcm(Validador()).classificar("10063021")).model_copy(
        update={"c_class_trib": "200003", "cst_ibscbs": "200", "fonte": "ia"})
    notas = (await comparar(Nota(origem="foto", itens=[arroz]), CalcFalsa(), premissas_padrao(settings))).premissas.notas
    assert any("Cesta básica" in n for n in notas) and any("por IA" in n for n in notas)
    assert any("9,25%" in n for n in notas)
