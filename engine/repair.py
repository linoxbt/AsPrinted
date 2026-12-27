"""Two repairs: put linked stories back across their boxes, and fit missing fonts."""
import copy
import re
import subprocess

from lxml import etree

from .checks import words
from .render import soffice

NS = {"draw": "urn:oasis:names:tc:opendocument:xmlns:drawing:1.0",
      "svg": "urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0",
      "style": "urn:oasis:names:tc:opendocument:xmlns:style:1.0",
      "fo": "urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"}
PT = 72 / 2.54
WIDTHS = range(60, 131)
BODY = {"sans": "Liberation Sans", "serif": "Liberation Serif", "narrow": "Liberation Sans Narrow"}


def q(name):
    prefix, tag = name.split(":")
    return f"{{{NS[prefix]}}}{tag}"


def cm(v):
    return float(v[:-2]) if v and v.endswith("cm") else 0.0


def text_of(el):
    return " ".join("".join(el.itertext()).split())


# ---- fonts -----------------------------------------------------------------------------------

def installed_fonts():
    out = subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True, check=True).stdout
    return {name.strip() for line in out.splitlines() for name in line.split(",") if name.strip()}


def missing_fonts(xml):
    used = set(re.findall(r'style:font-name="([^"]+)"', xml))
    return sorted(used - installed_fonts())


def first_guess(face):
    if re.search(r"cond|narrow|compress", face, re.I):
        return [BODY["narrow"], 90]
    if re.search(r"sylfaen|garamond|georgia|times|roman|serif|bookman|century|palatino|cambria|elephant", face, re.I):
        return [BODY["serif"], 100]
    return [BODY["sans"], 95]


def valid_plan(plan, missing, allowed):
    """The model proposes plans. Anything outside this list is thrown away."""
    fonts = plan.get("fonts") if isinstance(plan, dict) else None
    if not isinstance(fonts, dict) or not fonts:
        return None
    clean = {}
    for face, pick in fonts.items():
        if face not in missing or not isinstance(pick, (list, tuple)) or len(pick) != 2:
            return None
        family, width = pick
        if family not in allowed or not isinstance(width, int) or width not in WIDTHS:
            return None
        clean[face] = [family, width]
    return clean


def apply_fonts(xml, fonts):
    for face, (family, width) in fonts.items():
        xml = re.sub(r'(<style:font-face style:name="%s" svg:font-family=")[^"]*(")' % re.escape(face),
                     lambda m, f=family: f"{m.group(1)}&apos;{f}&apos;{m.group(2)}", xml)
        if width != 100:
            xml = xml.replace(f'style:font-name="{face}"',
                              f'style:font-name="{face}" style:text-scale="{width}%"')
    return xml


# ---- linked stories --------------------------------------------------------------------------

def box_of(frame, styles):
    """The box as Publisher drew it. LibreOffice stretches svg:height to fit repeated text."""
    g, h = styles.get(frame.get(q("draw:style-name"))), cm(frame.get(q("svg:height")))
    if g is not None and g.get(q("fo:min-height")):
        h = cm(g.get(q("fo:min-height"))) + cm(g.get(q("fo:padding-top"))) + cm(g.get(q("fo:padding-bottom")))
    return cm(frame.get(q("svg:x"))), cm(frame.get(q("svg:y"))), cm(frame.get(q("svg:width"))), h


def picture_shapes(page, styles):
    """Bitmap-filled shapes: LibreOffice imports Publisher pictures this way."""
    out = []
    for tag in ("draw:polygon", "draw:rect", "draw:custom-shape", "draw:path", "draw:frame"):
        for el in page.iter(q(tag)):
            g = styles.get(el.get(q("draw:style-name")))
            filled = g is not None and g.get(q("draw:fill")) == "bitmap"
            if filled or (tag == "draw:frame" and el.find(q("draw:image")) is not None):
                out.append((el, tuple(cm(el.get(q(f"svg:{k}"))) for k in ("x", "y", "width", "height"))))
    return out


def free_strips(box, obstacles, min_height=.9, gap=.1):
    """The parts of a text box that no picture, headline or caption covers."""
    x, y, w, h = box
    blocked = []
    for ox, oy, ow, oh in obstacles:
        across, down = min(x + w, ox + ow) - max(x, ox), min(y + h, oy + oh) - max(y, oy)
        if across > .15 * w and .1 < down < .9 * h:
            blocked.append((oy - gap, oy + oh + gap))
    strips, top = [], y
    for a, b in sorted(blocked):
        if a - top >= min_height:
            strips.append((x, top, w, a - top))
        top = max(top, b)
    if y + h - top >= min_height:
        strips.append((x, top, w, y + h - top))
    return strips or [box]


def find_chains(page, styles, min_chars=60):
    """Boxes on one page holding the same long text, where the text outgrows the first box."""
    same = {}
    for f in page.iter(q("draw:frame")):
        t = f.find(q("draw:text-box"))
        if t is not None and len(text_of(t)) >= min_chars:
            same.setdefault(text_of(t), []).append(f)
    chains = []
    for group in same.values():
        if len(group) < 2:
            continue
        group.sort(key=lambda f: (round(box_of(f, styles)[1] / 2), box_of(f, styles)[0]))
        if cm(group[0].get(q("svg:height"))) > box_of(group[0], styles)[3] * 1.15:
            chains.append(group)
    return chains


def keep_words(text_box, start, end):
    n = 0

    def cut(s):
        nonlocal n
        out = []
        for part in re.findall(r"\s+|\S+", s or ""):
            if part.strip():
                if start <= n < end:
                    out.append(part)
                n += 1
            elif start < n < end or out:
                out.append(part)
        return "".join(out)

    def walk(el):
        el.text = cut(el.text)
        for child in el:
            walk(child)
            child.tail = cut(child.tail)

    for para in list(text_box):
        before = n
        walk(para)
        para.tail = None
        if not text_of(para) and (n > before or not start <= n < end):
            text_box.remove(para)


def covered_words(fodg, pdf, page_number):
    """Words whose centre sits inside a picture drawn later than the text, so it hides them."""
    root = etree.parse(str(fodg)).getroot()
    styles = {s.get(q("style:name")): s.find(q("style:graphic-properties")) for s in root.iter(q("style:style"))}
    page = list(root.iter(q("draw:page")))[page_number - 1]
    order = {el: n for n, el in enumerate(page.iter())}
    pictures = [(order[el], [v * PT for v in box]) for el, box in picture_shapes(page, styles)]
    texts = [(order[f], [v * PT for v in box_of(f, styles)], set(text_of(f).split()))
             for f in page.iter(q("draw:frame")) if f.find(q("draw:text-box")) is not None]

    def inside(px, py, box, slack=0):
        x, y, w, h = box
        return x - slack <= px <= x + w + slack and y - slack <= py <= y + h + slack

    count = 0
    for x0, y0, x1, y1, word in words(pdf, page_number):
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        homes = [n for n, box, vocab in texts if word in vocab and inside(cx, cy, box, 6)]
        if homes and any(n > max(homes) and inside(cx, cy, box) for n, box in pictures):
            count += 1
    return count


def split_stories(src, dst, around_pictures=True):
    """Fill box one, then box two, and so on, stepping over pictures. Returns a log."""
    tree = etree.parse(str(src))
    root = tree.getroot()
    styles = {s.get(q("style:name")): s.find(q("style:graphic-properties")) for s in root.iter(q("style:style"))}
    jobs = []
    for number, page in enumerate(root.iter(q("draw:page")), 1):
        pictures = [box for _, box in picture_shapes(page, styles)]
        for chain in find_chains(page, styles):
            others = [box_of(f, styles) for f in page.iter(q("draw:frame"))
                      if f not in chain and f.find(q("draw:text-box")) is not None and text_of(f)]
            frames, boxes = [], []
            for f in chain:
                strips = free_strips(box_of(f, styles), pictures + others) if around_pictures else [box_of(f, styles)]
                for n, strip in enumerate(strips):
                    piece = f if n == 0 else copy.deepcopy(f)
                    if n:
                        frames[-1].addnext(piece)
                    frames.append(piece)
                    boxes.append(strip)
            whole = [copy.deepcopy(f.find(q("draw:text-box"))) for f in frames]
            jobs.append({"page": number, "frames": frames, "boxes": boxes, "whole": whole, "at": 0,
                         "total": len(text_of(whole[0]).split()), "placed": []})
    if not jobs:
        return []

    def show(job, k, start, end):
        new = copy.deepcopy(job["whole"][k])
        keep_words(new, start, end)
        frame = job["frames"][k]
        frame.replace(frame.find(q("draw:text-box")), new)
        for side, value in zip(("y", "height"), (job["boxes"][k][1], job["boxes"][k][3])):
            frame.set(q(f"svg:{side}"), f"{value:.3f}cm")

    for k in range(max(len(j["frames"]) for j in jobs)):
        for j in jobs:
            for later in range(k, len(j["frames"])):
                show(j, later, j["at"] if later == k else j["total"], j["total"])
        tree.write(str(dst), encoding="utf-8", xml_declaration=True)
        pdf = soffice(dst, "pdf", dst.parent)
        for j in jobs:
            if k >= len(j["frames"]):
                continue
            left = text_of(j["whole"][k]).split()[j["at"]:]
            if k == len(j["frames"]) - 1:
                j["placed"].append(len(left))
                continue
            x, y, w, h = (v * PT for v in j["boxes"][k])
            column = sorted((z for z in words(pdf, j["page"]) if x - 3 <= z[0] and z[2] <= x + w + 6 and z[1] >= y - 3),
                            key=lambda z: (round(z[1]), z[0]))
            fit = i = 0
            for word in left:
                while i < len(column) and column[i][4] != word:
                    i += 1
                if i >= len(column) or column[i][3] > y + h + 1.5:
                    break
                fit, i = fit + 1, i + 1
            show(j, k, j["at"], j["at"] + fit)
            j["at"] += fit
            j["placed"].append(fit)
    tree.write(str(dst), encoding="utf-8", xml_declaration=True)
    return [{"page": j["page"], "words": j["total"], "placed": j["placed"]} for j in jobs]
