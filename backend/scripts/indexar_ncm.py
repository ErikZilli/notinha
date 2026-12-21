"""Gera data/ncm_indice.json (NCM -> textos de capítulo, posição e subitem) a partir da calculadora local.

O índice alimenta a LISTA FECHADA de NCM do provedor ollama (busca por palavras).
Uso: .venv\\Scripts\\python scripts\\indexar_ncm.py   (calculadora em :8080; leva ~1 a 2 min)
"""
import asyncio
import json
import sys
from pathlib import Path

import httpx

BASE = "http://localhost:8080/api/calculadora/dados-abertos"
DATA = "2027-03-10"
DESTINO = Path(__file__).resolve().parent.parent / "data" / "ncm_indice.json"


async def main() -> None:
    async with httpx.AsyncClient(timeout=30) as http:
        vigentes = (await http.get(f"{BASE}/ncm/vigentes", params={"data": DATA})).json()
        sem = asyncio.Semaphore(16)

        async def um(item: dict) -> dict | None:
            async with sem:
                r = await http.get(f"{BASE}/ncm", params={"ncm": item["ncm"], "data": DATA})
            if r.status_code != 200:
                return None
            d = r.json()
            return {"ncm": item["ncm"], "folha": item["descricao"].lstrip("- ").strip(),
                    "posicao": d.get("posicao") or "", "subitem": d.get("subitem") or "",
                    "capitulo": d.get("capitulo") or "", "is": bool(d.get("tributadoPeloImpostoSeletivo"))}

        resultados = [r for r in await asyncio.gather(*(um(i) for i in vigentes)) if r]
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    DESTINO.write_text(json.dumps(resultados, ensure_ascii=False), encoding="utf-8")
    print(f"{len(resultados)} NCM em {DESTINO}", file=sys.stderr)


if __name__ == "__main__":
    asyncio.run(main())
