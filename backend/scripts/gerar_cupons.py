"""Gera cupons FICTÍCIOS em PNG (com gabarito) para medir o provedor de visão.

Uso: .venv\\Scripts\\python scripts\\gerar_cupons.py
"""
import json
import random
from decimal import Decimal
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

DESTINO = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "cupons"
FONTE = "C:/Windows/Fonts/consola.ttf"

# (descrição no cupom, qtd, un, preço, NCMs aceitos, cClassTrib aceitos, categoria)
CUPONS = [
    {
        "loja": "MERCADO BOM PRECO FICTICIO LTDA", "cnpj": "11.222.333/0001-81", "data": "14/12/2026 18:42:10",
        "itens": [
            ("ARROZ PARBOILIZADO T1 5KG", "1", "UN", "24.90", ["10063021", "10063011"], ["200003"], "alimentos"),
            ("FEIJAO CARIOCA 1KG", "2", "UN", "7.99", ["07133399", "07133319"], ["200003"], "alimentos"),
            ("LEITE UHT INTEGRAL 1L", "6", "UN", "4.89", ["04012010", "04011010"], ["200003"], "alimentos"),
            ("BANANA PRATA KG", "1,250", "KG", "5.98", ["08039000"], ["200014"], "hortifruti"),
            ("REFRIG GUARANA 2L", "1", "UN", "8.49", ["22021000"], ["000001"], "bebidas"),
            ("SABONETE ERVA DOCE 85G", "4", "UN", "2.19", ["34011190"], ["200035"], "higiene"),
        ],
    },
    {
        "loja": "PANIFICADORA TRIGO DOURADO FICTICIA", "cnpj": "22.333.444/0001-05", "data": "16/12/2026 07:15:33",
        "itens": [
            ("PAO FRANCES KG", "0,480", "KG", "16.90", ["19059090"], ["200003"], "padaria"),
            ("CAFE TORRADO MOIDO 500G", "1", "UN", "21.90", ["09012100"], ["200003"], "alimentos"),
            ("ACUCAR REFINADO 1KG", "1", "UN", "4.79", ["17019900"], ["200003"], "alimentos"),
            ("MANTEIGA C/ SAL 200G", "1", "UN", "12.50", ["04051000"], ["200003"], "alimentos"),
            ("PRESUNTO FATIADO KG", "0,200", "KG", "39.90", ["16024900", "16024100"], ["000001"], "alimentos"),
        ],
    },
    {
        "loja": "FARMACIA SAUDE E VIDA FICTICIA", "cnpj": "33.444.555/0001-30", "data": "18/12/2026 20:03:51",
        "itens": [
            ("DIPIRONA SODICA 500MG 10CP", "1", "UN", "6.90", ["30049099", "30049069"], ["200032", "200009"], "higiene"),
            ("CREME DENTAL 90G", "2", "UN", "4.49", ["33061000"], ["200035"], "higiene"),
            ("SHAMPOO 350ML", "1", "UN", "18.90", ["33051000"], ["000001"], "higiene"),
            ("ABSORVENTE C/ ABAS 8UN", "1", "UN", "5.99", ["96190000"], ["200013"], "higiene"),
        ],
    },
    {
        "loja": "HORTIFRUTI E BEBIDAS FICTICIO ME", "cnpj": "44.555.666/0001-74", "data": "20/12/2026 11:27:09",
        "itens": [
            ("TOMATE ITALIANO KG", "0,860", "KG", "7.49", ["07020000"], ["200014"], "hortifruti"),
            ("OVOS BRANCOS DZ", "1", "DZ", "11.90", ["04072100", "04072900"], ["200014"], "hortifruti"),
            ("MACARRAO ESPAGUETE 500G", "2", "UN", "4.29", ["19021900", "19021100"], ["200003"], "alimentos"),
            ("CERVEJA PILSEN LATA 350ML", "12", "UN", "3.49", ["22030000"], ["000001"], "bebidas"),
            ("AGUA MINERAL S/ GAS 1,5L", "2", "UN", "2.99", ["22011000"], ["000001"], "bebidas"),
            ("CHOCOLATE AO LEITE 90G", "1", "UN", "6.79", ["18063210", "18063220", "18069000"], ["000001"], "outros"),
        ],
    },
]


def _br(v: Decimal) -> str:
    return f"{v:.2f}".replace(".", ",")


def gerar() -> None:
    DESTINO.mkdir(parents=True, exist_ok=True)
    fonte = ImageFont.truetype(FONTE, 22)
    fonte_b = ImageFont.truetype("C:/Windows/Fonts/consolab.ttf", 24)
    gabarito = []
    rnd = random.Random(42)
    for n, c in enumerate(CUPONS, start=1):
        linhas: list[tuple[str, ImageFont.FreeTypeFont]] = [
            (c["loja"], fonte_b), (f"CNPJ: {c['cnpj']}", fonte), ("RUA FICTICIA, 100 - CENTRO", fonte),
            ("-" * 42, fonte), ("DOCUMENTO AUXILIAR DA NOTA FISCAL", fonte), ("DE CONSUMIDOR ELETRONICA", fonte),
            ("-" * 42, fonte), ("# DESCRICAO        QTD UN  VL UN   VL TOT", fonte),
        ]
        total = Decimal("0")
        itens_gab = []
        for i, (desc, q, un, preco, ncms, ccts, cat) in enumerate(c["itens"], start=1):
            qtd = Decimal(q.replace(",", "."))
            vt = (qtd * Decimal(preco)).quantize(Decimal("0.01"))
            total += vt
            linhas.append((f"{i:03d} {desc}", fonte))
            linhas.append((f"{q:>14} {un:<3} X {_br(Decimal(preco)):>7} = {_br(vt):>8}", fonte))
            itens_gab.append({"descricao": desc, "quantidade": str(qtd), "unidade": un, "valor_total": str(vt),
                              "ncm_aceitos": ncms, "cclasstrib_aceitos": ccts, "categoria": cat})
        linhas += [
            ("-" * 42, fonte), (f"QTD. TOTAL DE ITENS {len(c['itens']):>22}", fonte),
            (f"VALOR TOTAL R$ {_br(total):>27}", fonte_b), (f"FORMA PAGAMENTO: PIX {_br(total):>21}", fonte),
            ("-" * 42, fonte), (f"EMISSAO: {c['data']}", fonte), ("CONSUMIDOR NAO IDENTIFICADO", fonte),
            ("*** CUPOM FICTICIO PARA TESTE ***", fonte),
        ]
        altura = 40 + 32 * len(linhas)
        img = Image.new("L", (620, altura), 248)
        d = ImageDraw.Draw(img)
        for k, (texto, f) in enumerate(linhas):
            d.text((24, 20 + 32 * k), texto, fill=rnd.randint(20, 60), font=f)
        # Leve aspecto de foto: ruído, desfoque e rotação pequenos.
        ruido = Image.effect_noise(img.size, 18).point(lambda p: p // 10)
        img = Image.blend(img, ruido.convert("L"), 0.06).filter(ImageFilter.GaussianBlur(0.6))
        img = img.rotate(rnd.uniform(-2.0, 2.0), expand=True, fillcolor=200)
        arquivo = f"cupom_{n}.png"
        img.convert("RGB").save(DESTINO / arquivo)
        gabarito.append({"arquivo": arquivo, "loja": c["loja"], "cnpj": c["cnpj"].translate(str.maketrans("", "", "./-")),
                         "total": str(total), "itens": itens_gab})
    (DESTINO / "gabarito.json").write_text(json.dumps(gabarito, ensure_ascii=False, indent=1), encoding="utf-8")
    (DESTINO / "FONTES.md").write_text(
        "# Cupons de teste\n\nTodos FICTÍCIOS, gerados por `scripts/gerar_cupons.py` (lojas, CNPJ e preços inventados, "
        "sem CPF). `gabarito.json` traz os valores certos e os NCM/cClassTrib aceitos, conferidos na calculadora oficial.\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    gerar()
