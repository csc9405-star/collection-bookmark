#!/usr/bin/env python3
"""Generate the PWA icons: warm paper + coral bookmark/catalog motif."""
from PIL import Image, ImageDraw

PAPER = (250, 247, 242, 255)      # #FAF7F2
CARD = (255, 253, 248, 255)       # #FFFDF8
LINE = (232, 221, 205, 255)       # #E8DDCD
BAR = (236, 226, 211, 255)        # #EC E2 D3
CORAL = (225, 48, 108, 255)       # #E1306C
CORAL_DARK = (192, 31, 88, 255)   # #C01F58
GOLD = (192, 138, 30, 255)        # #C08A1E

S = 1024          # master size
SS = 4            # supersample factor


def draw_master(scale=1.0):
    """scale < 1 shrinks the motif into the maskable safe zone."""
    n = S * SS
    img = Image.new("RGBA", (n, n), PAPER)
    d = ImageDraw.Draw(img)

    # motif box in master coordinates
    def X(v):
        return int(v * SS)

    def Y(v):
        return int(v * SS)

    cx, cy = S / 2, S / 2
    def bx(v):
        return X(cx + (v - cx) * scale)

    def by(v):
        return Y(cy + (v - cy) * scale)

    def box(x0, y0, x1, y1):
        return [bx(x0), by(y0), bx(x1), by(y1)]

    # soft shadow under the card
    sh = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle(box(196, 236, 828, 858), radius=Y(92),
                                         fill=(120, 80, 40, 20))
    img.alpha_composite(sh.filter(__import__("PIL.ImageFilter", fromlist=["GaussianBlur"]).GaussianBlur(26 * SS // 4)))

    # card
    d.rounded_rectangle(box(178, 208, 800, 824), radius=Y(78), fill=CARD,
                        outline=LINE, width=Y(14))

    # coral spine on the left edge of the card
    d.rounded_rectangle(box(178, 208, 250, 824), radius=Y(78), fill=CORAL)
    d.rectangle(box(214, 208, 252, 824), fill=CORAL)

    # two catalog lines
    d.rounded_rectangle(box(310, 520, 700, 556), radius=Y(18), fill=BAR)
    d.rounded_rectangle(box(310, 606, 604, 642), radius=Y(18), fill=BAR)

    # little gold tag dot
    d.ellipse(box(312, 372, 402, 462), outline=GOLD, width=Y(18))

    # bookmark ribbon, overlapping the top-right corner of the card
    rb_w = 196
    x0, x1 = 596, 596 + rb_w
    top, bottom = 128, 566
    notch = 76
    poly = [
        (bx(x0), by(top)),
        (bx(x1), by(top)),
        (bx(x1), by(bottom)),
        (bx((x0 + x1) / 2), by(bottom - notch)),
        (bx(x0), by(bottom)),
    ]
    d.polygon(poly, fill=CORAL)

    # a lighter crease inside the ribbon
    d.line([(bx(x0 + 34), by(top + 40)), (bx(x0 + 34), by(bottom - 96))],
           fill=(255, 255, 255, 70), width=Y(10))

    return img


def save(img, size, path):
    img.resize((size, size), Image.LANCZOS).save(path, "PNG", optimize=True)
    print("wrote", path, size)


if __name__ == "__main__":
    master = draw_master(1.0)
    save(master, 512, "icon-512.png")
    save(master, 192, "icon-192.png")
    save(master, 180, "apple-touch-icon.png")

    maskable = draw_master(0.82)
    save(maskable, 512, "icon-maskable-512.png")
