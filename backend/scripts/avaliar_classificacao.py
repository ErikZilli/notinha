"""Mede a classificação (NCM e cClassTrib) na base de consenso, por camada.

Uso: .venv\\Scripts\\python scripts\\avaliar_classificacao.py --modo completo [--parte teste] [--erros arquivo.md]
Modos: antes (provedor ollama antigo), dic, sem, dic+sem, completo (dic + sem + modelo de texto), modelo (sem + modelo).
Precisa da calculadora em :8080 e, fora do modo dic, do Ollama.
"""
import argparse
import asyncio
import json
import sys
import time
from decimal import Decimal
from pathlib import Path

import httpx

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from app.calculadora.client import CalculadoraClient  # noqa: E402
from app.classificacao.dicionario import Dicionario  # noqa: E402
from app.classificacao.escolha import EscolhaTexto  # noqa: E402
from app.classificacao.pipeline import ClassificadorNcm, Configuracao  # noqa: E402
from app.classificacao.semantica import Embedder, IndiceSemantico, VizinhosNcm  # noqa: E402
from app.impostos.por_ncm import ClassificadorPorNcm  # noqa: E402
from app.models import Item  # noqa: E402
from app.visao.ncm_busca import IndiceNcm  # noqa: E402
from app.visao.ollama import ProvedorOllama  # noqa: E402


def pct(a: int, b: int) -> str:
    return f"{a}/{b} ({round(100 * a / b) if b else 0}%)"


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--modo", default="completo")
    ap.add_argument("--parte", default="teste")
    ap.add_argument("--limite", type=int, default=0)
    ap.add_argument("--erros", default="")
    a = ap.parse_args()
    base = [json.loads(x) for x in (RAIZ / "tests/fixtures/classificacao/base.jsonl").open(encoding="utf-8")]
    base = [r for r in base if r["parte"] == a.parte][: a.limite or None]
    async with httpx.AsyncClient() as http:
        calc = CalculadoraClient("http://localhost:8080", http)
        tabela = ClassificadorPorNcm(calc)
        t0 = time.perf_counter()
        descricoes = [r["descricao"] for r in base]
        candidatos: list[list[str]] = [[] for _ in base]
        camadas: list[str] = ["" for _ in base]
        if a.modo == "antes":
            prov = ProvedorOllama(http, calc, indice=IndiceNcm.carregar(RAIZ / "data/ncm_indice.json"))
            itens = [Item(numero=i + 1, descricao=d, valor_total=Decimal(1)) for i, d in enumerate(descricoes)]
            pred = []
            for ini in range(0, len(itens), 4):  # lote com resposta quebrada conta como sem classificação
                try:
                    pred += [c.ncm if c else None for c in await prov.classificar_itens(itens[ini:ini + 4])]
                except ValueError:
                    pred += [None] * len(itens[ini:ini + 4])
        else:
            usar_sem = "sem" in a.modo or a.modo in ("completo", "modelo")
            sem = IndiceSemantico.carregar(RAIZ / "data", Embedder(http)) if usar_sem else None
            cfg = Configuracao(usar_dicionario=a.modo != "modelo" and ("dic" in a.modo or a.modo == "completo"),
                               usar_semantica=usar_sem, usar_modelo=a.modo in ("completo", "modelo"))
            viz = VizinhosNcm.carregar(RAIZ / "data", Embedder(http)) if (usar_sem and "tabela" not in a.modo) else None
            clf = ClassificadorNcm(Dicionario.carregar(), sem, EscolhaTexto(http), cfg, vizinhos=viz)
            res = await clf.classificar(descricoes)
            pred, candidatos, camadas = [r.ncm for r in res], [r.candidatos for r in res], [r.camada or "" for r in res]
        tempo = time.perf_counter() - t0
        ok8 = ok4 = okc = cob = rec = 0
        erros = []
        for r, p, cands, cam in zip(base, pred, candidatos, camadas):
            g = r["ncm"]
            gc = (await tabela.classificar(g, r.get("cfop"))).c_class_trib
            pc = (await tabela.classificar(p, r.get("cfop"))).c_class_trib if p else None
            cob += p is not None
            ok8 += p == g
            ok4 += bool(p) and p[:4] == g[:4]
            okc += pc == gc
            rec += any(c[:4] == g[:4] for c in cands)
            if not (p and p[:4] == g[:4]) or pc != gc:
                erros.append(f"| {r['descricao']} | {p} / {pc} ({cam}) | {g} / {gc} |")
    n = len(base)
    print(f"| {a.modo} | {pct(ok8, n)} | {pct(ok4, n)} | {pct(okc, n)} | {pct(cob, n)} | "
          f"{pct(rec, n) if a.modo not in ('antes', 'dic') else '-'} | {tempo / n:.1f} s |")
    if a.erros:
        Path(a.erros).write_text("| Descrição | Previsto (camada) | Gabarito |\n|---|---|---|\n" + "\n".join(erros),
                                 encoding="utf-8")


if __name__ == "__main__":
    asyncio.run(main())
