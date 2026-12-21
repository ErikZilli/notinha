"""Consulta à tabela NCM oficial (índice gerado por scripts/indexar_ncm.py a partir da calculadora)."""
import json
import re
from pathlib import Path

from pydantic import BaseModel

from app.classificacao.texto import sem_acento


class LinhaNcm(BaseModel):
    ncm: str
    descricao: str
    caminho: str


def _limpo(t: str | None) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", t or "")).strip(" -.")


class TabelaNcm:
    def __init__(self, caminho: Path) -> None:
        self._caminho = caminho
        self._mtime = -1.0
        self._linhas: list[tuple[LinhaNcm, str, str]] = []  # (linha, folha normalizada, tudo normalizado)

    def disponivel(self) -> bool:
        return self._caminho.exists()

    def _carregar(self) -> None:
        mtime = self._caminho.stat().st_mtime
        if mtime == self._mtime:
            return
        linhas = []
        for e in json.loads(self._caminho.read_text(encoding="utf-8")):
            folha = _limpo(e.get("folha"))
            partes = []
            for p in (_limpo(e.get("capitulo")), _limpo(e.get("posicao")), _limpo(e.get("subitem"))):
                if p and p not in partes and p != folha:
                    partes.append(p[:120])
            linha = LinhaNcm(ncm=e["ncm"], descricao=folha, caminho=" › ".join(partes))
            linhas.append((linha, sem_acento(folha), sem_acento(f"{folha} {linha.caminho}")))
        self._linhas, self._mtime = linhas, mtime

    def buscar(self, busca: str, limite: int = 20) -> list[LinhaNcm]:
        self._carregar()
        codigo = re.sub(r"[.\s-]", "", busca)
        if codigo.isdigit():
            achados = [(0, ln) for ln, _, _ in self._linhas if ln.ncm.startswith(codigo)]
        else:
            termos = [t for t in re.findall(r"[A-Z0-9]+", sem_acento(busca)) if len(t) >= 2]
            achados = []
            for ln, folha, tudo in self._linhas:
                if termos and all(t in tudo for t in termos):
                    achados.append((-sum(t in folha for t in termos), ln))
        achados.sort(key=lambda x: (x[0], x[1].ncm))
        return [ln for _, ln in achados[:limite]]
