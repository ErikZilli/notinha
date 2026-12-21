"""Encadeia as camadas: regra do usuário -> dicionário firme -> busca semântica + modelo de texto -> tabela oficial."""
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal

from app.classificacao.dicionario import Dicionario, Sugestao
from app.classificacao.escolha import EscolhaTexto, Pedido
from app.classificacao.semantica import Candidato, IndiceSemantico, VizinhosNcm
from app.classificacao.texto import normalizar

Camada = Literal["usuario", "dicionario", "semantica", "modelo"]
LOTE = 5


@dataclass
class Resultado:
    ncm: str | None
    confianca: float
    motivo: str
    camada: Camada | None
    candidatos: list[str] = field(default_factory=list)


@dataclass
class Configuracao:
    usar_dicionario: bool = True
    usar_semantica: bool = True
    usar_modelo: bool = True
    k: int = 10


class ClassificadorNcm:
    def __init__(self, dicionario: Dicionario | None, semantica: IndiceSemantico | None, escolha: EscolhaTexto | None,
                 config: Configuracao | None = None, vizinhos: VizinhosNcm | None = None) -> None:
        self.dic, self.sem, self.esc, self.viz = dicionario, semantica, escolha, vizinhos
        self.cfg = config or Configuracao()

    def _consulta(self, descricao: str, sug: Sugestao | None) -> str:
        texto = normalizar(descricao) or descricao
        return f"{texto} ({self.sem.texto(sug.ncm)})" if sug and self.sem else texto

    async def classificar(self, descricoes: Sequence[str]) -> list[Resultado]:
        res: list[Resultado | None] = [None] * len(descricoes)
        sugs = [self.dic.buscar(d) if (self.dic and self.cfg.usar_dicionario) else None for d in descricoes]
        pendentes = []
        for i, s in enumerate(sugs):
            if s and s.firme:
                res[i] = Resultado(s.ncm, min(0.95, s.parte_ncm), f"Dicionário: '{s.chave}' é {s.ncm} em "
                                   f"{round(s.parte_ncm * 100)}% de {s.emitentes} emitentes.", "dicionario", [s.ncm])
            else:
                pendentes.append(i)
        if not (self.sem and self.cfg.usar_semantica):
            for i in pendentes:
                s = sugs[i]
                res[i] = (Resultado(s.ncm, round(s.parte_ncm * 0.8, 2), f"Dicionário (consenso fraco): '{s.chave}'.",
                                    "dicionario", [s.ncm]) if s else Resultado(None, 0, "Sem sugestão.", None))
            return [r for r in res if r is not None]
        # Fase 1: todas as buscas por vetor (um modelo na GPU por vez).
        listas: dict[int, list[Candidato]] = {}
        originais: dict[int, list[Candidato]] = {}
        for ini in range(0, len(pendentes), 64):
            idx = pendentes[ini:ini + 64]
            if self.viz is not None:  # vizinhos entre descrições reais; texto oficial + exemplo para o modelo
                brutas = await self.viz.buscar([normalizar(descricoes[i]) or descricoes[i] for i in idx], self.cfg.k)
                achadas = [[Candidato(c.ncm, f"{self.sem.texto(c.ncm)} (ex.: {c.texto.lower()})", c.score) for c in lst]
                           for lst in brutas]
            else:
                achadas = await self.sem.buscar([self._consulta(descricoes[i], sugs[i]) for i in idx], self.cfg.k)
            for i, lst in zip(idx, achadas):
                originais[i] = list(lst)
                s = sugs[i]
                if s and s.ncm not in {c.ncm for c in lst}:  # o NCM do dicionário entra como opção
                    lst = [Candidato(s.ncm, self.sem.texto(s.ncm), 1.0), *lst]
                listas[i] = lst
        # Fase 2: o modelo de texto escolhe, em lotes pequenos.
        escolhas = {}
        if self.esc and self.cfg.usar_modelo:
            for ini in range(0, len(pendentes), LOTE):
                pedidos = [Pedido(i, descricoes[i], [(c.ncm, c.texto) for c in listas[i]],
                                  f"em notas parecidas a posição {sugs[i].posicao} aparece em "
                                  f"{round(sugs[i].parte_posicao * 100)}%" if sugs[i] else "")
                           for i in pendentes[ini:ini + LOTE]]
                try:
                    escolhas.update(await self.esc.escolher(pedidos))
                except ValueError:
                    pass
        for i in pendentes:
            cands = [c.ncm for c in listas[i]]
            e = escolhas.get(i)
            if e:
                res[i] = Resultado(e.ncm, round(e.confianca, 2), e.motivo, "modelo", cands)
            elif listas[i]:
                s = sugs[i]
                na_posicao = [c for c in originais[i] if s and c.ncm.startswith(s.posicao)]
                topo = na_posicao[0] if na_posicao else (originais[i] or listas[i])[0]
                res[i] = Resultado(topo.ncm, round(min(0.5, topo.score), 2),
                                   f"Mais parecido em notas reais: {topo.texto[:80]}", "semantica", cands)
            else:
                res[i] = Resultado(None, 0, "Sem candidato.", None)
        return [r for r in res if r is not None]
