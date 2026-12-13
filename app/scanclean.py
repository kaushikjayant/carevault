"""Scan clean-up for photographed documents (OpenCV): find the page, straighten, remove shadows, brighten, trim margins.
Used on every uploaded image BEFORE the AI reads it; the cleaned image is what the app stores, shows and exports."""
import cv2
import numpy as np

MAX_OUT = 2000


def _line(pts):
    """Robust fit v = a*u + b with outlier trimming; pts Nx2 (u, v)."""
    if len(pts) < 8:
        return None
    pts = np.asarray(pts, float)
    use = pts
    for _ in range(5):
        a, b = np.polyfit(use[:, 0], use[:, 1], 1)
        res = np.abs(pts[:, 1] - (a * pts[:, 0] + b))
        lim = max(2.5, 3 * np.median(res))
        nxt = pts[res <= lim]
        if len(nxt) < 8 or len(nxt) == len(use):
            break
        use = nxt
    return float(a), float(b)


def _edges(mask, rows, from_end, run=25):
    h, w = mask.shape
    n_along, n_across = (h, w) if rows else (w, h)
    out = []
    for i in range(int(n_along * .12), int(n_along * .88), 3):
        line = mask[i, :] if rows else mask[:, i]
        idx = range(n_across - 1, -1, -1) if from_end else range(n_across)
        c = 0
        for j in idx:
            c = c + 1 if line[j] else 0
            if c >= run:
                pos = j + run - 1 if from_end else j - run + 1
                if 3 < pos < n_across - 4:
                    out.append((i, pos))
                break
    return out


def _cross(p1, p2, p3, p4):
    d = (p1[0] - p2[0]) * (p3[1] - p4[1]) - (p1[1] - p2[1]) * (p3[0] - p4[0])
    if abs(d) < 1e-9:
        return None
    a, c = p1[0] * p2[1] - p1[1] * p2[0], p3[0] * p4[1] - p3[1] * p4[0]
    return ((a * (p3[0] - p4[0]) - (p1[0] - p2[0]) * c) / d, (a * (p3[1] - p4[1]) - (p1[1] - p2[1]) * c) / d)


def find_page(img):
    """Corners [tl, tr, br, bl] in source pixels, or None when no reliable page edge exists."""
    h0, w0 = img.shape[:2]
    sc = 700 / max(h0, w0)
    g = cv2.GaussianBlur(cv2.cvtColor(cv2.resize(img, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY), (0, 0), 2)
    h, w = g.shape
    th = int(max(60, min(cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[0], 115)))
    m = (g > th).astype(np.uint8)
    L, R = _line(_edges(m, True, False)), _line(_edges(m, True, True))
    T, B = _line(_edges(m, False, False)), _line(_edges(m, False, True))
    if not any((L, R, T, B)):
        return None
    left = ((L[1], 0), (L[0] * (h - 1) + L[1], h - 1)) if L else ((0, 0), (0, h - 1))
    right = ((R[1], 0), (R[0] * (h - 1) + R[1], h - 1)) if R else ((w - 1, 0), (w - 1, h - 1))
    top = ((0, T[1]), (w - 1, T[0] * (w - 1) + T[1])) if T else ((0, 0), (w - 1, 0))
    bot = ((0, B[1]), (w - 1, B[0] * (w - 1) + B[1])) if B else ((0, h - 1), (w - 1, h - 1))
    q = [_cross(*top, *left), _cross(*top, *right), _cross(*bot, *right), _cross(*bot, *left)]
    if any(p is None or not np.isfinite(p).all() for p in q):
        return None
    q = np.array([(min(w - 1, max(0, x)), min(h - 1, max(0, y))) for x, y in q], "float32")
    ln = lambda a, b: float(np.hypot(*(a - b)))
    wt, wb, hl, hr = ln(q[0], q[1]), ln(q[3], q[2]), ln(q[0], q[3]), ln(q[1], q[2])
    area = cv2.contourArea(q)
    if area < .35 * w * h or area > .985 * w * h or min(wt, wb) / max(wt, wb) < .6 or min(hl, hr) / max(hl, hr) < .6:
        return None
    c = q.mean(0)
    return ((c + (q - c) * (1 - 2 * .012)) / sc).astype("float32")


def warp(img, q):
    d = lambda a, b: float(np.hypot(*(a - b)))
    W, H = int(max(d(q[0], q[1]), d(q[3], q[2]))), int(max(d(q[0], q[3]), d(q[1], q[2])))
    M = cv2.getPerspectiveTransform(q, np.array([[0, 0], [W, 0], [W, H], [0, H]], "float32"))
    return cv2.warpPerspective(img, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def deshadow(img):
    """Divide each channel by a local paper-colour estimate (removes window-blind shadows), keep colour."""
    h, w = img.shape[:2]
    sc = 400 / max(h, w)
    out = np.zeros_like(img)
    for i in range(3):
        ch = img[:, :, i]
        sm = cv2.resize(ch, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA)
        sm = cv2.morphologyEx(sm, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (11, 11)))
        sm = cv2.GaussianBlur(cv2.medianBlur(sm, 9), (0, 0), 1.5)
        bg = cv2.resize(sm, (w, h), interpolation=cv2.INTER_CUBIC)
        out[:, :, i] = cv2.divide(ch, bg, scale=250)
    return out


def brighten(img):
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    lo, hi = np.percentile(l, 1.0), np.percentile(l, 55)
    l = np.clip((l.astype("float32") - lo) * 255 / max(hi - lo, 1), 0, 255).astype("uint8")
    l = cv2.LUT(l, np.array([255 * (i / 255) ** 1.25 for i in range(256)], "uint8"))
    a, b = [(128 + (x.astype("float32") - 128) * .4).astype("uint8") for x in (a, b)]
    out = cv2.cvtColor(cv2.merge([l, a, b]), cv2.COLOR_LAB2BGR)
    return cv2.addWeighted(out, 1.5, cv2.GaussianBlur(out, (0, 0), 1.2), -.5, 0)


def deskew(img):
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    s = cv2.resize(g, None, fx=700 / max(g.shape), fy=700 / max(g.shape), interpolation=cv2.INTER_AREA)
    b = (s < 140).astype(np.float32)
    best, ang = -1.0, 0.0
    for a in np.arange(-8, 8.01, .25):
        M = cv2.getRotationMatrix2D((b.shape[1] / 2, b.shape[0] / 2), a, 1)
        v = float(np.var(cv2.warpAffine(b, M, (b.shape[1], b.shape[0])).sum(1)))
        if v > best:
            best, ang = v, float(a)
    if abs(ang) < .4:
        return img
    h, w = img.shape[:2]
    return cv2.warpAffine(img, cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1), (w, h), flags=cv2.INTER_CUBIC, borderValue=(255, 255, 255))


def trim(img):
    """Shave leftover dark strips, then crop to the content with a small white border (never removes real content)."""
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    h, w = g.shape
    t, b, l, r = 0, h, 0, w
    dark = lambda a: float(np.mean(a < 140))
    while t < h * .06 and dark(g[t:t + 1, l:r]) > .4: t += 1
    while h - b < h * .06 and dark(g[b - 1:b, l:r]) > .4: b -= 1
    while l < w * .06 and dark(g[t:b, l:l + 1]) > .4: l += 1
    while w - r < w * .06 and dark(g[t:b, r - 1:r]) > .4: r -= 1
    ys, xs = np.where(g[t:b, l:r] < 175)
    if not len(xs):
        return img
    pad = int(max(w, h) * .02)
    x0, x1, y0, y1 = max(l, l + xs.min() - pad), min(r, l + xs.max() + pad), max(t, t + ys.min() - pad), min(b, t + ys.max() + pad)
    if (x1 - x0) * (y1 - y0) < .5 * w * h:
        return img
    return img[y0:y1, x0:x1]


def looks_like_film(img):
    """X-ray film: mostly very dark and almost no bright, colourless (paper-like) area. A page photographed on a dark desk has a large paper area."""
    small = cv2.resize(img, (200, 200))
    g, hsv = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    paper = float(np.mean((g > 150) & (hsv[:, :, 1] < 60)))
    return float(np.mean(g < 70)) > .38 and paper < .25


def clean(data: bytes, film=None):
    """bytes (any image) -> (jpeg bytes, report dict). Never raises on odd images: falls back to a plain resize."""
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Could not decode the image")
    steps = []
    film = looks_like_film(img) if film is None else film
    q = None if film else find_page(img)
    if q is not None:
        img = warp(img, q)
        steps.append("straightened and cropped to the page")
    else:
        steps.append("kept full frame" if film else "page fills the frame - not warped")
    if film:
        lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB)
        lab[:, :, 0] = cv2.createCLAHE(1.5, (4, 4)).apply(lab[:, :, 0])
        img = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
        steps.append("contrast balanced")
    else:
        img = trim(deskew(brighten(deshadow(img))))
        steps.append("shadows removed, brightened, deskewed, margins trimmed")
    h, w = img.shape[:2]
    if max(h, w) > MAX_OUT:
        k = MAX_OUT / max(h, w)
        img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 90])
    return buf.tobytes(), {"steps": steps, "film": bool(film), "w": img.shape[1], "h": img.shape[0]}
