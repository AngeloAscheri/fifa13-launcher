#!/usr/bin/env python3
"""Dibuja las letras del launcher (Noto Sans, normal y negrita) en un atlas y lo escribe como header C: fuente_atlas.h.

    armar_fuente.py [SALIDA.h]

Solo se usa al compilar (acá hay Pillow); el launcher lleva el atlas adentro y no necesita bibliotecas de fuentes.
Noto Sans: licencia SIL Open Font License (se puede redistribuir embebida).
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FUENTES = {"normal": "/usr/share/fonts/google-noto/NotoSans-Regular.ttf",
           "negrita": "/usr/share/fonts/google-noto/NotoSans-Bold.ttf"}
TAM = 96          # px de alto de diseño: se achica al dibujar (pantallas de 720p a 4K)
CARACTERES = ([chr(c) for c in range(32, 127)] + list("áéíóúÁÉÍÓÚñÑüÜ¿¡ºª°·–—…“”‘’«»•→✓"))


def main():
    salida = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).with_name("fuente_atlas.h"))
    glifos, imgs = [], []
    ancho_atlas, x, y, fila = 2048, 0, 0, 0
    for estilo, ruta in FUENTES.items():
        f = ImageFont.truetype(ruta, TAM)
        asc, desc = f.getmetrics()
        for ch in CARACTERES:
            try:
                l, t, r, b = f.getbbox(ch)
            except Exception:
                continue
            avance = f.getlength(ch)
            w, h = max(0, r - l), max(0, b - t)
            if w and h:
                if x + w + 2 > ancho_atlas:
                    x, y, fila = 0, y + fila + 2, 0
                im = Image.new("L", (w, h), 0)
                ImageDraw.Draw(im).text((-l, -t), ch, font=f, fill=255)
                imgs.append((im, x, y))
                gx, gy = x, y
                x += w + 2
                fila = max(fila, h)
            else:
                gx = gy = 0
            glifos.append((0 if estilo == "normal" else 1, ord(ch), gx, gy, w, h, l, t - asc, round(avance * 64)))
    alto_atlas = y + fila
    atlas = Image.new("L", (ancho_atlas, alto_atlas), 0)
    for im, gx, gy in imgs:
        atlas.paste(im, (gx, gy))
    datos = atlas.tobytes()
    with open(salida, "w") as o:
        o.write("/* generado por armar_fuente.py: no editar */\n")
        o.write(f"#define ATLAS_W {ancho_atlas}\n#define ATLAS_H {alto_atlas}\n#define FUENTE_TAM {TAM}\n")
        o.write("#define FUENTE_ASC %d\n#define FUENTE_DESC %d\n" % ImageFont.truetype(FUENTES["normal"], TAM).getmetrics())
        o.write("typedef struct { unsigned char estilo; unsigned cp; short x, y, w, h, dx, dy; int avance64; } Glifo;\n")
        o.write(f"static const Glifo GLIFOS[{len(glifos)}] = {{\n")
        for g in glifos:
            o.write("  {%d,%d,%d,%d,%d,%d,%d,%d,%d},\n" % g)
        o.write("};\n")
        o.write(f"static const unsigned char ATLAS[{len(datos)}] = {{\n")
        for i in range(0, len(datos), 32):
            o.write(",".join(str(b) for b in datos[i:i + 32]) + ",\n")
        o.write("};\n")
    print(f"{salida}: {len(glifos)} glifos, atlas {ancho_atlas}x{alto_atlas}")


if __name__ == "__main__":
    main()
