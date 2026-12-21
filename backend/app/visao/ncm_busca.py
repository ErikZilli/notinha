"""Busca local por palavras na tabela oficial de NCM (índice gerado por scripts/indexar_ncm.py)."""
import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

PARADAS = {
    "COM", "SEM", "PARA", "DOS", "DAS", "NAO", "OUTROS", "OUTRAS", "MESMO", "EXCETO", "QUE", "UMA", "UNS",
    "TIPO", "PCT", "UND", "UNID", "CXA", "EMB", "KG", "ML", "LT", "UN", "CP", "GR", "DZ", "PCS",
}
ABREVIACOES = {"REFRIG": "REFRIGERANTE", "SAB": "SABONETE", "DET": "DETERGENTE", "BISC": "BISCOITO",
               "CR": "CREME", "DENT": "DENTAL", "ACUC": "ACUCAR", "MAC": "MACARRAO", "BEB": "BEBIDA"}


def normalizar(texto: str) -> str:
    sem_tags = re.sub(r"<[^>]+>", " ", texto or "")
    sem_acento = unicodedata.normalize("NFKD", sem_tags).encode("ascii", "ignore").decode()
    return sem_acento.upper()


def _raiz(p: str) -> str:
    for suf in ("OES", "AES", "ES", "S"):
        if len(p) > 4 and p.endswith(suf):
            return p[: -len(suf)]
    return p


def termos(texto: str) -> list[str]:
    palavras = re.findall(r"[A-Z]{3,}", normalizar(texto))
    return [_raiz(ABREVIACOES.get(p, p)) for p in palavras if p not in PARADAS]


@dataclass(frozen=True)
class CandidatoNcm:
    ncm: str
    texto: str
    pontos: float


class IndiceNcm:
    def __init__(self, entradas: list[dict]) -> None:
        self._entradas = []
        for e in entradas:
            folha = set(termos(e.get("folha", "")) + termos(e.get("subitem", "")))
            pos = set(termos(e.get("posicao", "")))
            cap = set(termos(e.get("capitulo", "")))
            texto = re.sub(r"<[^>]+>", "", f"{e.get('posicao', '')} > {e.get('folha', '')}").strip()
            self._entradas.append((e["ncm"], folha, pos, cap, texto[:220]))

    @classmethod
    def carregar(cls, caminho: Path) -> "IndiceNcm | None":
        if not caminho.exists():
            return None
        return cls(json.loads(caminho.read_text(encoding="utf-8")))

    def buscar(self, consulta: str, limite: int = 8) -> list[CandidatoNcm]:
        q = set(termos(consulta))
        if not q:
            return []

        def casa(t: str, conjunto: set[str]) -> bool:
            return t in conjunto or (len(t) >= 5 and any(c.startswith(t[:5]) for c in conjunto))

        achados = []
        for ncm, folha, pos, cap, texto in self._entradas:
            pontos = sum(3 * casa(t, folha) + 2 * casa(t, pos) + 0.5 * casa(t, cap) for t in q)
            if pontos > 0:
                achados.append(CandidatoNcm(ncm, texto, pontos))
        achados.sort(key=lambda c: (-c.pontos, c.ncm))
        return achados[:limite]
