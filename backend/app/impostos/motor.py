"""Motor 'parte federal hoje x 2027'.

Hoje: PIS/Cofins (valor da própria NF-e quando houver; senão premissa de regime do lojista).
2027: CBS + IBS de teste (+ IS) calculados pela calculadora oficial da Receita.
Totais comparam só itens calculados nos dois lados. Tudo é estimativa.
"""
import uuid
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Protocol

from app.calculadora.client import (
    AliquotasNominais,
    CalculadoraIndisponivel,
    ImpostoSeletivoItem,
    ItemCalculo,
    OperacaoCalculo,
    ResultadoCalculo,
    ResultadoItem,
)
from app.config import Settings
from app.formato import pct
from app.impostos.motivos import hoje_sem_debito, motivo_2027
from app.models import ComparacaoImpostos, ImpostoItem, Item, Nota, Premissas

REGIMES: dict[str, Decimal] = {
    "lucro_real": Decimal("9.25"),  # 1,65% + 7,6% não cumulativo
    "lucro_presumido": Decimal("3.65"),  # 0,65% + 3% cumulativo
}
# cClassTrib cujos produtos já têm PIS/Cofins zero hoje (cesta básica, hortifrúti e ovos).
CLASSES_PIS_COFINS_ZERO_HOJE = frozenset({"200003", "200014"})
# Venda no varejo de bem tributado pelo IS na operação anterior (indústria).
IS_VAREJO = ImpostoSeletivoItem(cst="200", c_class_trib="200007")
ERRO_FALTA_IS = "REG-013"

CAPITAIS_IBGE = {
    "AC": "1200401", "AL": "2704302", "AM": "1302603", "AP": "1600303", "BA": "2927408",
    "CE": "2304400", "DF": "5300108", "ES": "3205309", "GO": "5208707", "MA": "2111300",
    "MG": "3106200", "MS": "5002704", "MT": "5103403", "PA": "1501402", "PB": "2507507",
    "PE": "2611606", "PI": "2211001", "PR": "4106902", "RJ": "3304557", "RN": "2408102",
    "RO": "1100205", "RR": "1400100", "RS": "4314902", "SC": "4205407", "SE": "2800308",
    "SP": "3550308", "TO": "1721000",
}
CENTAVO = Decimal("0.01")
ZERO = Decimal("0.00")


class Calculadora(Protocol):
    async def calcular(self, operacao: OperacaoCalculo) -> ResultadoCalculo: ...


@dataclass(frozen=True)
class _Classif:
    ncm: str | None
    cst: str
    c_class_trib: str
    fonte: str
    nbs: str | None = None


def premissas_padrao(settings: Settings, regime: str | None = None) -> Premissas:
    regime = regime or settings.regime_padrao
    if regime not in REGIMES:
        raise ValueError(f"regime desconhecido: {regime}; use um de {sorted(REGIMES)}")
    return Premissas(
        regime=regime,
        aliquota_pis_cofins=REGIMES[regime],
        cbs_2027=settings.cbs_2027,
        ibs_uf_2027=settings.ibs_uf_2027,
        ibs_mun_2027=settings.ibs_mun_2027,
        dh_fato_gerador_2027=datetime.fromisoformat(settings.dh_fato_gerador_2027),
        notas=_notas_base(regime),
    )


def _notas_base(regime: str) -> list[str]:
    return [
        "Compara só a parte federal: sai PIS/Cofins, entra CBS (e IBS de teste).",
        "ICMS não muda em 2027 (cai a partir de 2029 e acaba em 2033), por isso fica fora da conta.",
        f"PIS/Cofins de hoje: premissa de lojista no {regime.replace('_', ' ')} "
        f"({pct(REGIMES[regime])}), salvo quando a nota traz o valor.",
        "CBS é cobrada por fora e PIS/Cofins por dentro; aqui as duas incidem sobre o valor pago.",
    ]


def _notas_da_nota(premissas: Premissas, linhas: list[ImpostoItem]) -> list[str]:
    """Só as notas que valem para os itens desta nota."""
    codigos = {lin.motivo_2027.codigo for lin in linhas if lin.motivo_2027}
    fontes = {lin.fonte_classificacao for lin in linhas}
    notas = list(premissas.notas)
    if all(lin.fonte_hoje == "nota" for lin in linhas if lin.hoje is not None) and any(lin.hoje is not None for lin in linhas):
        notas = [n for n in notas if not n.startswith("PIS/Cofins de hoje: premissa")]
        notas.append("PIS/Cofins de hoje: valores da própria nota.")
    if codigos & {"cesta_basica", "hortifruti"}:
        notas.append("Cesta básica e hortifrúti: PIS/Cofins já é zero hoje.")
    if "exportacao_imune" in codigos:
        notas.append("Exportação: imune a PIS/Cofins hoje e a CBS/IBS em 2027.")
    if "seletivo" in codigos:
        notas.append("Imposto Seletivo: na venda do varejo ele já veio embutido da indústria (alíquota ainda sem lei).")
    if "ia" in fontes:
        notas.append("Classificação de cupom feita por IA: estimativa, não cálculo oficial.")
    if "tabela" in fontes:
        notas.append("Tratamento de 2027 pelo NCM da nota na tabela oficial da calculadora: estimativa.")
    return notas


def _q(v: Decimal) -> Decimal:
    return v.quantize(CENTAVO, rounding=ROUND_HALF_UP)


def _classificacao(item: Item) -> _Classif | None:
    g = item.ibscbs
    c = item.classificacao
    if c is not None and c.fonte == "usuario":  # correção manual vence até a nota
        return _Classif(c.ncm, c.cst_ibscbs, c.c_class_trib, "usuario")
    if item.nbs:
        if g is not None and g.cst and g.c_class_trib:
            return _Classif(None, g.cst, g.c_class_trib, "nota", nbs=item.nbs)
        return _Classif(None, "000", "000001", "padrao", nbs=item.nbs)
    if g is not None and g.cst and g.c_class_trib and item.ncm:
        return _Classif(item.ncm, g.cst, g.c_class_trib, "nota")
    c = item.classificacao
    if c is not None:
        return _Classif(c.ncm, c.cst_ibscbs, c.c_class_trib, c.fonte)
    return None


def _hoje(item: Item, classif: _Classif, premissas: Premissas) -> tuple[Decimal, str]:
    if (item.cfop or "").startswith("7"):
        return ZERO, "nota"  # exportação: imune a PIS/Cofins (CF art. 149, § 2º, I)
    if item.v_pis is not None or item.v_cofins is not None:
        return _q((item.v_pis or ZERO) + (item.v_cofins or ZERO)), "nota"
    if hoje_sem_debito(item.cfop, item.cst_pis):
        return ZERO, "nota"
    if classif.c_class_trib in CLASSES_PIS_COFINS_ZERO_HOJE:
        return ZERO, "premissa"
    return _q(item.valor_total * premissas.aliquota_pis_cofins / 100), "premissa"


def _tratamento(r: ResultadoItem) -> str:
    if r.v_is is not None:
        return "seletivo"
    red = r.p_red_cbs
    if red is None:
        return "zero" if (r.v_cbs or ZERO) == ZERO else "padrao"  # imune/isento vem sem grupo de CBS
    if red >= 100:
        return "zero"
    return "reduzida" if red > 0 else "padrao"


async def _calcular(
    calc: Calculadora, base: OperacaoCalculo, itens: list[ItemCalculo]
) -> dict[int, ResultadoItem]:
    res = await calc.calcular(replace(base, itens=itens))
    return {r.numero: r for r in res.itens}


async def comparar(nota: Nota, calc: Calculadora | None, premissas: Premissas) -> ComparacaoImpostos:
    avisos: list[str] = []
    linhas: list[ImpostoItem] = []
    para_calcular: list[ItemCalculo] = []
    classifs: dict[int, _Classif] = {}

    for item in nota.itens:
        linha = ImpostoItem(numero=item.numero, descricao=item.descricao, valor=item.valor_total)
        classif = _classificacao(item)
        if classif is None:
            linha.avisos.append("Item sem classificação fiscal (NCM/cClassTrib): fora da comparação.")
        else:
            classifs[item.numero] = classif
            linha.fonte_classificacao = classif.fonte  # type: ignore[assignment]
            linha.ncm, linha.nbs, linha.c_class_trib = classif.ncm, classif.nbs, classif.c_class_trib
            if classif.fonte == "padrao":
                linha.avisos.append("Serviço sem grupo IBS/CBS na nota: tratado como tributação integral (000001).")
            para_calcular.append(
                ItemCalculo(
                    numero=item.numero, ncm=classif.ncm, cst=classif.cst, c_class_trib=classif.c_class_trib,
                    base_calculo=item.valor_total, quantidade=item.quantidade, unidade=item.unidade or "UN",
                    nbs=classif.nbs,
                )
            )
        linhas.append(linha)

    resultados: dict[int, ResultadoItem] = {}
    if para_calcular:
        if calc is None:
            avisos.append("Calculadora oficial indisponível: valores de 2027 não calculados.")
        else:
            uf = nota.emitente.uf or nota.uf or "DF"
            base = OperacaoCalculo(
                id=uuid.uuid4().hex,
                dh_fato_gerador=premissas.dh_fato_gerador_2027,
                municipio=nota.emitente.municipio_ibge or CAPITAIS_IBGE.get(uf, "5300108"),
                uf=uf if uf in CAPITAIS_IBGE else "DF",
                itens=para_calcular,
                aliquotas=AliquotasNominais(
                    cbs=premissas.cbs_2027, ibs_uf=premissas.ibs_uf_2027, ibs_mun=premissas.ibs_mun_2027
                ),
            )
            try:
                resultados = await _calcular(calc, base, para_calcular)
                faltou_is = [
                    replace(i, imposto_seletivo=IS_VAREJO)
                    for i in para_calcular
                    if i.ncm and any(e.codigo == ERRO_FALTA_IS for e in resultados.get(i.numero, ResultadoItem(0, "")).erros)
                ]
                if faltou_is:
                    resultados.update(await _calcular(calc, base, faltou_is))
                    linha_por_numero = {lin.numero: lin for lin in linhas}
                    for i in faltou_is:
                        linha_por_numero[i.numero].avisos.append(
                            "Imposto Seletivo: tratado como venda no varejo (IS cobrado na indústria)."
                        )
            except CalculadoraIndisponivel as exc:
                resultados = {}
                avisos.append(f"Calculadora oficial indisponível: valores de 2027 não calculados ({exc}).")

    total_hoje = total_2027 = ZERO
    calculados = 0
    por_numero = {i.numero: i for i in nota.itens}
    for linha in linhas:
        r = resultados.get(linha.numero)
        if r is None:
            continue
        linha.estado_calculadora = r.estado
        if not r.calculado:
            for e in r.erros:
                linha.avisos.append(f"Calculadora recusou o item ({e.codigo}): {e.detalhe}")
            continue
        linha.cbs, linha.ibs, linha.imposto_seletivo = r.v_cbs, r.v_ibs, r.v_is
        linha.ano_2027 = _q((r.v_cbs or ZERO) + (r.v_ibs or ZERO) + (r.v_is or ZERO))
        linha.tratamento_2027 = _tratamento(r)
        item, cl = por_numero[linha.numero], classifs[linha.numero]
        linha.motivo_2027 = motivo_2027(cl.cst, cl.c_class_trib, item.cfop, linha.tratamento_2027, r.p_red_cbs)
        linha.hoje, linha.fonte_hoje = _hoje(item, cl, premissas)  # type: ignore[assignment]
        motivo_hoje = hoje_sem_debito(item.cfop, item.cst_pis) if linha.hoje == ZERO else None
        if motivo_hoje:
            linha.avisos.append(motivo_hoje)
        if linha.hoje > por_numero[linha.numero].valor_total:
            linha.avisos.append("PIS/Cofins informado na nota é maior que o valor do item: confira o XML (comum em nota de teste).")
        total_hoje += linha.hoje
        total_2027 += linha.ano_2027
        calculados += 1

    motivo_sem_imposto = None
    if calculados and total_hoje == ZERO and total_2027 == ZERO:
        calc_linhas = [lin for lin in linhas if lin.ano_2027 is not None]
        if all(lin.motivo_2027 and lin.motivo_2027.codigo == "exportacao_imune" for lin in calc_linhas):
            motivo_sem_imposto = "Exportação: imune a PIS/Cofins hoje e a CBS/IBS em 2027."
        else:
            motivo_sem_imposto = ("Sem imposto federal sobre consumo hoje e em 2027: itens com alíquota zero, "
                                  "isenção ou imunidade.")
    return ComparacaoImpostos(
        motivo_sem_imposto=motivo_sem_imposto,
        premissas=premissas.model_copy(update={"notas": _notas_da_nota(premissas, linhas)}),
        itens=linhas,
        total_hoje=_q(total_hoje),
        total_2027=_q(total_2027),
        diferenca=_q(total_2027 - total_hoje),
        itens_calculados=calculados,
        itens_sem_calculo=len(linhas) - calculados,
        avisos=avisos,
    )
