"""Mede a precisão do provedor ollama nos cupons fictícios de tests/fixtures/cupons (gabarito.json).

Precisa do Ollama (qwen2.5vl:7b) e da calculadora em :8080.
Uso: .venv\\Scripts\\python scripts\\avaliar_ollama.py
"""
import asyncio
import difflib
import json
import sys
import time
from decimal import Decimal
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.calculadora.client import CalculadoraClient  # noqa: E402
from app.models import Item  # noqa: E402
from app.visao.ncm_busca import IndiceNcm  # noqa: E402
from app.visao.ollama import ProvedorOllama  # noqa: E402

PASTA = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "cupons"


def _parecido(a: str, b: str) -> bool:
    return difflib.SequenceMatcher(None, a.upper(), b.upper()).ratio() >= 0.9


async def main() -> None:
    gabarito = json.loads((PASTA / "gabarito.json").read_text(encoding="utf-8"))
    c = {k: 0 for k in ["cupons", "loja", "cnpj", "total", "itens_esperados", "itens_lidos", "item_desc",
                        "item_qtd", "item_valor", "cls_total", "cls_sem", "ncm_exato", "ncm_posicao", "cct", "cat"]}
    tempos_leitura, tempos_cls, linhas = [], [], []
    async with httpx.AsyncClient() as http:
        indice = IndiceNcm.carregar(Path(__file__).resolve().parent.parent / "data" / "ncm_indice.json")
        if indice is None:
            sys.exit("Rode antes: scripts/indexar_ncm.py")
        prov = ProvedorOllama(http, CalculadoraClient("http://localhost:8080", http), indice=indice)
        for g in gabarito:
            c["cupons"] += 1
            t = time.perf_counter()
            nota = await prov.ler_cupom((PASTA / g["arquivo"]).read_bytes(), "image/png")
            tempos_leitura.append(time.perf_counter() - t)
            c["loja"] += nota.emitente.nome == g["loja"]
            c["cnpj"] += nota.emitente.cnpj == g["cnpj"]
            c["total"] += nota.total == Decimal(g["total"])
            c["itens_esperados"] += len(g["itens"])
            c["itens_lidos"] += len(nota.itens)
            for esp, lido in zip(g["itens"], nota.itens):
                c["item_desc"] += _parecido(lido.descricao, esp["descricao"])
                c["item_qtd"] += lido.quantidade == Decimal(esp["quantidade"])
                c["item_valor"] += lido.valor_total == Decimal(esp["valor_total"])
            # Classificação medida sobre as descrições do gabarito, para não misturar com erro de leitura.
            itens = [Item(numero=n, descricao=e["descricao"], valor_total=Decimal(e["valor_total"]))
                     for n, e in enumerate(g["itens"], start=1)]
            t = time.perf_counter()
            classes = await prov.classificar_itens(itens)
            tempos_cls.append(time.perf_counter() - t)
            for esp, cls in zip(g["itens"], classes):
                c["cls_total"] += 1
                if cls is None:
                    c["cls_sem"] += 1
                    linhas.append(f"| {esp['descricao']} | (sem classificação) | {esp['ncm_aceitos'][0]} / {esp['cclasstrib_aceitos'][0]} |")
                    continue
                c["ncm_exato"] += cls.ncm in esp["ncm_aceitos"]
                c["ncm_posicao"] += cls.ncm[:4] in {n[:4] for n in esp["ncm_aceitos"]}
                c["cct"] += cls.c_class_trib in esp["cclasstrib_aceitos"]
                c["cat"] += cls.categoria == esp["categoria"]
                ok = "ok" if cls.c_class_trib in esp["cclasstrib_aceitos"] else "ERRO"
                linhas.append(f"| {esp['descricao']} | {cls.ncm} / {cls.c_class_trib} ({cls.confianca}) {ok} | "
                              f"{'/'.join(esp['ncm_aceitos'])} / {'/'.join(esp['cclasstrib_aceitos'])} |")

    def pct(a: int, b: int) -> str:
        return f"{a}/{b} ({100 * a / b:.0f}%)" if b else "-"

    n, ie, ct = c["cupons"], c["itens_esperados"], c["cls_total"]
    print("## Resultado\n")
    print("| Métrica | Acerto |\n|---|---|")
    print(f"| Loja | {pct(c['loja'], n)} |\n| CNPJ | {pct(c['cnpj'], n)} |\n| Total da nota | {pct(c['total'], n)} |")
    print(f"| Itens encontrados | {c['itens_lidos']}/{ie} |")
    print(f"| Descrição do item (>= 90% igual) | {pct(c['item_desc'], ie)} |")
    print(f"| Quantidade | {pct(c['item_qtd'], ie)} |\n| Valor do item | {pct(c['item_valor'], ie)} |")
    print(f"| NCM exato | {pct(c['ncm_exato'], ct)} |\n| NCM na posição certa (4 dígitos) | {pct(c['ncm_posicao'], ct)} |")
    print(f"| cClassTrib (tratamento na reforma) | {pct(c['cct'], ct)} |\n| Categoria | {pct(c['cat'], ct)} |")
    print(f"| Item sem classificação | {pct(c['cls_sem'], ct)} |")
    print(f"\nTempo médio: leitura {sum(tempos_leitura) / n:.0f} s por cupom; classificação {sum(tempos_cls) / n:.0f} s por cupom.\n")
    print("| Item | IA (NCM / cClassTrib, confiança) | Gabarito |\n|---|---|---|")
    print("\n".join(linhas))


if __name__ == "__main__":
    asyncio.run(main())
