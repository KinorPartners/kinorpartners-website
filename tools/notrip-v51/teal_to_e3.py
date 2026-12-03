"""Recolour the website's Teal CAD pictures from #159C93 to E3, the dark green (owner 2026-12-02: the two
green filaments are a light green, "Green", and a dark green, "Teal"; there is no teal filament).

The pictures are renders of one base colour under the renderer's light, so in linear RGB each teal
pixel is base x shading. A per-channel gain therefore swaps the base colour and keeps every shade. The
gain is fitted so the Standard hero's sleeve median lands on E3 (ba_main.E3_RESULT, #006A49), the
sleeve median of the Teal Amazon MAINs, then applied to the teal pixels only (hue band, feathered by
saturation so anti-aliased edges blend). Used instead of a re-render because geometry.py needs
manifold3d, which this machine's Application Control policy blocks; render_all.py's Teal is updated
to the gain-mapped base so a later full re-render agrees.

    py -3 -I tools/notrip-v51/teal_to_e3.py   -> rewrites the files in FILES in place
"""
import pathlib

import numpy as np
from PIL import Image
from scipy import ndimage
from skimage import color

HERE = pathlib.Path(__file__).resolve().parent
IMG = HERE.parents[1] / 'src' / 'assets' / 'img' / 'notrip-leash'
E3_RESULT = np.array([39.2, -35.1, 11.2])
OLD_BASE = '#159C93'
FILES = {   # file -> save options (as render_all.py / the benefit tiles were written)
    'hero-standard-teal.jpg': dict(quality=80, optimize=True, progressive=True),
    'hero-large-teal.jpg': dict(quality=80, optimize=True, progressive=True),
    'clip-top/teal.webp': dict(quality=82, method=6),
    'benefits/designs-S.webp': dict(quality=82, method=6),
    'benefits/designs-L.webp': dict(quality=82, method=6),
}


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


def gain():
    rgb = np.asarray(Image.open(IMG / 'hero-standard-teal.jpg').convert('RGB'))
    _, core = teal_alpha(rgb)
    old_med = np.median(color.rgb2lab(rgb / 255.0)[ndimage.binary_erosion(core, iterations=2)], axis=0)
    g = lin(color.lab2rgb(E3_RESULT[None, None])[0, 0]) / lin(color.lab2rgb(old_med[None, None])[0, 0])
    return g, old_med


def main():
    g, old_med = gain()
    new_base = enc(lin(hexrgb(OLD_BASE)) * g)
    print('hero teal median', np.round(old_med, 1), '-> gain', np.round(g, 3),
          '-> render base #%02X%02X%02X' % tuple((new_base * 255).round().astype(int)))
    for f, opts in FILES.items():
        p = IMG / f
        rgb = np.asarray(Image.open(p).convert('RGB'))
        a, core = teal_alpha(rgb)
        x = rgb / 255.0
        new = enc(lin(x) * g)
        out = ((x * (1 - a[..., None]) + new * a[..., None]) * 255).round().astype(np.uint8)
        Image.fromarray(out).save(p, **opts)
        m = ndimage.binary_erosion(core, iterations=2)
        med = np.median(color.rgb2lab(out / 255.0)[m], axis=0) if m.any() else np.full(3, np.nan)
        print(f'{f:26s} teal px {core.mean() * 100:5.1f}%  new median Lab {np.round(med, 1)}')


if __name__ == '__main__':
    main()
