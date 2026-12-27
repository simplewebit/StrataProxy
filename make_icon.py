# -*- coding: utf-8 -*-
"""
Costruisce strata-proxy.ico e strata-proxy.png: piastrella scura e gateway
(telaio bianco, nodo verde al centro, due frecce che entrano ed escono).
Diversa da strata-sync.ico (tre barre): qui non ci sono barre.

Ogni dimensione è disegnata da zero, le copie restano nitide.
A <=24 px: pallina verde con freccia bianca (leggibile a ogni dimensione).

Uso:  ..venv/Scripts/python.exe make_icon.py
Esito: strata-proxy.ico (256, 128, 64, 48, 32, 24, 16) e strata-proxy.png
(256) nella cartella.
"""

import struct
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
OUT = HERE / "strata-proxy.ico"
PNG_OUT = HERE / "strata-proxy.png"

BG = (22, 26, 29, 255)
BAR = (238, 241, 243, 255)
GREEN = (52, 211, 153, 255)
WHITE = (238, 241, 243, 255)
SIZES = [256, 128, 64, 48, 32, 24, 16]


def render(s):
    """L'icona intera a s px: piastrella + gateway (telaio bianco, nodo
    verde al centro, due frecce che entrano ed escono). Diversa da sync,
    che ha tre barre: qui non ci sono barre."""
    k = s / 256.0
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, s - 1, s - 1], radius=max(2, int(40 * k)), fill=BG)
    cy = 128 * k
    if s <= 24:
        # pallina verde con freccia bianca a destra (proxy)
        r = max(4, int(32 * k))
        d.ellipse([s // 2 - r, s // 2 - r, s // 2 + r - 1, s // 2 + r - 1], fill=GREEN)
        t = max(1, s // 8)
        x0, x1 = int(0.30 * s), int(0.72 * s)
        d.rectangle([x0, cy - t // 2, x1, cy + t // 2 - 1], fill=WHITE)
        h = max(2, s // 6)
        d.polygon([(x1 - h, cy - h), (x1 - h, cy + h), (x1, cy)], fill=WHITE)
        return im
    # telaio bianco (gateway)
    d.rounded_rectangle([55 * k, 70 * k, 201 * k, 186 * k], radius=20 * k,
                        outline=WHITE, width=max(2, int(10 * k)))
    # nodo verde al centro
    r = 34 * k
    d.ellipse([128 * k - r, cy - r, 128 * k + r - 1, cy + r - 1], fill=GREEN)
    # due frecce bianche che entrano ed escono, entrambe a destra
    for x0, x1 in ((62 * k, 92 * k), (164 * k, 194 * k)):
        d.rectangle([x0, cy - 5 * k, x1, cy + 5 * k], fill=WHITE)
        d.polygon([(x1 - 14 * k, cy - 9 * k), (x1 - 14 * k, cy + 9 * k),
                   (x1 + 2 * k, cy)], fill=WHITE)
    return im


def save_ico(path, images):
    """ICO a mano: header + directory + un PNG per dimensione (Vista+ lo legge)."""
    blobs = []
    for im in images:
        buf = BytesIO()
        im.save(buf, format="PNG")
        blobs.append(buf.getvalue())
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    directory = b""
    for s, blob in zip(SIZES, blobs):
        w = h = 0 if s >= 256 else s  # 0 nella directory = 256
        directory += struct.pack("<BBBBHHII", w, h, 0, 0, 1, 32, len(blob), offset)
        offset += len(blob)
    path.write_bytes(header + directory + b"".join(blobs))


def main():
    frames = [render(s) for s in SIZES]
    save_ico(OUT, frames)
    render(256).save(PNG_OUT)
    print(f"scritta {OUT} ({OUT.stat().st_size} byte)")
    print(f"scritto {PNG_OUT} ({PNG_OUT.stat().st_size} byte)")
    for s in (256, 64, 32, 16):
        render(s).resize((s * 2, s * 2), Image.NEAREST).save(HERE / f"preview_{s}.png")


if __name__ == "__main__":
    main()
