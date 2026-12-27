"""Three measurements of one page: picture match, weakest area, colliding words."""
import html
import re
import subprocess

import numpy as np
from PIL import Image, ImageFilter

WORD = re.compile(r'<word xMin="([\d.-]+)" yMin="([\d.-]+)" xMax="([\d.-]+)" yMax="([\d.-]+)">(.*?)</word>')


def ink(im, size):
    im = im.convert("L").resize(size, Image.LANCZOS).filter(ImageFilter.GaussianBlur(1.1))
    return 255 - np.asarray(im).astype(float)


def likeness(a, b):
    a, b = a - a.mean(), b - b.mean()
    return float((a * b).sum() / max(1e-9, np.sqrt((a * a).sum() * (b * b).sum())))


def picture_match(key, page, nx=3, ny=4):
    """Whole-page score plus the weakest of 12 areas, after a small margin search."""
    k, best, fit = ink(key, key.size), -2.0, None
    for m in (0, .01, .02, .03, .04, .05):
        dx, dy = int(page.width * m), int(page.height * m)
        c = Image.new("RGB", (page.width + 2 * dx, page.height + 2 * dy), "white")
        c.paste(page, (dx, dy))
        p = ink(c, key.size)
        s = likeness(k, p)
        if s > best:
            best, fit = s, p
    h, w = k.shape
    areas = []
    for y in range(ny):
        for x in range(nx):
            box = np.s_[y * h // ny:(y + 1) * h // ny, x * w // nx:(x + 1) * w // nx]
            if max(k[box].std(), fit[box].std()) >= 8:  # skip blank areas
                areas.append(likeness(k[box], fit[box]))
    dark = float((np.asarray(key.convert("L")) < 200).mean() * 100)
    return {"score": round(best, 3), "weakest_area": round(min(areas), 3) if areas else None,
            "picture_dark_pct": round(dark, 1)}


def words(pdf, page):
    out = subprocess.run(["pdftotext", "-bbox", "-f", str(page), "-l", str(page), str(pdf), "-"],
                         capture_output=True, text=True, check=True).stdout
    return [(*map(float, m.groups()[:4]), html.unescape(m.group(5))) for m in WORD.finditer(out)]


def collisions(pdf, page):
    """Words more than 20% covered by another word. Returns (count, total, boxes)."""
    w = [(a, b + (d - b) * .2, c, d - (d - b) * .2) for a, b, c, d, _ in words(pdf, page) if c > a and d > b]
    hits = []
    for i, (a, b, c, d) in enumerate(w):
        for j, (e, f, g, h) in enumerate(w):
            ix, iy = min(c, g) - max(a, e), min(d, h) - max(b, f)
            if i != j and ix > 0 and iy > 0 and ix * iy > .2 * (c - a) * (d - b):
                hits.append((round(a), round(b), round(c), round(d)))
                break
    return len(hits), len(w), hits
