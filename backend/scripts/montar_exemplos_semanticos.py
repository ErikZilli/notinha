"""Gera data/exemplos_semanticos.{npy,json}: descrições reais normalizadas com NCM de consenso + vetor bge-m3.

Fonte: dados abertos de NF-e do Portal da Transparência de um mês diferente do teste; descrições iguais às
do teste ficam de fora. Uso: .venv\\Scripts\\python scripts\\montar_exemplos_semanticos.py <zip> [maximo]
"""
import asyncio
import csv
import io
import json
import re
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

import httpx
import numpy as np

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
from app.classificacao.semantica import Embedder  # noqa: E402
from app.classificacao.texto import normalizar  # noqa: E402
from scripts.montar_base_classificacao import PREFIXOS  # noqa: E402


async def main(caminho_zip: str, maximo: int) -> None:
    base = [json.loads(x) for x in (RAIZ / "tests/fixtures/classificacao/base.jsonl").open(encoding="utf-8")]
    proibidas = {normalizar(r["descricao"]) for r in base if r["parte"] == "teste"}
    z = zipfile.ZipFile(caminho_zip)
    nome = next(n for n in z.namelist() if n.endswith("NotaFiscalItem.csv"))
    leitor = csv.reader(io.TextIOWrapper(z.open(nome), encoding="latin-1"), delimiter=";")
    cab = next(leitor)
    i_desc, i_ncm, i_emit = cab.index("DESCRIÇÃO DO PRODUTO/SERVIÇO"), cab.index("CÓDIGO NCM/SH"), cab.index("CPF/CNPJ Emitente")
    votos: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    for linha in leitor:
        ncm = re.sub(r"\D", "", linha[i_ncm]).zfill(8)
        if not ncm.startswith(PREFIXOS) or not linha[i_desc].isascii():
            continue
        texto = normalizar(linha[i_desc])
        if len(texto) < 3 or texto in proibidas:
            continue
        votos[texto][ncm].add(linha[i_emit])  # emitente só para contar
    itens = []
    for texto, v in votos.items():
        total = len(set().union(*v.values()))
        ncm, n = max(((k, len(e)) for k, e in v.items()), key=lambda kv: kv[1])
        if n / total >= 0.6:
            itens.append((total, texto, ncm))
    itens.sort(key=lambda t: (-t[0], t[1]))
    itens = itens[:maximo]
    async with httpx.AsyncClient() as http:
        emb = Embedder(http)
        textos = [t for _, t, _ in itens]
        blocos = [await emb(textos[i:i + 128]) for i in range(0, len(textos), 128)]
    np.save(RAIZ / "data/exemplos_semanticos.npy", np.vstack(blocos).astype(np.float16))
    (RAIZ / "data/exemplos_semanticos.json").write_text(
        json.dumps({"modelo": emb.modelo, "ncms": [n for *_, n in itens], "textos": textos}, ensure_ascii=False), encoding="utf-8")
    print(f"{len(itens)} descrições de {len(votos)} distintas")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 40000))
