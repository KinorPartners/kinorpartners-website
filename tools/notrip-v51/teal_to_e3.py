"""Recolour the website's Teal CAD pictures from #159C93 to E3, the dark green (owner 2026-12-02: the two
green filaments are a light green, "Green", and a dark green, "Teal"; there is no teal filament).

The pictures are renders of one base colour under the renderer's light, so in linear RGB each teal
pixel is base x shading. A per-channel gain therefore swaps the base colour and keeps every shade. The
gain is fitted so the Standard hero's sleeve median lands on E3 (ba_main.E3_RESULT, #006A49), the
sleeve median of the Teal Amazon MAINs, then applied to the teal pixels only (hue band, feathered by
saturation so anti-aliased edges blend). Used instead of a re-render because geometry.py needs
manifold3d, which this machine's Application Control policy blocks; render_all.py's Teal is updated
to the gain-mapped base so a later full re-render agrees.

    py -3 -I tools/notrip-v51/teal_to_e3.py site     -> the page pictures in SITE (done 2026-12-02, #34)
    py -3 -I tools/notrip-v51/teal_to_e3.py amazon   -> the Amazon gallery tiles in AMAZON

Run each set ONCE: the files are rewritten in place, and E3 still falls inside teal_alpha's HSV hue
band, so a second pass would shift the green again. Check by Lab hue instead (#159C93 ~190 deg, E3 ~162).
GAIN is fixed (fitted on the #159C93 Standard hero before #34), so every set gets the same colour.
"""
import pathlib
import sys

import numpy as np
from PIL import Image, ImageCms
from scipy import ndimage
from skimage import color

HERE = pathlib.Path(__file__).resolve().parent
IMG = HERE.parents[1] / 'src' / 'assets' / 'img' / 'notrip-leash'
E3_RESULT = np.array([39.2, -35.1, 11.2])
OLD_BASE = '#159C93'
# linear-RGB gain #159C93 renders -> E3, fitted on hero-standard-teal.jpg as of 17fc770 (sleeve median
# Lab 46.5/-27.9/-4.2 -> 39.2/-35.1/11.2). Red is 0: E3 (#006A49) has no red.
GAIN = np.array([0.0, 0.72832419, 0.37895591])
SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
SITE = {    # file -> save options (as render_all.py / the benefit tiles were written)
    'hero-standard-teal.jpg': dict(quality=80, optimize=True, progressive=True),
    'hero-large-teal.jpg': dict(quality=80, optimize=True, progressive=True),
    'clip-top/teal.webp': dict(quality=82, method=6),
    'benefits/designs-S.webp': dict(quality=82, method=6),
    'benefits/designs-L.webp': dict(quality=82, method=6),
}
AMAZON = {  # the 1,000+ combos tiles (live PT05 on every personalised listing) + the 11-colours sheet
    f'amazon/{f}': dict(quality=90, optimize=True, progressive=True, icc_profile=SRGB)
    for f in ('KP-NT-CUSTOM-S.PT05.jpg', 'KP-NT-CUSTOM-L.PT05.jpg', 'KP-NT-CUSTOM.PT08.jpg')
}
# Not teal, despite a few hundred hue-band pixels: sunlit grass / blue-plastic edges in the photo tiles
# KP-NT.PT03, KP-NT-CUSTOM.PT03 and .PT07 (checked 2026-12-02). Leave them alone.


def lin(srgb):
    return np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)


def enc(linear):
    linear = np.clip(linear, 0, 1)
    return np.where(linear <= 0.0031308, linear * 12.92, 1.055 * linear ** (1 / 2.4) - 0.055)


def hexrgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255


def teal_alpha(rgb):
    """1 on the teal part, fading to 0 over its anti-aliased edge; nothing else in the frame."""
    hsv = np.asarray(Image.fromarray(rgb).convert('HSV')).astype(float)
    Hh, S, V = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    ref = np.asarray(Image.fromarray(np.uint8([[hexrgb(OLD_BASE) * 255]])).convert('HSV'))[0, 0, 0]
    band = np.abs(Hh - ref) <= 14
    core = ndimage.binary_opening(band & (S >= 70) & (V >= 25), iterations=1)
    near = ndimage.binary_dilation(core, iterations=3)
    a = np.where(core, 1.0, np.where(near & band, np.clip((S - 10) / 60, 0, 1), 0.0))
    return a, core


def recolour(rgb):
    """The image with its #159C93 teal swapped for E3 (GAIN), plus the teal core mask."""
    a, core = teal_alpha(rgb)
    x = rgb / 255.0
    new = enc(lin(x) * GAIN)
    return ((x * (1 - a[..., None]) + new * a[..., None]) * 255).round().astype(np.uint8), core


def main(which):
    files = {'site': SITE, 'amazon': AMAZON}[which]
    base = enc(lin(hexrgb(OLD_BASE)) * GAIN)
    print('gain', np.round(GAIN, 3), '-> render base #%02X%02X%02X' % tuple((base * 255).round().astype(int)))
    for f, opts in files.items():
        p = IMG / f
        out, core = recolour(np.asarray(Image.open(p).convert('RGB')))
        Image.fromarray(out).save(p, **opts)
        m = ndimage.binary_erosion(core, iterations=2)
        med = np.median(color.rgb2lab(out / 255.0)[m], axis=0) if m.any() else np.full(3, np.nan)
        print(f'{f:34s} teal px {core.mean() * 100:5.2f}%  new median Lab {np.round(med, 1)}')


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else 'site')
