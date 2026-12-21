from datetime import datetime
from decimal import Decimal

import pytest

from app.calculadora.client import (
    CalculadoraIndisponivel,
    ErroItem,
    OperacaoCalculo,
    ResultadoCalculo,
    ResultadoItem,
)
from app.config import Settings
from app.impostos.motor import comparar, premissas_padrao
from app.models import Classificacao, Emitente, IbsCbs, Item, Nota

CBS = Decimal("0.104")


class CalcFalsa:
    """Imita a calculadora: CBS 10,4% na base; cesta básica (200003) zerada; REG-013 sem IS em bebida."""

    def __init__(self) -> None:
        self.operacoes: list[OperacaoCalculo] = []

    async def calcular(self, op: OperacaoCalculo) -> ResultadoCalculo:
        self.operacoes.append(op)
        itens = []
        for i in op.itens:
            if i.ncm.startswith("2202") and i.imposto_seletivo is None:
                itens.append(ResultadoItem(i.numero, "INCONSISTENCIA_ENTRADA",
                                           erros=[ErroItem("REG-013", "IS", "Dados do Imposto Seletivo")]))
                continue
            if i.ncm == "99999999":
                itens.append(ResultadoItem(i.numero, "INCONSISTENCIA_ENTRADA",
                                           erros=[ErroItem("REG-011", "NCM não vinculada", "NCM 99999999 não vinculada")]))
                continue
            zero = i.c_class_trib == "200003"
            cbs = Decimal("0.00") if zero else (i.base_calculo * CBS).quantize(Decimal("0.01"))
            ibs = Decimal("0.00") if zero else (i.base_calculo * Decimal("0.001")).quantize(Decimal("0.01"))
            itens.append(ResultadoItem(i.numero, "CALCULO_SIMULADO", v_cbs=cbs, v_ibs=ibs,
                                       v_is=Decimal("0.00") if i.imposto_seletivo else None,
                                       p_cbs=Decimal("10.40")))
        return ResultadoCalculo(itens)


class CalcFora:
    async def calcular(self, op):
        raise CalculadoraIndisponivel("fora")


def _cls(ncm: str, ct: str, cst: str = "200") -> Classificacao:
    return Classificacao(ncm=ncm, c_class_trib=ct, cst_ibscbs=cst, confianca=0.9, motivo="teste")


def _cupom() -> Nota:
    return Nota(
        origem="qr", modelo="65", uf="RS", emitente=Emitente(nome="X"),
        itens=[
            Item(numero=1, descricao="ARROZ 5KG", valor_total=Decimal("27.90"), classificacao=_cls("10063021", "200003")),
            Item(numero=2, descricao="REFRI 2L", quantidade=Decimal("2"), valor_total=Decimal("18.98"),
                 classificacao=_cls("22021000", "000001", "000")),
            Item(numero=3, descricao="SABAO", valor_total=Decimal("10.00"), classificacao=_cls("34011190", "000001", "000")),
            Item(numero=4, descricao="ITEM DESCONHECIDO", valor_total=Decimal("5.00")),
        ],
    )


@pytest.fixture
def settings(tmp_path):
    return Settings(db_path=tmp_path / "t.db")


async def test_comparacao_cupom_lucro_real(settings):
    calc = CalcFalsa()
    res = await comparar(_cupom(), calc, premissas_padrao(settings))

    assert res.estimativa is True
    assert res.premissas.regime == "lucro_real"
    assert res.premissas.aliquota_pis_cofins == Decimal("9.25")
    arroz, refri, sabao, desconhecido = res.itens

    # Cesta básica: PIS/Cofins já é zero hoje e CBS/IBS zero em 2027.
    assert arroz.hoje == Decimal("0.00")
    assert arroz.ano_2027 == Decimal("0.00")
    assert arroz.fonte_classificacao == "ia"

    # Refri: 9,25% de 18,98 = 1,76 hoje; 2027 = CBS 1,97 + IBS 0,02 (com retry do IS no varejo).
    assert refri.hoje == Decimal("1.76")
    assert refri.cbs == Decimal("1.97")
    assert refri.ibs == Decimal("0.02")
    assert refri.imposto_seletivo == Decimal("0.00")
    assert refri.ano_2027 == Decimal("1.99")
    assert any("Imposto Seletivo" in a for a in refri.avisos)

    assert sabao.hoje == Decimal("0.93")
    assert sabao.ano_2027 == Decimal("1.05")

    assert desconhecido.ano_2027 is None
    assert desconhecido.hoje is None
    assert "sem classificação fiscal" in desconhecido.avisos[0]

    # Totais só com itens calculados nos dois lados.
    assert res.total_hoje == Decimal("2.69")
    assert res.total_2027 == Decimal("3.04")
    assert res.diferenca == Decimal("0.35")
    assert res.itens_calculados == 3
    assert res.itens_sem_calculo == 1

    # Segunda chamada só com o refri, agora com grupo do IS (CST 200 / 200007).
    assert len(calc.operacoes) == 2
    reenvio = calc.operacoes[1].itens
    assert [i.numero for i in reenvio] == [2]
    assert reenvio[0].imposto_seletivo.cst == "200"
    assert reenvio[0].imposto_seletivo.c_class_trib == "200007"
    assert calc.operacoes[0].municipio == "4314902"  # capital do RS quando a nota não traz
    assert calc.operacoes[0].dh_fato_gerador.year == 2027


async def test_regime_presumido_muda_hoje(settings):
    premissas = premissas_padrao(settings, regime="lucro_presumido")
    res = await comparar(_cupom(), CalcFalsa(), premissas)
    assert res.premissas.aliquota_pis_cofins == Decimal("3.65")
    assert res.itens[2].hoje == Decimal("0.37")


def test_regime_invalido(settings):
    with pytest.raises(ValueError):
        premissas_padrao(settings, regime="simples_magico")


async def test_nfe_usa_classificacao_e_pis_cofins_da_propria_nota(settings):
    nota = Nota(
        origem="xml", modelo="55", uf="MA",
        emitente=Emitente(municipio_ibge="2111300"),
        itens=[Item(numero=1, descricao="P", ncm="22030000", valor_total=Decimal("100.00"),
                    v_pis=Decimal("1.65"), v_cofins=Decimal("7.60"),
                    ibscbs=IbsCbs(cst="000", c_class_trib="000001"))],
    )
    calc = CalcFalsa()
    res = await comparar(nota, calc, premissas_padrao(settings))
    item = res.itens[0]
    assert item.fonte_classificacao == "nota"
    assert item.fonte_hoje == "nota"
    assert item.hoje == Decimal("9.25")
    assert item.ano_2027 == Decimal("10.50")
    assert calc.operacoes[0].municipio == "2111300"
    assert calc.operacoes[0].itens[0].ncm == "22030000"


async def test_item_recusado_pela_calculadora_vira_aviso(settings):
    nota = Nota(origem="qr", uf="RS", itens=[
        Item(numero=1, descricao="Q", valor_total=Decimal("10.00"), classificacao=_cls("99999999", "000001", "000")),
    ])
    res = await comparar(nota, CalcFalsa(), premissas_padrao(settings))
    item = res.itens[0]
    assert item.ano_2027 is None
    assert item.estado_calculadora == "INCONSISTENCIA_ENTRADA"
    assert "REG-011" in item.avisos[0]
    assert res.total_2027 == Decimal("0.00")


async def test_calculadora_fora_do_ar_nao_quebra(settings):
    res = await comparar(_cupom(), CalcFora(), premissas_padrao(settings))
    assert res.total_2027 == Decimal("0.00")
    assert all(i.ano_2027 is None for i in res.itens)
    assert any("indisponível" in a for a in res.avisos)


async def test_sem_calculadora_configurada(settings):
    res = await comparar(_cupom(), None, premissas_padrao(settings))
    assert any("indisponível" in a for a in res.avisos)


async def test_premissas_explicam_icms(settings):
    res = await comparar(_cupom(), CalcFalsa(), premissas_padrao(settings))
    texto = " ".join(res.premissas.notas)
    assert "ICMS" in texto
    assert res.premissas.cbs_2027 == Decimal("10.4")
    assert res.premissas.ibs_uf_2027 == Decimal("0.05")
    assert res.premissas.ibs_mun_2027 == Decimal("0.05")
