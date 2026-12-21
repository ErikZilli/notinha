"""Monta a base de teste da classificação a partir dos dados abertos de NF-e do Portal da Transparência.

Fonte: https://portaldatransparencia.gov.br/download-de-dados/notas-fiscais/AAAAMM (itens de NF-e
emitidas para órgãos federais; descrição real do emitente + NCM informado por ele). Só ficam descrição,
NCM, CFOP e UF: nada de CNPJ, nome de empresa ou chave.

Uso: .venv\\Scripts\\python scripts\\montar_base_classificacao.py <zip baixado> [por_capitulo]
Saída: tests/fixtures/classificacao/base.jsonl (campo "parte": treino ou teste, sorteado por hash).
"""
import csv
import hashlib
import io
import json
import re
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

DESTINO = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "classificacao" / "base.jsonl"
# Varejo de supermercado, farmácia, higiene, limpeza e posto.
PREFIXOS = tuple(f"{c:02d}" for c in range(2, 25)) + ("30", "33", "34", "2710", "4818", "9619", "3808", "4011")


def grupo(ncm: str) -> str:
    return ncm[:4] if ncm.startswith(("2710", "4818", "9619", "3808", "4011")) else ncm[:2]


def main(caminho_zip: str, por_grupo: int = 25) -> None:
    z = zipfile.ZipFile(caminho_zip)
    nome = next(n for n in z.namelist() if n.endswith("NotaFiscalItem.csv"))
    leitor = csv.reader(io.TextIOWrapper(z.open(nome), encoding="latin-1"), delimiter=";")
    cab = next(leitor)
    i_desc, i_ncm = cab.index("DESCRIÇÃO DO PRODUTO/SERVIÇO"), cab.index("CÓDIGO NCM/SH")
    i_cfop, i_uf = cab.index("CFOP"), cab.index("UF EMITENTE")
    i_emit = cab.index("CPF/CNPJ Emitente")
    # Consenso: a mesma descrição vinda de 2 ou mais emitentes diferentes; vale o NCM da maioria (filtra NCM errado do emitente).
    votos: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))  # NCM -> emitentes
    exemplo: dict[str, dict] = {}
    for linha in leitor:
        ncm = re.sub(r"\D", "", linha[i_ncm]).zfill(8)  # o CSV perde o zero da frente
        desc = re.sub(r"\s+", " ", linha[i_desc]).strip().upper()
        if len(ncm) != 8 or not ncm.startswith(PREFIXOS) or not (4 <= len(desc) <= 60):
            continue
        if re.search(r"\d{11}", desc) or "CPF" in desc or not desc.isascii():  # nunca guardar algo que pareça documento
            continue
        chave = re.sub(r"[^A-Z0-9]", "", desc)
        votos[chave][ncm].add(linha[i_emit])  # só para contar emitentes distintos; não vai para a saída
        exemplo.setdefault(chave, {"descricao": desc, "cfop": linha[i_cfop][:4], "uf": linha[i_uf]})
    por: dict[str, list[dict]] = defaultdict(list)
    for chave, v in votos.items():
        total = len(set().union(*v.values()))
        ncm, n = max(((k, len(e)) for k, e in v.items()), key=lambda kv: kv[1])
        if total >= 2 and n / total >= 0.6:
            por[grupo(ncm)].append({**exemplo[chave], "ncm": ncm, "emitentes": total})
    saida = []
    for g in sorted(por):
        itens = sorted(por[g], key=lambda r: hashlib.sha1(r["descricao"].encode()).hexdigest())[:por_grupo]
        for r in itens:
            r["parte"] = "teste" if int(hashlib.sha1(r["descricao"].encode()).hexdigest(), 16) % 2 else "treino"
            saida.append(r)
    DESTINO.parent.mkdir(parents=True, exist_ok=True)
    DESTINO.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in saida), encoding="utf-8")
    teste = sum(r["parte"] == "teste" for r in saida)
    print(f"{len(saida)} itens ({teste} teste, {len(saida) - teste} treino) em {len(por)} grupos -> {DESTINO}")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 25)
