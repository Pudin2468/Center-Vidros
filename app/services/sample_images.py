"""Ilustrações geradas com Pillow para os produtos de exemplo do seed.

Não substituem fotos reais: servem apenas para o catálogo ter aparência
completa logo após a instalação. O administrador troca pelas fotos da obra.
"""
from __future__ import annotations

from PIL import Image, ImageDraw, ImageFilter

W, H = 1200, 900

GLASS = {
    "incolor": (205, 228, 234),
    "fume": (120, 128, 134),
    "verde": (150, 200, 170),
    "bronze": (176, 144, 112),
    "jateado": (232, 236, 238),
    "espelho": (190, 200, 210),
    "acrilico": (238, 242, 246),
}
PROFILE = {
    "preto": (34, 36, 38),
    "branco": (244, 244, 244),
    "natural": (176, 182, 188),
    "bronze": (110, 84, 62),
    "dourado": (190, 160, 96),
}


def _background(wall=(236, 238, 240), floor=(206, 210, 214)) -> Image.Image:
    img = Image.new("RGB", (W, H), wall)
    d = ImageDraw.Draw(img)
    for y in range(H):  # leve gradiente na parede
        t = y / H
        c = tuple(int(wall[i] * (1 - 0.06 * t)) for i in range(3))
        d.line([(0, y), (W, y)], fill=c)
    d.rectangle([0, int(H * 0.86), W, H], fill=floor)
    return img


def _glass_panel(img: Image.Image, box, tint, alpha=110, frosted=False) -> None:
    x0, y0, x1, y1 = box
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    od.rectangle(box, fill=(*tint, alpha))
    # reflexos diagonais
    for k, a in ((0.18, 70), (0.30, 40)):
        sx = x0 + (x1 - x0) * k
        od.polygon(
            [(sx, y0), (sx + (x1 - x0) * 0.12, y0), (sx - (x1 - x0) * 0.25, y1), (sx - (x1 - x0) * 0.37, y1)],
            fill=(255, 255, 255, a),
        )
    if frosted:
        od.rectangle(box, fill=(255, 255, 255, 120))
    img.paste(Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB"))


def _frame(d: ImageDraw.ImageDraw, box, color, width=14) -> None:
    d.rectangle(box, outline=color, width=width)


def _shadow(img: Image.Image, box) -> None:
    x0, y0, x1, y1 = box
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([x0, y1 - 10, x1, y1 + 26], fill=(0, 0, 0, 70))
    sh = sh.filter(ImageFilter.GaussianBlur(14))
    img.paste(Image.alpha_composite(img.convert("RGBA"), sh).convert("RGB"))


def leaf_system(leaves=2, kind="porta", glass="incolor", profile="preto",
                fixed=None, handle="puxador") -> Image.Image:
    """Janelas/portas de correr de N folhas."""
    img = _background()
    d = ImageDraw.Draw(img)
    if kind == "janela":
        box = (220, 170, 980, 600)
        d.rectangle([0, 600, W, 640], fill=(222, 224, 226))  # peitoril
    else:
        box = (200, 90, 1000, int(H * 0.86))
    x0, y0, x1, y1 = box
    color = PROFILE[profile]
    _shadow(img, box)
    _glass_panel(img, box, GLASS[glass])
    d = ImageDraw.Draw(img)
    _frame(d, box, color, 18)
    lw = (x1 - x0) / leaves
    for i in range(1, leaves):
        x = x0 + lw * i
        d.rectangle([x - 6, y0, x + 6, y1], fill=color)
    # trilhos
    d.rectangle([x0, y0, x1, y0 + 22], fill=color)
    d.rectangle([x0, y1 - 22, x1, y1], fill=color)
    # puxadores
    for i in range(leaves):
        if fixed and i in fixed:
            continue
        cx = x0 + lw * i + (lw - 30 if i % 2 == 0 else 30)
        cy = (y0 + y1) / 2
        if handle == "puxador":
            d.rounded_rectangle([cx - 5, cy - 60, cx + 5, cy + 60], radius=5, fill=(70, 74, 78))
        else:
            d.ellipse([cx - 10, cy - 10, cx + 10, cy + 10], fill=(70, 74, 78))
    return img


def bathroom_box(glass="incolor", profile="preto", style="frontal") -> Image.Image:
    img = _background(wall=(232, 234, 236), floor=(196, 200, 204))
    d = ImageDraw.Draw(img)
    # azulejos
    for x in range(0, W, 120):
        d.line([(x, 0), (x, int(H * 0.86))], fill=(220, 222, 224), width=2)
    for y in range(0, int(H * 0.86), 120):
        d.line([(0, y), (W, y)], fill=(220, 222, 224), width=2)
    # chuveiro
    d.rectangle([592, 100, 604, 220], fill=(150, 154, 158))
    d.ellipse([560, 210, 636, 240], fill=(150, 154, 158))
    color = PROFILE[profile]
    box = (230, 140, 970, int(H * 0.86))
    x0, y0, x1, y1 = box
    _glass_panel(img, box, GLASS[glass], alpha=90, frosted=(glass == "jateado"))
    d = ImageDraw.Draw(img)
    mid = (x0 + x1) / 2
    d.rectangle([x0, y0, x1, y0 + 14], fill=color)          # trilho superior
    d.rectangle([x0, y1 - 10, x1, y1], fill=color)           # soleira
    d.rectangle([x0, y0, x0 + 10, y1], fill=color)
    d.rectangle([x1 - 10, y0, x1, y1], fill=color)
    if style == "canto":
        d.line([(mid, y0), (mid, y1)], fill=color, width=8)
    else:
        d.line([(mid - 20, y0 + 14), (mid - 20, y1 - 10)], fill=(150, 160, 168), width=3)
    # roldanas
    for rx in (mid - 160, mid + 40):
        d.ellipse([rx - 14, y0 + 2, rx + 14, y0 + 30], fill=(90, 94, 98))
    d.rounded_rectangle([mid + 10, 420, mid + 22, 560], radius=6, fill=(80, 84, 88))
    return img


def pivot_door(glass="incolor", profile="preto") -> Image.Image:
    img = _background(wall=(226, 228, 230))
    d = ImageDraw.Draw(img)
    box = (380, 60, 820, int(H * 0.86))
    _shadow(img, box)
    _glass_panel(img, box, GLASS[glass], alpha=120)
    d = ImageDraw.Draw(img)
    x0, y0, x1, y1 = box
    color = PROFILE[profile]
    d.rectangle([x0 - 40, y0 - 10, x1 + 40, y0], fill=color)
    d.rectangle([x0 + 40, y0, x0 + 90, y0 + 18], fill=color)   # pivô superior
    d.rectangle([x0 + 40, y1 - 18, x0 + 90, y1], fill=color)   # pivô inferior
    d.rounded_rectangle([x1 - 70, 260, x1 - 54, 620], radius=8, fill=color)  # puxador longo
    return img


def sink_cabinet(material="vidro", glass="fume", profile="natural") -> Image.Image:
    img = _background(wall=(234, 236, 238), floor=(210, 212, 214))
    d = ImageDraw.Draw(img)
    d.rectangle([150, 300, 1050, 350], fill=(84, 88, 92))          # bancada
    d.ellipse([520, 312, 680, 340], fill=(200, 204, 208))         # cuba
    d.rectangle([592, 250, 608, 312], fill=(150, 154, 158))       # torneira
    box = (190, 350, 1010, 760)
    tint = GLASS["acrilico"] if material == "acrilico" else GLASS[glass]
    _glass_panel(img, box, tint, alpha=150 if material == "acrilico" else 120,
                 frosted=(material == "acrilico"))
    d = ImageDraw.Draw(img)
    color = PROFILE[profile]
    _frame(d, box, color, 10)
    mid = (box[0] + box[2]) / 2
    d.line([(mid, box[1]), (mid, box[3])], fill=color, width=8)
    for hx in (mid - 40, mid + 28):
        d.rounded_rectangle([hx, 520, hx + 12, 600], radius=5, fill=(70, 74, 78))
    return img


def light_holder(leaves=4, glass="incolor", profile="preto") -> Image.Image:
    img = leaf_system(leaves=leaves, kind="porta", glass=glass, profile=profile, handle="concha")
    d = ImageDraw.Draw(img)
    d.rectangle([180, 70, 1020, 92], fill=PROFILE[profile])  # trilho aparente
    return img


def hardware_detail(profile="preto", glass="incolor", label="roldana") -> Image.Image:
    """Close-up de ferragem/perfil (segunda foto da galeria)."""
    img = Image.new("RGB", (W, H), (226, 229, 232))
    d = ImageDraw.Draw(img)
    color = PROFILE[profile]
    _glass_panel(img, (0, 330, W, H), GLASS[glass], alpha=130)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 230, W, 340], fill=color)               # perfil/trilho
    d.rectangle([0, 330, W, 346], fill=tuple(max(0, c - 25) for c in color))
    if label == "roldana":
        for cx in (380, 820):
            d.rounded_rectangle([cx - 110, 300, cx + 110, 430], radius=18, fill=(64, 68, 72))
            d.ellipse([cx - 62, 214, cx + 62, 338], fill=(48, 50, 54), outline=(130, 134, 138), width=6)
            d.ellipse([cx - 16, 260, cx + 16, 292], fill=(150, 154, 158))
            for sx in (cx - 80, cx + 80):
                d.ellipse([sx - 12, 380, sx + 12, 404], fill=(160, 164, 168))
    else:  # dobradiça / pivô
        d.rounded_rectangle([450, 300, 750, 520], radius=22, fill=(64, 68, 72))
        for sx in (500, 700):
            d.ellipse([sx - 14, 450, sx + 14, 478], fill=(160, 164, 168))
    return img


def acrylic_detail() -> Image.Image:
    img = Image.new("RGB", (W, H), (230, 233, 236))
    _glass_panel(img, (120, 120, 1080, 780), GLASS["acrilico"], alpha=170, frosted=True)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([560, 300, 640, 600], radius=30, outline=(150, 156, 162), width=10)
    return img
