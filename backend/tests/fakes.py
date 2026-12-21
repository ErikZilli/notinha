"""Calculadoras falsas para testes (fronteira externa)."""
from decimal import Decimal

from app.calculadora.client import (
    CalculadoraIndisponivel,
    ErroItem,
    OperacaoCalculo,
    ResultadoCalculo,
    ResultadoItem,
)

CBS = Decimal("0.104")


class CalcFalsa:
    """Imita a calculadora: CBS 10,4% na base; cesta básica (200003) zerada; REG-013 sem IS em bebida."""

    def __init__(self) -> None:
        self.operacoes: list[OperacaoCalculo] = []

    async def calcular(self, op: OperacaoCalculo) -> ResultadoCalculo:
        self.operacoes.append(op)
        itens = []
        for i in op.itens:
            if (i.ncm or "").startswith(("2202", "2203")) and i.imposto_seletivo is None:
                itens.append(ResultadoItem(i.numero, "INCONSISTENCIA_ENTRADA",
                                           erros=[ErroItem("REG-013", "IS", "Dados do Imposto Seletivo")]))
                continue
            if i.ncm == "99999999":
                itens.append(ResultadoItem(i.numero, "INCONSISTENCIA_ENTRADA",
                                           erros=[ErroItem("REG-011", "NCM não vinculada", "NCM 99999999 não vinculada")]))
                continue
            if i.cst in ("400", "410"):  # isento/imune: a calculadora não devolve grupo de CBS
                itens.append(ResultadoItem(i.numero, "CALCULO_SIMULADO", p_cbs=Decimal("10.40")))
                continue
            zero = i.c_class_trib in ("200003", "200014")
            cbs = Decimal("0.00") if zero else (i.base_calculo * CBS).quantize(Decimal("0.01"))
            ibs = Decimal("0.00") if zero else (i.base_calculo * Decimal("0.001")).quantize(Decimal("0.01"))
            itens.append(ResultadoItem(i.numero, "CALCULO_SIMULADO", v_cbs=cbs, v_ibs=ibs,
                                       v_is=Decimal("0.00") if i.imposto_seletivo else None,
                                       p_cbs=Decimal("10.40")))
        return ResultadoCalculo(itens)


class CalcFora:
    async def calcular(self, op):
        raise CalculadoraIndisponivel("fora")
