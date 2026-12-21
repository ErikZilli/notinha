from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.gastos import FUSO, calcular_gastos, intervalo_historico, mes_valido
from app.models import ComparacaoImpostos, Item, Nota, NotaProcessada, Premissas

BR = timezone(timedelta(hours=-3))


def _premissas() -> Premissas:
    return Premissas(regime="lucro_real", aliquota_pis_cofins=Decimal("9.25"), cbs_2027=Decimal("10.4"),
                     ibs_uf_2027=Decimal("0.05"), ibs_mun_2027=Decimal("0.05"),
                     dh_fato_gerador_2027=datetime(2027, 3, 10, tzinfo=BR))


def _nota(id_: int, data: datetime, itens: list[tuple[str, str, str, str]], hoje_imp: str = "1.00") -> NotaProcessada:
    """itens: (nome, categoria, qtd, preço unitário)."""
    its = [
        Item(numero=n, descricao=nome.upper(), nome=nome, categoria=cat, quantidade=Decimal(q),
             valor_unitario=Decimal(p), valor_total=(Decimal(q) * Decimal(p)).quantize(Decimal("0.01")))
        for n, (nome, cat, q, p) in enumerate(itens, start=1)
    ]
    imp = ComparacaoImpostos(premissas=_premissas(), itens=[], total_hoje=Decimal(hoje_imp), total_2027=Decimal("0"),
                             diferenca=Decimal("0"), itens_calculados=0, itens_sem_calculo=0)
    return NotaProcessada(id=id_, status="processada", ficticia=False, impostos=imp,
                          nota=Nota(origem="foto", data_emissao=data, emitente={"nome": f"Loja {id_}"},
                                    itens=its, total=sum((i.valor_total for i in its), Decimal("0"))))


HOJE = datetime(2026, 12, 21, 15, 0, tzinfo=BR)
NOTAS = [
    _nota(1, datetime(2026, 10, 8, 10, tzinfo=BR), [("Arroz 5 kg", "alimentos", "1", "25.00")], "0.50"),
    _nota(2, datetime(2026, 11, 5, 10, tzinfo=BR), [("Arroz 5 kg", "alimentos", "1", "26.00"),
                                                   ("Sabonete", "higiene", "2", "2.50")], "0.60"),
    _nota(3, datetime(2026, 11, 28, 10, tzinfo=BR), [("Cerveja", "bebidas", "6", "4.00")], "2.00"),  # depois do dia 21
    _nota(4, datetime(2026, 12, 2, 10, tzinfo=BR), [("Arroz 5 kg", "alimentos", "1", "28.60"),
                                                   ("Cerveja", "bebidas", "6", "4.20")], "2.10"),
    _nota(5, datetime(2026, 12, 15, 23, 30, tzinfo=BR), [("Sabonete", "higiene", "1", "2.55")], "0.20"),
]


def test_totais_do_mes_e_mesmo_periodo_anterior():
    g = calcular_gastos(NOTAS, "2026-12", HOJE)
    assert g.mes == "2026-12"
    assert g.ate_dia == 21
    assert g.total == Decimal("56.35")  # 28,60 + 25,20 + 2,55
    assert g.total_anterior_mesmo_periodo == Decimal("31.00")  # só nota 2 (a 3 é do dia 28)
    assert g.variacao_pct == Decimal("81.8")
    assert g.notas_lidas == 2
    assert g.imposto_federal_estimado == Decimal("2.30")


def test_acumulado_por_dia():
    g = calcular_gastos(NOTAS, "2026-12", HOJE)
    assert len(g.acumulado.atual) == 21
    assert g.acumulado.atual[0].valor == Decimal("0")
    assert g.acumulado.atual[1].dia == 2 and g.acumulado.atual[1].valor == Decimal("53.80")
    assert g.acumulado.atual[-1].valor == Decimal("56.35")
    assert g.acumulado.anterior[4].valor == Decimal("31.00")
    assert len(g.acumulado.anterior) == 21


def test_categorias_com_variacao():
    g = calcular_gastos(NOTAS, "2026-12", HOJE)
    cats = {c.categoria: c for c in g.categorias}
    assert [c.categoria for c in g.categorias] == ["alimentos", "bebidas", "higiene"]
    assert cats["alimentos"].total == Decimal("28.60")
    assert cats["alimentos"].variacao_pct == Decimal("10.0")
    assert cats["higiene"].variacao_pct == Decimal("-49.0")
    assert cats["bebidas"].variacao_pct == Decimal("0")  # sem base no mês anterior


def test_variacao_de_preco_do_mesmo_produto():
    g = calcular_gastos(NOTAS, "2026-12", HOJE)
    precos = {p.produto: p for p in g.precos}
    arroz = precos["Arroz 5 kg"]
    assert arroz.categoria == "alimentos"
    assert [(h.mes, h.preco) for h in arroz.historico] == [("2026-10", Decimal("25.00")), ("2026-11", Decimal("26.00")),
                                                          ("2026-12", Decimal("28.60"))]
    assert g.precos[0].produto == "Arroz 5 kg"  # maior variação primeiro
    assert "Cerveja" in precos and "Sabonete" in precos


def test_dica_aponta_maior_alta():
    g = calcular_gastos(NOTAS, "2026-12", HOJE)
    assert g.dica is not None
    assert "Arroz 5 kg" in g.dica.titulo
    assert "10%" in g.dica.titulo
    assert "(nov/2026)" in g.dica.texto and "(dez/2026)" in g.dica.texto


def test_mes_passado_vai_ate_o_fim():
    g = calcular_gastos(NOTAS, "2026-11", HOJE)
    assert g.ate_dia == 30
    assert g.total == Decimal("55.00")
    assert g.notas_lidas == 2


def test_sem_notas():
    g = calcular_gastos([], "2026-12", HOJE)
    assert g.total == Decimal("0") and g.variacao_pct == Decimal("0")
    assert g.categorias == [] and g.precos == [] and g.dica is None


def test_fuso_brasil_conta_dia_local():
    # 23h30 de 15/12 em Brasília é 02h30 de 16/12 em UTC: tem de contar no dia 15.
    g = calcular_gastos([NOTAS[4]], "2026-12", HOJE)
    assert g.acumulado.atual[14].valor == Decimal("2.55")


@pytest.mark.parametrize("mes,ok", [("2026-12", True), ("2026-13", False), ("26-12", False), ("abc", False)])
def test_mes_valido(mes, ok):
    assert mes_valido(mes) is ok


def test_intervalo_historico_cobre_6_meses():
    ini, fim = intervalo_historico("2026-12")
    assert ini == datetime(2026, 7, 1, tzinfo=FUSO)
    assert fim == datetime(2027, 1, 1, tzinfo=FUSO)


def test_categorias_mais_fora_dos_itens_fecham_o_total():
    from datetime import datetime as _dt
    from decimal import Decimal as D

    from app.gastos import calcular_gastos
    from app.models import Item, Nota, NotaProcessada

    nota = Nota(origem="xml", total=D("110.00"), data_emissao=_dt.fromisoformat("2026-12-10T10:00:00-03:00"),
                itens=[Item(numero=1, descricao="FORNO", categoria="outros", valor_total=D("100.00"))])
    reg = NotaProcessada(id=1, status="processada", nota=nota, criado_em=_dt.fromisoformat("2026-12-10T10:00:00-03:00"))
    g = calcular_gastos([reg], "2026-12", _dt.fromisoformat("2026-12-20T10:00:00-03:00"))
    assert g.total == D("110.00") and g.fora_dos_itens == D("10.00")
    assert sum(c.total for c in g.categorias) + g.fora_dos_itens == g.total
