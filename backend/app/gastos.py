"""Resumo de gastos do mês: total, mesmo período do mês anterior, categorias e variação de preço."""
import calendar
import re
import unicodedata
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal

from pydantic import BaseModel

from app.formato import brl
from app.models import Categoria, NotaProcessada

FUSO = timezone(timedelta(hours=-3))  # Brasília, sem horário de verão desde 2019
MESES_HISTORICO = 6
ZERO = Decimal("0")


class PontoDia(BaseModel):
    dia: int
    valor: Decimal


class Acumulado(BaseModel):
    atual: list[PontoDia]
    anterior: list[PontoDia]


class GastoCategoria(BaseModel):
    categoria: Categoria
    total: Decimal
    variacao_pct: Decimal


class PrecoMes(BaseModel):
    mes: str
    preco: Decimal


class HistoricoPreco(BaseModel):
    produto: str
    categoria: Categoria
    historico: list[PrecoMes]


class Dica(BaseModel):
    titulo: str
    texto: str


class ResumoNota(BaseModel):
    id: int
    loja: str
    data_emissao: datetime | None
    qtd_itens: int
    total: Decimal
    ficticia: bool
    origem: str = "usuario"


class Gastos(BaseModel):
    mes: str
    ate_dia: int
    total: Decimal
    total_anterior_mesmo_periodo: Decimal
    variacao_pct: Decimal
    notas_lidas: int
    imposto_federal_estimado: Decimal
    acumulado: Acumulado
    categorias: list[GastoCategoria]
    # Frete, IPI, ST e outras despesas menos desconto: está no total das notas, mas em nenhum item.
    # categorias + fora_dos_itens = total.
    fora_dos_itens: Decimal = ZERO
    precos: list[HistoricoPreco]
    ultimas_notas: list[ResumoNota]
    dica: Dica | None


def mes_valido(mes: str) -> bool:
    m = re.fullmatch(r"(\d{4})-(\d{2})", mes)
    return bool(m) and 1 <= int(m.group(2)) <= 12


def _somar_meses(ano: int, mes: int, n: int) -> tuple[int, int]:
    t = ano * 12 + mes - 1 + n
    return t // 12, t % 12 + 1


def intervalo_historico(mes: str) -> tuple[datetime, datetime]:
    """Do 1º dia de (mes - 5) até o 1º dia do mês seguinte, no fuso de Brasília."""
    ano, m = map(int, mes.split("-"))
    ai, mi = _somar_meses(ano, m, -(MESES_HISTORICO - 1))
    af, mf = _somar_meses(ano, m, 1)
    return datetime(ai, mi, 1, tzinfo=FUSO), datetime(af, mf, 1, tzinfo=FUSO)


def _pct(atual: Decimal, anterior: Decimal) -> Decimal:
    if anterior == 0:
        return ZERO
    return ((atual - anterior) / anterior * 100).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)


def _total(r: NotaProcessada) -> Decimal:
    return r.nota.total if r.nota.total is not None else sum((i.valor_total for i in r.nota.itens), ZERO)


MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def mes_curto(aaaa_mm: str) -> str:
    """'2026-10' -> 'out/2026'."""
    ano, mes = aaaa_mm.split("-")
    return f"{MESES[int(mes) - 1]}/{ano}"


def _chave_produto(nome: str) -> str:
    sem_acento = unicodedata.normalize("NFKD", nome).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", sem_acento).strip().upper()


def resumo_nota(r: NotaProcessada) -> ResumoNota:
    return ResumoNota(id=r.id or 0, loja=r.nota.emitente.nome or "Loja", data_emissao=r.nota.data_emissao,
                      qtd_itens=len(r.nota.itens), total=_total(r), ficticia=r.ficticia, origem=r.origem)


def calcular_gastos(notas: list[NotaProcessada], mes: str, hoje: datetime) -> Gastos:
    ano, m = map(int, mes.split("-"))
    hoje_local = hoje.astimezone(FUSO)
    dias_mes = calendar.monthrange(ano, m)[1]
    if (ano, m) == (hoje_local.year, hoje_local.month):
        ate_dia = hoje_local.day
    elif (ano, m) < (hoje_local.year, hoje_local.month):
        ate_dia = dias_mes
    else:
        ate_dia = 0
    ap, mp = _somar_meses(ano, m, -1)
    ate_dia_ant = min(ate_dia, calendar.monthrange(ap, mp)[1])

    def local(r: NotaProcessada) -> datetime | None:
        return r.nota.data_emissao.astimezone(FUSO) if r.nota.data_emissao else None

    atuais = [r for r in notas if (d := local(r)) and (d.year, d.month) == (ano, m) and d.day <= ate_dia]
    anteriores = [r for r in notas if (d := local(r)) and (d.year, d.month) == (ap, mp) and d.day <= ate_dia_ant]

    def acumular(rs: list[NotaProcessada], ate: int) -> list[PontoDia]:
        por_dia: dict[int, Decimal] = defaultdict(lambda: ZERO)
        for r in rs:
            por_dia[local(r).day] += _total(r)  # type: ignore[union-attr]
        pontos, soma = [], ZERO
        for dia in range(1, ate + 1):
            soma += por_dia[dia]
            pontos.append(PontoDia(dia=dia, valor=soma))
        return pontos

    def por_categoria(rs: list[NotaProcessada]) -> dict[str, Decimal]:
        tot: dict[str, Decimal] = defaultdict(lambda: ZERO)
        for r in rs:
            for i in r.nota.itens:
                tot[i.categoria or "outros"] += i.valor_total
        return tot

    cat_atual, cat_ant = por_categoria(atuais), por_categoria(anteriores)
    categorias = sorted(
        (GastoCategoria(categoria=c, total=t, variacao_pct=_pct(t, cat_ant.get(c, ZERO)))  # type: ignore[arg-type]
         for c, t in cat_atual.items()),
        key=lambda g: g.total, reverse=True,
    )

    # Preço médio por mês do mesmo produto (todos os dias do mês, até o mês pedido).
    precos_mes: dict[str, dict[str, list[Decimal]]] = defaultdict(lambda: defaultdict(list))
    nomes: dict[str, tuple[str, str]] = {}
    for r in notas:
        d = local(r)
        if d is None or (d.year, d.month) > (ano, m):
            continue
        for i in r.nota.itens:
            nome = i.nome or i.descricao
            unit = i.valor_unitario or (i.valor_total / i.quantidade if i.quantidade else None)
            if not nome or unit is None:
                continue
            chave = _chave_produto(nome)
            nomes.setdefault(chave, (nome, i.categoria or "outros"))
            precos_mes[chave][f"{d.year:04d}-{d.month:02d}"].append(unit)
    historicos: list[tuple[Decimal, HistoricoPreco]] = []
    for chave, meses in precos_mes.items():
        if len(meses) < 2:
            continue
        hist = [PrecoMes(mes=k, preco=(sum(v) / len(v)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
                for k, v in sorted(meses.items())]
        nome, cat = nomes[chave]
        historicos.append((_pct(hist[-1].preco, hist[-2].preco), HistoricoPreco(produto=nome, categoria=cat, historico=hist)))  # type: ignore[arg-type]
    historicos.sort(key=lambda t: abs(t[0]), reverse=True)

    dica = None
    if historicos and historicos[0][0] >= 3:
        var, h = historicos[0]
        a, b = h.historico[-2], h.historico[-1]
        dica = Dica(
            titulo=f"{h.produto} subiu {var.normalize():f}%".replace(".", ","),
            texto=f"Passou de {brl(a.preco)} ({mes_curto(a.mes)}) para {brl(b.preco)} ({mes_curto(b.mes)}). Vale comparar em outra loja.",
        )
    elif categorias:
        dica = Dica(titulo=f"Maior gasto: {categorias[0].categoria}",
                    texto=f"{categorias[0].categoria.capitalize()} somou {brl(categorias[0].total)} neste mês.")

    total, total_ant = sum((_total(r) for r in atuais), ZERO), sum((_total(r) for r in anteriores), ZERO)
    ordenadas = sorted((r for r in notas if r.nota.data_emissao), key=lambda r: r.nota.data_emissao, reverse=True)  # type: ignore[arg-type,return-value]
    return Gastos(
        mes=mes,
        ate_dia=ate_dia,
        total=total,
        total_anterior_mesmo_periodo=total_ant,
        variacao_pct=_pct(total, total_ant),
        notas_lidas=len(atuais),
        imposto_federal_estimado=sum((r.impostos.total_hoje for r in atuais if r.impostos), ZERO),
        acumulado=Acumulado(atual=acumular(atuais, ate_dia), anterior=acumular(anteriores, ate_dia_ant)),
        categorias=categorias,
        fora_dos_itens=total - sum(cat_atual.values(), ZERO),
        precos=[h for _, h in historicos[:10]],
        ultimas_notas=[resumo_nota(r) for r in ordenadas[:5]],
        dica=dica,
    )
