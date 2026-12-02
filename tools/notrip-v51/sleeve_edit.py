"""Geometry edits on the in-use MAIN masters (local, no image API). Used by ba_main.py.

lengthen()  Standard only (owner 2026-12-01): the sleeve 10% longer with its tip standing on the
            floor. The upper clip stays where it hangs from the collar; only the plain channel
            between the clips is stretched, so clips and lettering keep their shape; the lower
            clip + tip cup + the leash end inside it move rigidly along the sleeve axis; the free
            leash is re-aimed (affine, stays straight) from the new cup to where it leaves the
            frame. The longer sleeve reaches the floor shadow the AI scene drew ~70 px below the
            old tip, and a tight contact shadow goes under the rim.
delabel()   The moulded "BUDDY" painted out of every clip, for the plain (no-name) Black MAINs.

Both work in the sleeve's own frame (axis from the sleeve mask), so they hold for every colour
cut from the same master. The constants below were measured on main-in-use-master.jpg and
main-in-use-large-master.jpg; a new master needs them re-measured.
"""
import cv2
import numpy as np
from scipy import ndimage
from skimage import color

# Standard: plain channel between the clips, along the axis from the sleeve centre (width profile)
CHANNEL = (-200.0, 135.0)

# Clip text boxes in the rotated frame (x along the axis, y across), from the sleeve centre.
# Standard = the LENGTHENED master's frame.
TEXT = {
    'standard': [(-388, -293, -47, -8), (207, 313, -51, -9)],
    'large': [(-345, -294, -68, 2), (-50, -1, -68, 4), (270, 319, -68, 2)],
}


def frame(mask):
    """Centre, axis (pointing down the sleeve) and normal of a sleeve mask."""
    ys, xs = np.nonzero(mask)
    pts = np.c_[xs, ys].astype(float)
    c = pts.mean(0)
    ax = np.linalg.svd(pts - c, full_matrices=False)[2][0]
    ax = ax if ax[1] > 0 else -ax
    return c, ax, np.array([-ax[1], ax[0]])


def lengthen(rgb, sleeve, extra=0.10):
    """See the module docstring. sleeve = the master's sleeve mask (largest coloured part)."""
    Hh, Ww = rgb.shape[:2]
    c, ax, nrm = frame(sleeve)
    YY, XX = np.mgrid[0:Hh, 0:Ww]
    U = (XX - c[0]) * ax[0] + (YY - c[1]) * ax[1]
    V = (XX - c[0]) * nrm[0] + (YY - c[1]) * nrm[1]

    # exact silhouette, slice by slice along the axis (takes in the leash seen in the channel)
    ut, vt = U[sleeve], V[sleeve]
    u0, u1 = int(np.floor(ut.min())), int(np.ceil(ut.max()))
    vmin = np.full(u1 - u0 + 1, np.inf)
    vmax = np.full(u1 - u0 + 1, -np.inf)
    ui = np.round(ut).astype(int) - u0
    np.minimum.at(vmin, ui, vt)
    np.maximum.at(vmax, ui, vt)
    Ui = np.clip(np.round(U).astype(int) - u0, 0, u1 - u0)
    sil = (U >= u0) & (U <= u1) & (V >= vmin[Ui] - 1) & (V <= vmax[Ui] + 1)

    D = extra * (u1 - u0)
    UA, UB = CHANNEL
    k = (UB - UA + D) / (UB - UA)

    # the free leash: grey, not white, right of the dog, above the floor, reaching the top edge
    grey = ((rgb.min(2) < 228) & ((rgb.max(2).astype(int) - rgb.min(2)) < 30)
            & ~ndimage.binary_dilation(sil, iterations=2) & (XX > 1250) & (YY < 1600))
    lab_, _ = ndimage.label(grey)
    top_ids = list(set(np.unique(lab_[0, 1500:])) - {0})
    leash = np.isin(lab_, top_ids)
    leash = (ndimage.binary_dilation(leash, iterations=3) & (rgb.min(2) < 252)) | ndimage.binary_dilation(leash, iterations=1)
    y_b = float(np.percentile(np.nonzero(leash)[0], 99.5))    # where the leash meets the cup

    A = np.eye(2) + (k - 1) * np.outer(ax, ax)
    PA = c + UA * ax
    M_body = np.c_[A, PA - A @ PA]
    M_low = np.array([[1, 0, D * ax[0]], [0, 1, D * ax[1]]])
    M_leash = np.array([[1, D * ax[0] / y_b, 0], [0, 1 + D * ax[1] / y_b, 0]])
    ident = np.array([[1, 0, 0], [0, 1, 0]], float)

    def warp(img, M, interp=cv2.INTER_CUBIC):
        return cv2.warpAffine(img, M, (Ww, Hh), flags=interp, borderMode=cv2.BORDER_REPLICATE)

    hole = ndimage.binary_dilation(sil | leash, iterations=5).astype(np.uint8) * 255
    out = cv2.inpaint(rgb[..., ::-1].copy(), hole, 7, cv2.INPAINT_TELEA)[..., ::-1].astype(np.float32)

    # contact shadow under the new rim (from the real coloured pixels, not the filled silhouette)
    low = warp((sleeve & (U >= UB)).astype(np.float32), M_low, cv2.INTER_LINEAR) > 0.5
    ty, tx = np.nonzero(low)
    tip = (float(tx[ty.argmax()]), float(ty.max()))
    core = np.zeros((Hh, Ww), np.float32)
    cv2.ellipse(core, (int(tip[0] + 2), int(tip[1] - 1)), (34, 6), 0, 0, 360, 0.55, -1)
    pool = np.zeros((Hh, Ww), np.float32)
    cv2.ellipse(pool, (int(tip[0] - 10), int(tip[1] + 10)), (120, 24), 0, 0, 360, 0.16, -1)
    shade = cv2.GaussianBlur(core, (0, 0), 3) + cv2.GaussianBlur(pool, (0, 0), 16)
    out *= (1 - np.clip(shade, 0, 0.6))[..., None]

    src = rgb.astype(np.float32)
    for M, m in ((M_leash, leash), (M_body, sil & (U > UA - 2) & (U < UB + 2)),
                 (ident, sil & (U <= UA)), (M_low, sil & (U >= UB))):
        a = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 0.8)
        a = np.clip(warp(a, M, cv2.INTER_LINEAR), 0, 1)[..., None]
        out = out * (1 - a) + warp(src, M) * a
    return np.clip(out, 0, 255).round().astype(np.uint8), tip


def _plane(patch, ring):
    """Plane per channel fitted on the border ring, refitted without outliers (a ring that
    brushes a clip edge would tilt it). A plane cannot overshoot in the middle."""
    h, w = patch.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w]
    B = np.stack([np.ones((h, w)), xx / w, yy / h], -1)
    out = np.empty_like(patch)
    for ch in range(patch.shape[2]):
        keep = ring.copy()
        for _ in range(3):
            coef, *_ = np.linalg.lstsq(B[keep], patch[..., ch][keep], rcond=None)
            res = patch[..., ch] - B @ coef
            mad = np.median(np.abs(res[keep])) + 1e-6
            keep = ring & (np.abs(res) < 2.5 * 1.4826 * mad + 0.5)
        out[..., ch] = B @ coef
    return out


def delabel(rgb, sleeve, size):
    """Paint the moulded name out of every clip: rotate the sleeve horizontal, replace each text
    box by the face shading fitted from its border, feather, rotate back."""
    Hh, Ww = rgb.shape[:2]
    c, ax, _ = frame(sleeve)
    M = cv2.getRotationMatrix2D((float(c[0]), float(c[1])), float(np.degrees(np.arctan2(ax[1], ax[0]))), 1.0)
    rot = cv2.warpAffine(rgb, M, (Ww, Hh), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    lab = color.rgb2lab(rot.astype(float) / 255)
    mask = np.zeros((Hh, Ww), np.float32)
    for x0, x1, y0, y1 in TEXT[size]:
        X0, X1 = int(round(c[0] + x0)), int(round(c[0] + x1))
        Y0, Y1 = int(round(c[1] + y0)), int(round(c[1] + y1))
        patch = lab[Y0:Y1, X0:X1]
        ring = np.zeros(patch.shape[:2], bool)
        ring[:3], ring[-3:], ring[:, :3], ring[:, -3:] = True, True, True, True
        lab[Y0:Y1, X0:X1] = _plane(patch, ring)
        mask[Y0:Y1, X0:X1] = 1
    fixed = (np.clip(color.lab2rgb(lab), 0, 1) * 255).astype(np.float32)
    Minv = cv2.invertAffineTransform(M)
    back = cv2.warpAffine(fixed, Minv, (Ww, Hh), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    m = cv2.warpAffine(cv2.GaussianBlur(mask, (0, 0), 1.0), Minv, (Ww, Hh), flags=cv2.INTER_LINEAR)[..., None]
    out = rgb.astype(np.float32) * (1 - m) + back * m
    return np.clip(out, 0, 255).round().astype(np.uint8)
