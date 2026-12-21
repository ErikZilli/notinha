"""Contrato dos provedores de visão (ollama, anthropic, demo)."""
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from app.models import Classificacao, Item, Nota


class ProvedorIndisponivel(Exception):
    """Provedor não configurado ou ainda não implementado."""


@dataclass(frozen=True)
class OpcaoClassificacao:
    """Item da LISTA FECHADA vinda das tabelas da calculadora oficial."""

    c_class_trib: str
    cst: str
    descricao: str


@runtime_checkable
class ProvedorVisao(Protocol):
    nome: str

    async def ler_cupom(self, imagem: bytes, tipo_mime: str) -> Nota:
        """Lê loja, CNPJ, data, itens (descrição, qtde, unidade, valor) e total da foto."""
        ...

    async def classificar_itens(
        self, itens: Sequence[Item], opcoes: Sequence[OpcaoClassificacao] = ()
    ) -> list[Classificacao | None]:
        """Escolhe NCM e cClassTrib de cada item dentro de `opcoes`; None quando não souber."""
        ...
