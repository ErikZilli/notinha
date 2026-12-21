"""Gera os ícones do app instalável (public/icon-*.png) a partir da marca do logo:
quadrado escuro (--ink) com o cupom verde-limão (--lime) de borda serrilhada.
Uso: python scripts/gerar_icones.py (dentro de frontend/)
"""
from pathlib import Path
from PIL import Image, ImageDraw

INK, LIME = (10, 15, 29), (200, 242, 74)
PUBLIC = Path(__file__).resolve().parents[1] / "public"


def icone(tam: int, maskable: bool) -> Image.Image:
    esc = 4  # desenha grande e reduz, para a borda sair lisa
    t = tam * esc
    im = Image.new("RGBA", (t, t), INK + (255,) if maskable else (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if not maskable:
        d.rounded_rectangle((0, 0, t - 1, t - 1), radius=int(t * 0.22), fill=INK)
    # cupom: 41% x 50% do lado (proporção 14x17 do logo); maskable fica dentro da zona segura de 80%
    k = 0.8 if maskable else 1.0
    w, h = t * 0.41 * k, t * 0.50 * k
    x0, y0 = (t - w) / 2, (t - h) / 2
    dentes = 4
    passo = w / dentes
    alt = passo * 0.45
    pts = [(x0, y0), (x0 + w, y0), (x0 + w, y0 + h - alt)]
    for i in range(dentes, 0, -1):
        pts += [(x0 + passo * (i - 0.5), y0 + h), (x0 + passo * (i - 1), y0 + h - alt)]
    d.polygon(pts, fill=LIME)
    # linhas do cupom
    for i, frac in enumerate((0.28, 0.46, 0.64)):
        larg = w * (0.62 if i < 2 else 0.4)
        yy = y0 + h * frac
        d.rounded_rectangle((x0 + w * 0.19, yy, x0 + w * 0.19 + larg, yy + h * 0.07), radius=h * 0.035, fill=INK)
    return im.resize((tam, tam), Image.LANCZOS)


for tam in (192, 512):
    icone(tam, False).save(PUBLIC / f"icon-{tam}.png")
    icone(tam, True).save(PUBLIC / f"icon-maskable-{tam}.png")
icone(180, True).convert("RGB").save(PUBLIC / "apple-touch-icon.png")
print("ícones em", PUBLIC)
