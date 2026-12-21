"""Gera src/lib/api/exemplos-publicos.json a partir dos XMLs públicos em backend/exemplos/publicos/nfe.

Só para o modo mock: o backend lê os mesmos arquivos de verdade (GET /exemplos). Fonte e licença em FONTES.md.
Uso: python scripts/gerar_exemplos.py (dentro de frontend/)
"""
import json
import xml.etree.ElementTree as ET
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
PASTA = RAIZ / "backend" / "exemplos" / "publicos" / "nfe"
SAIDA = Path(__file__).resolve().parents[1] / "src" / "lib" / "api" / "exemplos-publicos.json"

META = {
    "nfe-sp-alimentos-6itens.xml": {
        "id": "nfe-sp-alimentos",
        "titulo": "Alimentos naturais para revenda",
        "fonte": "akretion/nfelib, amostras de NF-e 4.0 (MIT)",
        "fonte_url": "https://github.com/akretion/nfelib/blob/master/nfelib/nfe/samples/v4_0/leiauteNFe/35180834128745000152550010000474281920007498-nfe.xml",
        "destaque": "Quinoa, granola, grãos e matcha: mostra a diferença entre cesta básica e alíquota padrão em 2027.",
    },
    "nfe-sc-exportacao-fornos.xml": {
        "id": "nfe-sc-exportacao",
        "titulo": "Exportação de fornos industriais",
        "fonte": "akretion/nfelib, amostras de NF-e 4.0 (MIT)",
        "fonte_url": "https://github.com/akretion/nfelib/blob/master/nfelib/nfe/samples/v4_0/leiauteNFe/42220575277525000178550030000292481295366801-procNFe.xml",
        "destaque": "Venda para o exterior: exportação é imune, então não há CBS nem IBS na saída.",
    },
    "nfe-am-2027-ibscbs.xml": {
        "id": "nfe-am-2027",
        "titulo": "NF-e de 2027 com IBS e CBS destacados",
        "fonte": "Hercules-NET/ZeusFiscal, base da NT 2025.002 (LGPL-2.1)",
        "fonte_url": "https://github.com/Hercules-NET/ZeusFiscal/blob/master/NFe.Utils.Testes/NT2025002.Base.xml",
        "destaque": "Nota de homologação já no leiaute da reforma: CBS de R$ 9,00 e IBS de R$ 0,10 sobre R$ 100.",
    },
}


def local(e):
    return e.tag.split("}")[-1]


def primeiro(raiz, nome):
    return next((e for e in raiz.iter() if local(e) == nome), None)


def texto(raiz, nome):
    e = primeiro(raiz, nome)
    return e.text if e is not None else None


ROTULOS = {"frete": "frete", "seguro": "seguro", "outros": "outras despesas", "ipi": "IPI", "st": "ICMS-ST"}
CAMPOS = {"produtos": "vProd", "frete": "vFrete", "seguro": "vSeg", "outros": "vOutro", "ipi": "vIPI", "st": "vST", "desconto": "vDesc", "total": "vNF"}


def brl(v: float) -> str:
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def composicao(r) -> dict | None:
    """Mesma regra do backend (app/parsers/nfe_xml.py): como o vNF se forma a partir do vProd."""
    tot = primeiro(r, "ICMSTot")
    if tot is None or texto(tot, "vProd") is None or texto(tot, "vNF") is None:
        return None
    c = {k: float(texto(tot, tag) or 0) for k, tag in CAMPOS.items()}
    dif = round(c["total"] - c["produtos"], 2)
    explicacao = None
    if dif:
        partes = [f"{rot} de {brl(c[k])}" for k, rot in ROTULOS.items() if c[k] > 0]
        if c["desconto"] > 0:
            partes.append(f"desconto de {brl(c['desconto'])}")
        explicacao = (f"O total inclui {' e '.join(partes)}, que não está nos itens." if partes
                      else f"O total difere da soma dos itens em {brl(dif)}.")
    return {**{k: f"{v:.2f}" for k, v in c.items()}, "diferenca": f"{dif:.2f}", "explicacao": explicacao}


def ler(arq: Path, meta: dict) -> dict:
    r = ET.parse(arq).getroot()
    emit = primeiro(r, "emit")
    inf = primeiro(r, "infNFe")
    itens = []
    for det in (e for e in r.iter() if local(e) == "det"):
        p = {local(c): c.text for c in next(c for c in det if local(c) == "prod")}
        itens.append({
            "descricao": p["xProd"], "ncm": p.get("NCM"), "cfop": p.get("CFOP"),
            "quantidade": str(float(p["qCom"])).rstrip("0").rstrip("."), "unidade": p.get("uCom", "UN"),
            "valor_unitario": f'{float(p["vUnCom"]):.2f}', "valor_total": p["vProd"],
        })
    chave = (inf.get("Id") or "").removeprefix("NFe") or None
    return {
        **meta,
        "tipo": "NF-e",
        "emitente": texto(emit, "xNome"),
        "uf": texto(emit, "UF"),
        "cnpj": texto(emit, "CNPJ"),
        "data_emissao": texto(r, "dhEmi"),
        "chave": chave,
        "numero": texto(r, "nNF"),
        "serie": texto(r, "serie"),
        "homologacao": texto(r, "tpAmb") == "2",
        "total": texto(r, "vNF"),
        "composicao_total": composicao(r),
        "qtd_itens": len(itens),
        "itens": itens,
    }


saida = [ler(PASTA / nome, meta) for nome, meta in META.items()]
SAIDA.write_text(json.dumps(saida, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"{len(saida)} exemplos em {SAIDA}")
