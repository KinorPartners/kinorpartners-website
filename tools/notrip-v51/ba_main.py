"""The before/after Amazon MAIN for every No-Trip SKU, made locally (no image API).

Layout (owner, 2026-12-01 - "the product is too small"): BEFORE stacked over AFTER, each panel
cropped to the action zone (face, front legs, sleeve, leash) on a pure-white 2000 x 2000 canvas,
a thin grey rule between them, no text. The sleeve is ~2x the size it had in the old
side-by-side whole-dog layout and still the only colour in the frame.

    BEFORE  ai/main-before-master-1.png (doodle) / main-before-large-1.png (golden): the leash
            pooled round the paws. Local working files (gitignored), one Gemini 2.1 edit each.
    AFTER   tools/notrip-amazon/in-use/main-in-use-master.jpg / -large-master.jpg (purple),
            recoloured here per colour. Standard only: sleeve 10% longer with its tip resting on
            the floor (sleeve_edit.lengthen, owner 2026-12-01); Large keeps its length (owner).
    Colour  median Lab of each colour's swatch render (build/swatch/<colour>.png, as
            recolour_main.py), except teal = the darker green G2 the owner picked 2026-12-01 and
            green = E3, between dark green and teal (owner 2026-12-02: the swatch green was "too bright").
            Only the sleeve is recoloured: recolour_main.py's orange "clip" band also caught warm
            fur and left dots of the sleeve colour in the fur of every MAIN it fed.
    Plain   black-plain = black with the clip name painted out (sleeve_edit.delabel), for the
            no-name Black listings; BKP keeps the example name. NO_NAME lists the colour listings
            that also show plain clips because Amazon's image check flagged their name.

Replaces the 2026-11-05/06 side-by-side layout, its tip_contact.py grounding and the
patches/ba-main-*-tails.png overlays (registered on that layout; the crop now cuts the backs).

    py -3 -I tools/notrip-v51/ba_main.py [standard|large ...]   -> build/ba-main-<size>-<colour>.png
    py -3 -I tools/notrip-v51/ba_main.py --install               -> the MAIN jpgs in src/.../amazon/
"""
import pathlib
import sys

import cv2
import numpy as np
from PIL import Image, ImageCms, ImageDraw
from scipy import ndimage
from skimage import color

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / 'tools' / 'notrip-amazon'))
import sleeve_edit as SE  # noqa: E402

S = 2000
INUSE = REPO / 'tools' / 'notrip-amazon' / 'in-use'
AMAZON = REPO / 'src' / 'assets' / 'img' / 'notrip-leash' / 'amazon'
COLOURS = 'black white grey red orange yellow green teal blue purple pink'.split()
CODES = 'BLK WHT GRY RED ORG YEL GRN TEL BLU PUR PNK'.split()
PURPLE = (175, 225)                      # PIL hue band of the masters' sleeve
G2 = np.array([37.0, -34.0, 1.0])        # teal target; partly outside sRGB, so it lands on
G2_RESULT = np.array([37.8, -29.4, 1.9])  # the approved sleeve median (#016555) - check against this
E3 = np.array([39.0, -36.0, 11.0])        # green target (owner pick 2026-12-02, of E1-E5);
E3_RESULT = np.array([39.2, -35.1, 11.2])  # lands on this sleeve median (#006A49)
RESULT = {'teal': (G2_RESULT, 'approved G2'), 'green': (E3_RESULT, 'approved E3')}

# Colour MAINs shown with plain clips (name painted out): Amazon search-suppressed KP-NT-L-GRN on
# 2026-12-02 (18027 / 100581, "main image has text, logo, graphic or watermark") an hour after the
# v6 MAINs went live; the moulded "BUDDY" is the only text in the frame.
NO_NAME = {('L', 'GRN')}

SIZES = {
    #            master                        before                     longer  crop
    'standard': ('main-in-use-master.jpg', 'main-before-master-1.png', True, dict(bottom=1745, x0=100)),
    'large': ('main-in-use-large-master.jpg', 'main-before-large-1.png', False, dict(bottom=1765, x0=40)),
}


def part_masks(rgb):
    """sleeve: the largest purple part (clips included); fringe: the low-chroma purple edge it
    leaves on the background; specks: small saturated purple dots away from it."""
    hsv = np.asarray(Image.fromarray(rgb).convert('HSV')).astype(int)
    H, Sat, V = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    band = (H >= PURPLE[0]) & (H <= PURPLE[1])
    core = ndimage.binary_opening(band & (Sat >= 60) & (V >= 40), iterations=2)
    lab_, n = ndimage.label(core)
    sizes = ndimage.sum(core, lab_, range(1, n + 1))
    sleeve = ndimage.binary_closing(lab_ == 1 + sizes.argmax(), iterations=3)
    fringe = (ndimage.binary_dilation(sleeve, iterations=6) & ~sleeve
              & (H >= 160) & (H <= 235) & (Sat >= 20))
    cand = band & (Sat >= 45) & (V >= 40) & ~ndimage.binary_dilation(sleeve, iterations=4)
    lab_, n = ndimage.label(cand)
    small = ndimage.sum(cand, lab_, range(1, n + 1)) <= 80 if n else np.array([], bool)
    specks = ndimage.binary_dilation(np.isin(lab_, 1 + np.flatnonzero(small)) & cand, iterations=1) & band & (Sat >= 25)
    return sleeve, fringe, specks


def clean_specks(rgb):
    specks = part_masks(rgb)[2]
    hole = (ndimage.binary_dilation(specks, iterations=2) * 255).astype(np.uint8)
    return cv2.inpaint(rgb[..., ::-1].copy(), hole, 4, cv2.INPAINT_TELEA)[..., ::-1]


def target(name):
    if name == 'teal':
        return G2
    if name == 'green':
        return E3
    import compose as C
    sw = Image.open(HERE / 'build' / 'swatch' / f'{name}.png').convert('RGB')
    m = ndimage.binary_erosion(np.asarray(C.cutout(sw)) > 200, iterations=6)
    return np.median(color.rgb2lab(np.asarray(sw).astype(float) / 255)[m], axis=0)


def recolour(rgb, tgt):
    """recolour_main.py's Lab shift (shading kept, lettering legible), on the sleeve + its fringe."""
    sleeve, fringe, _ = part_masks(rgb)
    base = rgb.astype(float) / 255
    L = color.rgb2lab(base)
    out = L.copy()
    src = np.median(L[sleeve], axis=0)
    gain = 0.9 if 25 < tgt[0] < 80 else 1.1
    part = sleeve | fringe
    out[part, 0] = np.clip(tgt[0] + (L[part, 0] - src[0]) * gain, 0, 100)
    resid = np.where(fringe[part], 0.0, 0.15)[:, None]
    out[part, 1:] = tgt[1:] + (L[part, 1:] - src[1:]) * resid
    new = np.clip(color.lab2rgb(out), 0, 1)
    a = np.maximum(ndimage.gaussian_filter(part.astype(float), 1.2), part)[..., None]
    res = ((base * (1 - a) + new * a) * 255).round().astype(np.uint8)
    return res, np.median(color.rgb2lab(res.astype(float) / 255)[sleeve], axis=0)


def whiten(im, lo=200, hi=246):
    """Edge-connected light background to exactly 255 without a contour: lo..hi is stretched
    to lo..255 (identity at lo, so soft floor shadows fade out). Seeded from the left, right
    and bottom edges only (the scenes crop the dog at the top)."""
    a = np.asarray(im).astype(np.float32)
    near = (a.min(2) >= lo) & ((a.max(2) - a.min(2)) < 14)
    lab_, _ = ndimage.label(near)
    seeds = np.unique(np.concatenate([lab_[:, 0], lab_[:, -1], lab_[-1]]))
    bg = np.isin(lab_, seeds[seeds > 0])
    lifted = np.clip(lo + (a - lo) * (255 - lo) / (hi - lo), 0, 255)
    return Image.fromarray(np.where(bg[..., None], lifted, a).round().astype(np.uint8))


def stack(after, before, bottom, x0):
    """BEFORE over AFTER, both cut to the same action-zone box (the two scenes share framing)."""
    m, gap = 60, 24
    pw, ph = S - 2 * m, (S - 2 * m - gap) // 2
    cw = 1800
    ch = round(cw * ph / pw)
    box = (x0, bottom - ch, x0 + cw, bottom)
    c = Image.new('RGB', (S, S), 'white')
    c.paste(before.crop(box).resize((pw, ph), Image.LANCZOS), (m, m))
    c.paste(after.crop(box).resize((pw, ph), Image.LANCZOS), (m, m + ph + gap))
    y = m + ph + gap // 2
    ImageDraw.Draw(c).line([(m, y), (S - m, y)], fill=(215, 215, 215), width=4)
    return c


def build(size):
    master_f, before_f, longer, crop = SIZES[size]
    master = clean_specks(np.asarray(Image.open(INUSE / master_f).convert('RGB')))
    if longer:
        master, tip = SE.lengthen(master, part_masks(master)[0])
        print(f'{size}: sleeve +10%, tip resting at {tuple(round(t) for t in tip)}')
    plain = SE.delabel(master, part_masks(master)[0], size)
    before = whiten(Image.open(HERE / 'ai' / before_f).convert('RGB').resize((S, S), Image.LANCZOS))
    sz = size[0].upper()
    extra = [name for code, name in zip(CODES, COLOURS) if (sz, code) in NO_NAME]
    jobs = [(name, master) for name in COLOURS] + [(f'{n}-plain', plain) for n in ['black', *extra]]
    for name, src in jobs:
        tgt = target(name.replace('-plain', ''))
        rgb, med = recolour(src, tgt)
        im = stack(whiten(Image.fromarray(rgb)), before, **crop)
        a = np.asarray(im)
        edge_ok = bool((np.concatenate([a[0], a[-1], a[:, 0], a[:, -1]]) == 255).all())
        im.save(HERE / 'build' / f'ba-main-{size}-{name}.png')
        ref, what = RESULT.get(name.replace('-plain', ''), (tgt, 'target'))
        print(f'  {name:11s} sleeve Lab {np.round(med, 1)}  dE76 {np.linalg.norm(med - ref):4.1f} vs {what}'
              f'  edges white {edge_ok}')


def main_files():
    """MAIN file -> build image. Mirrors compose.py main(): plain Black S/L and the parent take the
    no-name black, BKP the named one; Large White stays the white product shot (Amazon rejected
    its before/after as 'a different product', 2026-11-01), so compose.py owns that file."""
    files = {}
    for sz, size in (('S', 'standard'), ('L', 'large')):
        for code, name in zip(CODES, COLOURS):
            if (sz, code) == ('L', 'WHT'):
                continue
            plain = code == 'BLK' or (sz, code) in NO_NAME
            files[f'KP-NT-{sz}-{code}.MAIN.jpg'] = f'ba-main-{size}-{name}{"-plain" if plain else ""}.png'
        files[f'KP-NT-{sz}-BKP.MAIN.jpg'] = f'ba-main-{size}-black.png'
    files['KP-NT.MAIN.jpg'] = 'ba-main-large-black-plain.png'
    return files


def install():
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
    for dst, src in main_files().items():
        Image.open(HERE / 'build' / src).convert('RGB').save(
            AMAZON / dst, quality=90, optimize=True, progressive=True, icc_profile=srgb)
        print(f'{dst:24s} <- {src}')


if __name__ == '__main__':
    args = sys.argv[1:]
    if args == ['--install']:
        install()
    else:
        for size in args or list(SIZES):
            build(size)
