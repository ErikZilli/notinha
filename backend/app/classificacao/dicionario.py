"""Camada 1: dicionário de frases comuns de descrição -> NCM, aprendido de dados abertos de NF-e."""
import json
from dataclasses import dataclass
from pathlib import Path

from app.classificacao.texto import chaves

ARQUIVO = Path(__file__).resolve().parent / "dicionario_ncm.json"


@dataclass(frozen=True)
class Sugestao:
    chave: str
    ncm: str
    parte_ncm: float
    posicao: str
    parte_posicao: float
    emitentes: int

    @property
    def firme(self) -> bool:
        """NCM de 8 dígitos com consenso forte: dá para usar sem perguntar ao modelo."""
        return self.parte_ncm >= 0.8 and self.emitentes >= 5


class Dicionario:
    def __init__(self, dados: dict[str, list]) -> None:
        self._d = dados

    @classmethod
    def carregar(cls, caminho: Path = ARQUIVO) -> "Dicionario":
        return cls(json.loads(caminho.read_text(encoding="utf-8")) if caminho.exists() else {})

    def buscar(self, descricao: str) -> Sugestao | None:
        for chave in chaves(descricao):
            v = self._d.get(chave)
            if v:
                return Sugestao(chave, v[0], v[1], v[2], v[3], v[4])
        return None
