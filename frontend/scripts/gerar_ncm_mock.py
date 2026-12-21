"""Gera src/lib/api/ncm-varejo.json: recorte da tabela oficial de NCM (backend/data/ncm_indice.json)
com os capítulos de mercado e varejo. Só para o modo mock; no modo http a busca é o GET /ncm do backend.
Uso: python scripts/gerar_ncm_mock.py (dentro de frontend/)
"""
import json
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
CAPITULOS = {"02", "03", "04", "07", "08", "09", "10", "11", "15", "16", "17", "18", "19", "20", "21", "22", "33", "34", "48", "96"}

dados = json.loads((RAIZ / "backend" / "data" / "ncm_indice.json").read_text(encoding="utf-8"))
saida = []
for d in dados:
    if d["ncm"][:2] not in CAPITULOS:
        continue
    folha = d["folha"].strip()
    sub = d["subitem"].strip()
    desc = folha if folha.lower() not in ("outros", "outras") else f"{sub} (outros)" if sub.lower() not in ("outros", "outras") else f"{d['posicao'].rstrip('.')} (outros)"
    saida.append({"ncm": d["ncm"], "descricao": desc, "caminho": f"{d['capitulo'].rstrip('.')} › {d['posicao'].rstrip('.')}"})
destino = Path(__file__).resolve().parents[1] / "src" / "lib" / "api" / "ncm-varejo.json"
destino.write_text(json.dumps(saida, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print(len(saida), "NCMs,", destino.stat().st_size // 1024, "KB")
