"""Camada 2: busca semântica na tabela NCM oficial com embedding local (Ollama, bge-m3)."""
import json
import re
from dataclasses import dataclass
from pathlib import Path

import httpx
import numpy as np

MODELO_EMBEDDING = "bge-m3"


def texto_ncm(e: dict) -> str:
    limpo = lambda t: re.sub(r"<[^>]+>", "", t or "").strip(" -.")  # noqa: E731
    partes = [limpo(e.get("posicao")), limpo(e.get("subitem")), limpo(e.get("folha"))]
    vistos: list[str] = []
    for p in partes:
        if p and p not in vistos and p.lower() not in ("outros", "outras"):
            vistos.append(p)
    return " > ".join(vistos)[:400]


@dataclass(frozen=True)
class Candidato:
    ncm: str
    texto: str
    score: float


class Embedder:
    def __init__(self, http: httpx.AsyncClient, base_url: str = "http://localhost:11434", modelo: str = MODELO_EMBEDDING):
        self._http, self._base, self.modelo = http, base_url.rstrip("/"), modelo

    async def __call__(self, textos: list[str]) -> np.ndarray:
        r = await self._http.post(f"{self._base}/api/embed", json={"model": self.modelo, "input": textos}, timeout=600)
        r.raise_for_status()
        m = np.asarray(r.json()["embeddings"], dtype=np.float32)
        return m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)


class IndiceSemantico:
    def __init__(self, ncms: list[str], textos: list[str], vetores: np.ndarray, embedder: Embedder) -> None:
        self.ncms, self.textos, self._v, self._embedder = ncms, textos, vetores, embedder
        self._pos = {n: i for i, n in enumerate(ncms)}

    @classmethod
    def carregar(cls, pasta: Path, embedder: Embedder) -> "IndiceSemantico | None":
        meta, vet = pasta / "ncm_semantico.json", pasta / "ncm_semantico.npy"
        if not (meta.exists() and vet.exists()):
            return None
        d = json.loads(meta.read_text(encoding="utf-8"))
        return cls(d["ncms"], d["textos"], np.load(vet), embedder)

    @staticmethod
    async def construir(indice_json: Path, pasta: Path, embedder: Embedder, lote: int = 64) -> None:
        entradas = json.loads(indice_json.read_text(encoding="utf-8"))
        ncms, textos = [e["ncm"] for e in entradas], [texto_ncm(e) for e in entradas]
        blocos = [await embedder(textos[i:i + lote]) for i in range(0, len(textos), lote)]
        np.save(pasta / "ncm_semantico.npy", np.vstack(blocos).astype(np.float16))
        (pasta / "ncm_semantico.json").write_text(json.dumps({"modelo": embedder.modelo, "ncms": ncms, "textos": textos},
                                                             ensure_ascii=False), encoding="utf-8")

    def texto(self, ncm: str) -> str:
        i = self._pos.get(ncm)
        return self.textos[i] if i is not None else ""

    async def buscar(self, consultas: list[str], k: int = 10, filtro: tuple[str, ...] = ()) -> list[list[Candidato]]:
        q = await self._embedder(consultas)
        sims = q @ self._v.astype(np.float32).T
        saida = []
        for linha in sims:
            ordem = np.argsort(-linha)
            achados = []
            for i in ordem:
                if filtro and not self.ncms[i].startswith(filtro):
                    continue
                achados.append(Candidato(self.ncms[i], self.textos[i], float(linha[i])))
                if len(achados) == k:
                    break
            saida.append(achados)
        return saida


class VizinhosNcm:
    """Vizinhos entre descrições reais já classificadas (consenso de emitentes); o voto por NCM ordena os candidatos."""

    def __init__(self, ncms: list[str], textos: list[str], vetores: np.ndarray, embedder: Embedder) -> None:
        self.ncms, self.textos, self._v, self._embedder = ncms, textos, vetores.astype(np.float32), embedder

    @classmethod
    def carregar(cls, pasta: Path, embedder: Embedder) -> "VizinhosNcm | None":
        meta, vet = pasta / "exemplos_semanticos.json", pasta / "exemplos_semanticos.npy"
        if not (meta.exists() and vet.exists()):
            return None
        d = json.loads(meta.read_text(encoding="utf-8"))
        return cls(d["ncms"], d["textos"], np.load(vet), embedder)

    async def buscar(self, consultas: list[str], k: int = 10, vizinhos: int = 30) -> list[list[Candidato]]:
        q = await self._embedder(consultas)
        sims = q @ self._v.T
        saida = []
        for linha in sims:
            topo = np.argpartition(-linha, vizinhos)[:vizinhos]
            votos: dict[str, float] = {}
            exemplo: dict[str, str] = {}
            for i in sorted(topo, key=lambda j: -linha[j]):
                n = self.ncms[i]
                votos[n] = votos.get(n, 0.0) + float(linha[i]) ** 4  # vizinho muito parecido pesa bem mais
                exemplo.setdefault(n, self.textos[i])
            total = sum(votos.values()) or 1.0
            ordem = sorted(votos, key=lambda n: -votos[n])[:k]
            saida.append([Candidato(n, exemplo[n], votos[n] / total) for n in ordem])
        return saida
