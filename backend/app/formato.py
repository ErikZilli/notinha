"""Formatação em pt-BR."""
from decimal import Decimal


def brl(v: Decimal) -> str:
    """Decimal('7597.02') -> 'R$ 7.597,02'."""
    texto = f"{v:,.2f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"R$ {texto}"


def pct(v: Decimal) -> str:
    """Decimal('9.25') -> '9,25%'."""
    return f"{v.normalize():f}".replace(".", ",") + "%"
