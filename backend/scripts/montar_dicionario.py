"""Gera app/classificacao/dicionario_ncm.json: frase comum de descrição -> NCM de consenso.

Fonte: dados abertos de NF-e do Portal da Transparência de um mês DIFERENTE do usado no teste.
Descrições iguais às do teste (normalizadas) são descartadas para não vazar a resposta.
Uso: .venv\\Scripts\\python scripts\\montar_dicionario.py <zip de outro mês>
"""
import csv
import io
import json
import re
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.classificacao.texto import chaves, normalizar  # noqa: E402
from scripts.montar_base_classificacao import PREFIXOS  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "app" / "classificacao" / "dicionario_ncm.json"
MIN_EMITENTES, MIN_PARTE = 3, 0.6


def main(caminho_zip: str) -> None:
    base = [json.loads(linha) for linha in (RAIZ / "tests/fixtures/classificacao/base.jsonl").open(encoding="utf-8")]
    proibidas = {normalizar(r["descricao"]) for r in base if r["parte"] == "teste"}
    z = zipfile.ZipFile(caminho_zip)
    nome = next(n for n in z.namelist() if n.endswith("NotaFiscalItem.csv"))
    leitor = csv.reader(io.TextIOWrapper(z.open(nome), encoding="latin-1"), delimiter=";")
    cab = next(leitor)
    i_desc, i_ncm, i_emit = cab.index("DESCRIÇÃO DO PRODUTO/SERVIÇO"), cab.index("CÓDIGO NCM/SH"), cab.index("CPF/CNPJ Emitente")
    votos: dict[str, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
    descartadas = 0
    for linha in leitor:
        ncm = re.sub(r"\D", "", linha[i_ncm]).zfill(8)
        if len(ncm) != 8 or not ncm.startswith(PREFIXOS) or not linha[i_desc].isascii():
            continue
        if normalizar(linha[i_desc]) in proibidas:
            descartadas += 1
            continue
        for chave in chaves(linha[i_desc]):
            votos[chave][ncm].add(linha[i_emit])  # emitente só para contar; não vai para a saída
    dic = {}
    for chave, v in votos.items():
        total = len(set().union(*v.values()))
        if total < MIN_EMITENTES:
            continue
        por_posicao: dict[str, set[str]] = defaultdict(set)
        for k, e in v.items():
            por_posicao[k[:4]] |= e
        pos, n4 = max(((k, len(e)) for k, e in por_posicao.items()), key=lambda kv: kv[1])
        if n4 / total < MIN_PARTE:
            continue
        ncm, n8 = max(((k, len(e)) for k, e in v.items() if k.startswith(pos)), key=lambda kv: kv[1])
        # [NCM mais votado, parte dele, posição de 4 dígitos, parte da posição, emitentes]
        dic[chave] = [ncm, round(n8 / total, 2), pos, round(n4 / total, 2), total]
    DESTINO.write_text(json.dumps(dict(sorted(dic.items())), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(dic)} frases -> {DESTINO} ({descartadas} linhas iguais ao teste descartadas)")


if __name__ == "__main__":
    main(sys.argv[1])
