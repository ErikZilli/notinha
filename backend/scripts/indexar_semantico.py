"""Gera data/ncm_semantico.{npy,json}: vetores bge-m3 da tabela NCM oficial (precisa de data/ncm_indice.json e do Ollama).

Uso: ollama pull bge-m3; .venv\\Scripts\\python scripts\\indexar_semantico.py   (alguns minutos na GPU)
"""
import asyncio
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.classificacao.semantica import Embedder, IndiceSemantico  # noqa: E402

DADOS = Path(__file__).resolve().parent.parent / "data"


async def main() -> None:
    async with httpx.AsyncClient() as http:
        await IndiceSemantico.construir(DADOS / "ncm_indice.json", DADOS, Embedder(http))
    print("ok", DADOS / "ncm_semantico.npy")


if __name__ == "__main__":
    asyncio.run(main())
