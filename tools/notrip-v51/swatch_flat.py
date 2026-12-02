"""Flat colour squares for the Amazon colour picker (owner, 2026-11-02).

Amazon draws each variation's swatch image as its tile in the Color picker. The renders we
sent first made big product tiles, so the swatches are plain colour now. White gets a thin border
for a white page. NO TEXT OR GRAPHICS: Amazon rejects a LEASH swatch with text, logo or graphic
(issue 100581, seen 2026-11-05 on the "ABC" Black - Personalized swatch, which then showed MAIN
instead). The colour NAME carries plain vs personalised ("Black - Plain, No Name" / "Red - Add a
Name", PatchDesign build-notrip-leash.mjs), so BKP is the same black square as BLK.

    py -3 tools/notrip-v51/swatch_flat.py   -> src/assets/img/notrip-leash/amazon/KP-NT-*.SWCH.jpg

Bump the swatch ?v= in PatchDesign build-notrip-leash.mjs after changing these, or Amazon
keeps its cached copy.
"""
import pathlib

from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE.parents[1] / 'src' / 'assets' / 'img' / 'notrip-leash' / 'amazon'
S = 1000
COLOURS = {
    'BLK': '#2B2E33', 'WHT': '#ECEBE6', 'GRY': '#6E747C', 'RED': '#C13B2E', 'ORG': '#E2652B',
    'YEL': '#EDC220', 'GRN': '#5CBE38', 'TEL': '#006A49', 'BLU': '#2E7FD2', 'PUR': '#9A6FCE',
    'PNK': '#E77CA6', 'BKP': '#2B2E33',
}
# The two green filaments are a light green (GRN) and a dark green (TEL; there is no teal one), owner
# 2026-12-02. TEL = E3, the sleeve green of the Teal MAINs (ba_main.E3; was #159C93). GRN = #5CBE38
# again (it was E3 for a few hours that day).


def swatch(code):
    im = Image.new('RGB', (S, S), COLOURS[code])
    d = ImageDraw.Draw(im)
    if code == 'WHT':
        d.rectangle((0, 0, S - 1, S - 1), outline='#BDBDBD', width=12)
    return im


def main():
    for size in 'SL':
        for code in COLOURS:
            swatch(code).save(OUT / f'KP-NT-{size}-{code}.SWCH.jpg', quality=95)
    print('wrote', 2 * len(COLOURS), 'swatches to', OUT)


if __name__ == '__main__':
    main()
