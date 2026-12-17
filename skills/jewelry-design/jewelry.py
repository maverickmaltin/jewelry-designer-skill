#!/usr/bin/env python3
"""The jewelry designer tool. Rings, wedding bands, signet rings, pendants, bangles and cuffs become real
3D models at the exact size: STL files a jeweler can work from, or you can 3D print to try on. Plus
pictures of them, a page that puts them on a photo of your hand, the fair price and the order for the
jeweler.

Plain Python 3.9 or newer, nothing to install. Run it with -h for the commands."""

import argparse
import base64
import html
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import urllib.parse
import zlib
from array import array

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.abspath(os.path.expanduser(
    os.environ.get("JEWELRY_HOME") or os.path.join("~", ".claude", "jewelry-designer")))
TAU = 2 * math.pi


def die(msg, code=1):
    sys.stderr.write(msg.rstrip() + "\n")
    sys.exit(code)


def row(label, text=""):
    return "%-15s %s" % (label, text) if text != "" else label


def tilde(p):
    home = os.path.expanduser("~")
    return "~" + p[len(home):] if p.startswith(home + os.sep) else p


def open_line(path):
    return row("OPEN IT", 'open "%s"   (Windows: start "" "%s")' % (path, path))


def num(x, d=2):
    s = ("%." + str(d) + "f") % x
    return s.rstrip("0").rstrip(".") if "." in s else s


def slug(text, n=40):
    s = re.sub(r"[^a-z0-9]+", "-", str(text).lower().replace("'", "")).strip("-")
    if len(s) > n:
        s = s[:n].rsplit("-", 1)[0]
    return s or "design"


# ---------------------------------------------------------------- sizes

UK_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
US_WORDS = r"(?:us|usa|u\.s\.|ca|canada|american)"


def uk_label(circ):
    k = round((circ - 37.5) / 1.25 * 2) / 2.0
    k = max(0.0, k)
    whole = int(k)
    letter = UK_LETTERS[whole] if whole < 26 else "Z+%d" % (whole - 25)
    return letter + ("½" if k - whole else "")


def ring_inside(text):
    """The inside diameter (mm) from a ring size the way people say it: US 7, 7.5, UK N, N½, EU 54, IT 14,
    DE 17.3, 17.3mm (across the inside), 54mm round. Returns (mm, how it was read)."""
    raw = str(text).strip()
    t = raw.lower().replace("½", ".5").replace(" 1/2", ".5").replace("1/2", ".5").replace(",", ".")
    t = re.sub(r"\bsize\b", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    m = (re.match(r"^(\d+(?:\.\d+)?) ?mm ?(?:round|circ\w*|around|inside circ\w*)$", t) or
         re.match(r"^(?:circ\w*|circumference) ?(\d+(?:\.\d+)?) ?(?:mm)?$", t) or
         re.match(r"^(?:eu|eur|europe|european|iso|fr|france|french) ?(\d+(?:\.\d+)?)$", t))
    if m:
        c = float(m.group(1))
        return c / math.pi, "EU %s (%s mm round the inside)" % (num(c, 1), num(c, 1))
    m = (re.match(r"^(\d+(?:\.\d+)?) ?mm(?: (?:across|diameter|wide|inside|inner))*$", t) or
         re.match(r"^(?:de|germany|german|diameter|d) ?(\d+(?:\.\d+)?) ?(?:mm)?$", t))
    if m:
        return float(m.group(1)), "%s mm across the inside" % num(float(m.group(1)))
    m = re.match(r"^(it|italy|italian|es|spain|spanish|ch|swiss|switzerland) ?(\d+(?:\.\d+)?)$", t)
    if m:
        c = float(m.group(2)) + 40
        return c / math.pi, "%s %s (%s mm round the inside)" % (m.group(1).upper()[:2], m.group(2), num(c, 1))
    m = re.match(r"^(?:uk|gb|britain|british|au|aus|australia|nz|ie|ireland)? ?([a-z])(\.5)? ?(?:\+ ?(\d))?$", t)
    if m:
        i = UK_LETTERS.index(m.group(1).upper()) + (0.5 if m.group(2) else 0) + int(m.group(3) or 0)
        c = 37.5 + 1.25 * i
        return c / math.pi, "UK %s" % uk_label(c)
    m = re.match(r"^(" + US_WORDS + r")? ?(\d+(?:\.\d+)?)$", t)
    if m:
        v = float(m.group(2))
        if m.group(1) or v <= 16:
            return 11.63 + 0.8128 * v, "US %s" % num(v)
        if 38 <= v <= 80:
            return v / math.pi, "EU %s (%s mm round the inside)" % (num(v, 1), num(v, 1))
        die("Is %s a US size or millimetres? Say 'US %s', '%smm' (across the inside) or '%smm round'." % (
            raw, raw, raw, raw))
    die("Can't read the ring size '%s'. Try: US 7, UK N, EU 54, 17.3mm (across the inside) or 54mm round." % raw)


def size_text(d):
    c = d * math.pi
    us = round((d - 11.63) / 0.8128 * 4) / 4.0
    return "US %s · UK %s · EU %s · %s mm across the inside" % (num(us), uk_label(c), num(round(c * 2) / 2.0, 1),
                                                                 num(d))


BANGLE_NAMES = {"xs": 58.0, "extra small": 58.0, "small": 61.0, "s": 61.0, "medium": 63.5, "m": 63.5,
                "large": 66.5, "l": 66.5, "xl": 70.0, "extra large": 70.0}


def mmv(x, default=None):
    """A length in mm from 14, "14mm", "1.4 cm" or "0.5 in"."""
    if x is None or x == "":
        return default
    if isinstance(x, (int, float)):
        return float(x)
    m = re.match(r'^\s*(-?\d+(?:\.\d+)?)\s*(mm|cm|in|inch|inches|")?\s*$', str(x).lower())
    if not m:
        die("Can't read the length '%s': give it in mm, like 14 or \"14mm\"." % x)
    v, u = float(m.group(1)), m.group(2) or "mm"
    return v * 25.4 if u in ("in", "inch", "inches", '"') else v * 10.0 if u == "cm" else v


def length_mm(v, unit):
    v = float(v)
    unit = (unit or "").strip()
    if unit in ("in", "inch", "inches", '"'):
        return v * 25.4
    if unit == "cm":
        return v * 10.0
    if unit == "mm":
        return v
    return v * 25.4 if v <= 4 else v * 10.0 if v <= 12 else v


def bangle_inside(text, cuff=False):
    """The inside (width, height) in mm: 64mm, 2.5in, 60x48mm, or small, medium, large."""
    t = str(text or "medium").strip().lower().replace("×", "x").replace(" by ", "x")
    if t in BANGLE_NAMES:
        d = BANGLE_NAMES[t]
        return (d * 0.95, d * 0.78) if cuff else (d, d)
    u = r"(mm|cm|in|inch|inches|\")?"
    m = re.match(r"^(\d+(?:\.\d+)?) ?" + u + r" ?x ?(\d+(?:\.\d+)?) ?" + u + "$", t)
    if m:
        return length_mm(m.group(1), m.group(2) or m.group(4)), length_mm(m.group(3), m.group(4) or m.group(2))
    m = re.match(r"^(\d+(?:\.\d+)?) ?" + u + "$", t)
    if m:
        d = length_mm(m.group(1), m.group(2))
        return (d, d * 0.8) if cuff else (d, d)
    die("Can't read the bracelet size '%s'. Try: 64mm, 2.5in, 60x48mm (a cuff), or small, medium, large." % text)


# ---------------------------------------------------------------- what it's made of

GEMS = {
    # name: (specific gravity, colour, sparkle 0..1)
    "diamond": (3.52, (0.97, 0.98, 1.00), 1.0),
    "lab diamond": (3.52, (0.97, 0.98, 1.00), 1.0),
    "moissanite": (3.22, (0.96, 0.98, 1.00), 1.0),
    "white sapphire": (4.00, (0.93, 0.95, 0.98), 0.7),
    "cubic zirconia": (5.70, (0.97, 0.98, 1.00), 0.9),
    "sapphire": (4.00, (0.10, 0.20, 0.74), 0.55),
    "pink sapphire": (4.00, (0.96, 0.42, 0.62), 0.6),
    "yellow sapphire": (4.00, (1.00, 0.80, 0.22), 0.6),
    "teal sapphire": (4.00, (0.08, 0.48, 0.52), 0.55),
    "ruby": (4.00, (0.74, 0.03, 0.10), 0.55),
    "emerald": (2.72, (0.04, 0.54, 0.27), 0.4),
    "morganite": (2.80, (0.98, 0.72, 0.66), 0.5),
    "aquamarine": (2.70, (0.55, 0.80, 0.93), 0.5),
    "amethyst": (2.65, (0.52, 0.22, 0.72), 0.45),
    "blue topaz": (3.53, (0.40, 0.68, 0.95), 0.55),
    "citrine": (2.65, (0.98, 0.66, 0.18), 0.5),
    "garnet": (3.90, (0.48, 0.03, 0.07), 0.45),
    "tanzanite": (3.35, (0.33, 0.28, 0.82), 0.5),
    "peridot": (3.34, (0.58, 0.78, 0.16), 0.45),
    "black diamond": (3.52, (0.06, 0.06, 0.07), 0.5),
    "champagne diamond": (3.52, (0.95, 0.78, 0.55), 0.9),
    "yellow diamond": (3.52, (1.00, 0.86, 0.30), 0.9),
    "pink diamond": (3.52, (1.00, 0.70, 0.78), 0.9),
    "salt and pepper diamond": (3.52, (0.70, 0.71, 0.72), 0.6),
}
GEM_WORDS = {"lab grown diamond": "lab diamond", "lab created diamond": "lab diamond", "lab grown": "lab diamond",
             "lab": "lab diamond", "natural diamond": "diamond", "mined diamond": "diamond", "cz": "cubic zirconia",
             "topaz": "blue topaz", "london blue topaz": "blue topaz", "lab sapphire": "sapphire",
             "lab emerald": "emerald", "lab ruby": "ruby", "blue sapphire": "sapphire"}

METALS = {
    # name: (density g/cm3, how much of it is the precious metal, which spot price, colour)
    "9k yellow gold": (11.2, 0.375, "gold", (1.00, 0.85, 0.58)),
    "9k white gold": (11.4, 0.375, "gold", (0.90, 0.90, 0.92)),
    "9k rose gold": (11.2, 0.375, "gold", (0.98, 0.73, 0.63)),
    "10k yellow gold": (11.6, 0.417, "gold", (1.00, 0.84, 0.56)),
    "10k white gold": (11.1, 0.417, "gold", (0.90, 0.90, 0.92)),
    "10k rose gold": (11.5, 0.417, "gold", (0.98, 0.72, 0.62)),
    "14k yellow gold": (13.1, 0.585, "gold", (1.00, 0.81, 0.50)),
    "14k white gold": (13.0, 0.585, "gold", (0.90, 0.90, 0.92)),
    "14k rose gold": (13.0, 0.585, "gold", (0.98, 0.69, 0.58)),
    "18k yellow gold": (15.6, 0.750, "gold", (1.00, 0.77, 0.40)),
    "18k white gold": (15.0, 0.750, "gold", (0.90, 0.90, 0.92)),
    "18k rose gold": (15.1, 0.750, "gold", (0.96, 0.64, 0.50)),
    "22k yellow gold": (17.8, 0.917, "gold", (1.00, 0.74, 0.33)),
    "platinum": (21.0, 0.950, "platinum", (0.85, 0.86, 0.88)),
    "palladium": (12.0, 0.950, "palladium", (0.84, 0.84, 0.85)),
    "sterling silver": (10.36, 0.925, "silver", (0.95, 0.95, 0.96)),
}

SHAPES = {
    # name: (length to width, depth %, table %, crown %, girdle %, cut)
    "round": (1.00, 61.5, 57, 15, 3, "brilliant"),
    "oval": (1.40, 61.0, 57, 13, 3, "brilliant"),
    "cushion": (1.05, 64.0, 60, 13, 3, "brilliant"),
    "princess": (1.00, 70.0, 68, 10, 3, "brilliant"),
    "radiant": (1.25, 65.0, 62, 11, 3, "brilliant"),
    "emerald": (1.40, 65.0, 62, 11, 3, "step"),
    "asscher": (1.00, 66.0, 60, 12, 3, "step"),
    "marquise": (2.00, 60.0, 57, 12, 3, "brilliant"),
    "pear": (1.55, 61.0, 57, 13, 3, "brilliant"),
    "heart": (1.00, 60.0, 57, 12, 3, "brilliant"),
}
SHAPE_WORDS = {"round brilliant": "round", "circle": "round", "brilliant": "round", "square": "princess",
               "rectangle": "emerald", "rectangular": "emerald", "baguette": "emerald", "teardrop": "pear",
               "drop": "pear", "navette": "marquise", "elongated cushion": "cushion", "octagon": "asscher"}


def find_word(text, names, words, what, default):
    t = re.sub(r"[\s_-]+", " ", str(text or default).lower()).strip()
    if t in names:
        return t
    if t in words:
        return words[t]
    for k in sorted(list(names) + list(words), key=len, reverse=True):
        if re.search(r"\b%s\b" % re.escape(k), t):
            return words.get(k, k)
    die("Don't know the %s '%s'. Known: %s." % (what, text, ", ".join(sorted(names))))


def gem_name(text):
    return find_word(text, GEMS, GEM_WORDS, "stone", "diamond")


def shape_name(text):
    return find_word(text, SHAPES, SHAPE_WORDS, "shape", "round")


def metal_name(text):
    t = str(text or "14k yellow gold").lower()
    t = re.sub(r"(\d+)\s*(?:ct|carat|karat|kt|k)\b", r"\1k", t)
    if re.search(r"plat|\bpt\s?9", t):
        return "platinum"
    if "pallad" in t:
        return "palladium"
    if "silver" in t or "925" in t:
        return "sterling silver"
    for fine, k in (("375", 9), ("417", 10), ("585", 14), ("750", 18), ("916", 22), ("917", 22)):
        t = t.replace(fine, "%dk" % k)
    m = re.search(r"\b(9|10|14|18|22)k\b", t)
    k = int(m.group(1)) if m else 14
    colour = "white" if "white" in t else "rose" if re.search(r"rose|pink|red gold", t) else "yellow"
    name = "%dk %s gold" % (k, colour)
    if name not in METALS:
        die("There's no %s here. Try: %s." % (name, ", ".join(sorted(METALS))))
    return name


def k_factor(shape, ratio):
    """The diamond weight estimate's factor: carats = length x width x depth (mm) x factor."""
    fixed = {"round": 0.0061, "oval": 0.0062, "cushion": 0.0081, "radiant": 0.0081, "princess": 0.0083,
             "asscher": 0.0080, "heart": 0.0059}
    if shape in fixed:
        return fixed[shape]
    tab = {"emerald": [(1.0, 0.0080), (1.5, 0.0092), (2.0, 0.0100), (2.5, 0.0106)],
           "marquise": [(1.5, 0.00565), (2.0, 0.00580), (2.5, 0.00585), (3.0, 0.00595)],
           "pear": [(1.25, 0.00615), (1.5, 0.00600), (1.66, 0.00590), (2.0, 0.00575)]}[shape]
    if ratio <= tab[0][0]:
        return tab[0][1]
    for (r0, k0), (r1, k1) in zip(tab, tab[1:]):
        if ratio <= r1:
            return k0 + (k1 - k0) * (ratio - r0) / (r1 - r0)
    return tab[-1][1]


def stone_info(st, default_gem="diamond"):
    """A stone from {"shape", "carat" or "mm", "ratio", "gem"}: its size in mm and its weight in carats."""
    if isinstance(st, str):
        st = {"shape": st}
    shape = shape_name(st.get("shape", "round"))
    gem = gem_name(st.get("gem", default_gem))
    sg = GEMS[gem][0]
    ratio0, depth, _, _, _, _ = SHAPES[shape]
    depth = float(st.get("depth", depth))
    ratio = 1.0 if shape in ("round", "princess", "asscher") else float(st.get("ratio") or ratio0)
    if st.get("mm"):
        nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", str(st["mm"]))]
        if not nums:
            die("Can't read the stone size '%s': give it like 6.5 or 8x6 (mm)." % st["mm"])
        L = nums[0]
        W = nums[1] if len(nums) > 1 else (L if shape in ("round", "princess", "asscher") else L / ratio)
        L, W = max(L, W), min(L, W)
        carat = k_factor(shape, L / W) * L * W * W * depth / 100.0 * sg / 3.52
    else:
        carat = float(st.get("carat", st.get("ct", 1.0)))
        if carat <= 0:
            die("The stone's weight has to be more than 0 carats.")
        W = (carat / (k_factor(shape, ratio) * ratio * depth / 100.0 * sg / 3.52)) ** (1 / 3.0)
        L = W * ratio
    return {"shape": shape, "gem": gem, "carat": carat, "L": L, "W": W, "D": W * depth / 100.0,
            "ratio": L / W, "depth": depth}


def stone_words(s, count=1):
    size = "%s mm" % num(s["L"], 1) if s["shape"] == "round" else "%s x %s mm" % (num(s["L"], 1), num(s["W"], 1))
    if count > 1:
        return "%d %s %s, %s each (%s ct in all)" % (count, s["shape"], plural(s["gem"]), size, num(s["carat"] * count))
    return "%s ct %s %s, %s" % (num(s["carat"]), s["shape"], s["gem"], size)


# ---------------------------------------------------------------- 3D maths

def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def mul(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(a):
    n = math.sqrt(dot(a, a)) or 1.0
    return (a[0] / n, a[1] / n, a[2] / n)


def at(fr, x, y, z):
    o, ex, ey, ez = fr
    return (o[0] + x * ex[0] + y * ey[0] + z * ez[0], o[1] + x * ex[1] + y * ey[1] + z * ez[1],
            o[2] + x * ex[2] + y * ey[2] + z * ez[2])


def frame(o, ex, ez):
    ez = unit(ez)
    ex = unit(sub(ex, mul(ez, dot(ex, ez))))
    return (o, ex, cross(ez, ex), ez)


class Part(object):
    """One closed solid: a band, a prong, a stone."""

    def __init__(self, name, kind="metal", mat=None):
        self.name, self.kind, self.mat = name, kind, mat   # kind: metal, stone or chain (pictures only)
        self.v, self.f = [], []


def grid(p, rings, wrap=False, cap0=None, cap1=None):
    """Joins rings of points (all the same count, each going round) into a skin. wrap: the last ring joins the
    first (a doughnut). cap0, cap1: a point that closes the first or last ring."""
    base, n, m = len(p.v), len(rings[0]), len(rings)
    for r in rings:
        p.v.extend(r)
    for i in range(m if wrap else m - 1):
        i2 = (i + 1) % m
        for j in range(n):
            j2 = (j + 1) % n
            a, b, c, d = base + i * n + j, base + i * n + j2, base + i2 * n + j2, base + i2 * n + j
            p.f.append((a, b, c))
            p.f.append((a, c, d))
    if cap0 is not None:
        k = len(p.v)
        p.v.append(cap0)
        for j in range(n):
            p.f.append((k, base + (j + 1) % n, base + j))
    if cap1 is not None:
        k, last = len(p.v), base + (m - 1) * n
        p.v.append(cap1)
        for j in range(n):
            p.f.append((k, last + j, last + (j + 1) % n))
    return p


def volume(p):
    v, s = p.v, 0.0
    for a, b, c in p.f:
        A, B, C = v[a], v[b], v[c]
        s += (A[0] * (B[1] * C[2] - B[2] * C[1]) - A[1] * (B[0] * C[2] - B[2] * C[0]) +
              A[2] * (B[0] * C[1] - B[1] * C[0]))
    return s / 6.0


def orient(p):
    """Faces point outwards (a solid's volume comes out positive)."""
    if volume(p) < 0:
        p.f = [(a, c, b) for a, b, c in p.f]
    return p


def closed(p):
    """Watertight: every edge is shared by exactly two faces, one each way."""
    seen = {}
    for a, b, c in p.f:
        for e in ((a, b), (b, c), (c, a)):
            seen[e] = seen.get(e, 0) + 1
    return all(n == 1 and seen.get((e[1], e[0])) == 1 for e, n in seen.items())


def outward(loop, pn):
    """For a flat loop of points: the direction pointing out of it at each point, in its plane."""
    n = len(loop)
    c = mul(tuple(map(sum, zip(*loop))), 1.0 / n)
    area = sum(dot(cross(sub(loop[i], c), sub(loop[(i + 1) % n], c)), pn) for i in range(n))
    sign = 1.0 if area > 0 else -1.0
    return [mul(unit(cross(sub(loop[(i + 1) % n], loop[i - 1]), pn)), sign) for i in range(n)]


def sweep_loop(name, loop, pn, prof, kind="metal"):
    """A cross-section (points: along pn, outwards) swept round a closed flat loop: a band, a rail, a bezel."""
    p = Part(name, kind)
    outs = outward(loop, pn)
    c = mul(tuple(map(sum, zip(*loop))), 1.0 / len(loop))
    rings = []
    for i, q in enumerate(loop):
        o = outs[i]
        for_i = prof(i) if callable(prof) else prof
        ring = []
        for pt in for_i:
            a, b = pt[0], pt[1]
            qq = q if len(pt) < 3 else add(c, mul(sub(q, c), pt[2]))
            ring.append((qq[0] + pn[0] * a + o[0] * b, qq[1] + pn[1] * a + o[1] * b, qq[2] + pn[2] * a + o[2] * b))
        rings.append(ring)
    grid(p, rings, wrap=True)
    return orient(p)


def circle2(r, n=8, cx=0.0, cy=0.0):
    return [(cx + r * math.cos(TAU * k / n), cy + r * math.sin(TAU * k / n)) for k in range(n)]


def ring_part(name, centre, axis, R, r, sides=10, n=36, kind="metal", ellipse=None):
    """A doughnut (a jump ring, a bail, a rail): radius R round axis, wire radius r."""
    ax = unit(axis)
    e1 = unit(cross(ax, (0.0, 0.0, 1.0) if abs(ax[2]) < 0.9 else (1.0, 0.0, 0.0)))
    e2 = cross(ax, e1)
    a, b = ellipse or (R, R)
    loop = [add(centre, add(mul(e1, a * math.cos(TAU * k / n)), mul(e2, b * math.sin(TAU * k / n))))
            for k in range(n)]
    return sweep_loop(name, loop, ax, circle2(r, sides), kind)


def catmull(points, per=5):
    """A smooth path through the points."""
    P = [points[0]] + list(points) + [points[-1]]
    out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(per):
            t = k / float(per)
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * (2 * p1[c] + (-p0[c] + p2[c]) * t + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t2
                                    + (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * t3) for c in range(3)))
    out.append(points[-1])
    return out


def ramp(vals, n):
    if n == 1:
        return [vals[0]]
    out = []
    for i in range(n):
        x = i * (len(vals) - 1) / float(n - 1)
        k = min(int(x), len(vals) - 2)
        out.append(vals[k] + (vals[k + 1] - vals[k]) * (x - k))
    return out


def tube(name, path, radii, sides=10, kind="metal"):
    """A wire along a path, flat at the start and rounded at the end: a prong, a post."""
    n = len(path)
    T = [unit(sub(path[min(i + 1, n - 1)], path[max(i - 1, 0)])) for i in range(n)]
    ref = (0.0, 0.0, 1.0) if abs(T[0][2]) < 0.9 else (1.0, 0.0, 0.0)
    N, Ns = unit(cross(T[0], ref)), []
    for i in range(n):
        N = unit(sub(N, mul(T[i], dot(N, T[i]))))
        Ns.append(N)
    angs = [TAU * k / sides for k in range(sides)]

    def circ(c, t, nn, r):
        b = cross(t, nn)
        return [add(c, add(mul(nn, r * math.cos(a)), mul(b, r * math.sin(a)))) for a in angs]

    rings = [circ(path[i], T[i], Ns[i], radii[i]) for i in range(n)]
    end, t, r = path[-1], T[-1], radii[-1]
    for adv, sc in ((0.45, 0.89), (0.8, 0.6)):
        rings.append(circ(add(end, mul(t, r * adv)), t, Ns[-1], r * sc))
    p = Part(name, kind)
    grid(p, rings, cap0=path[0], cap1=add(end, mul(t, r)))
    return orient(p)


def sphere(name, c, r, lat=6, lon=10, kind="metal"):
    rings = [[(c[0] + r * math.sin(math.pi * i / lat) * math.cos(TAU * k / lon),
               c[1] + r * math.sin(math.pi * i / lat) * math.sin(TAU * k / lon),
               c[2] + r * math.cos(math.pi * i / lat)) for k in range(lon)] for i in range(1, lat)]
    p = Part(name, kind)
    grid(p, rings, cap0=(c[0], c[1], c[2] + r), cap1=(c[0], c[1], c[2] - r))
    return orient(p)


# ---------------------------------------------------------------- stones

def dense_outline(shape, L, W):
    """The stone's outline from above (mm), long side along x, as a closed polygon going anticlockwise."""
    hl, hw = L / 2.0, W / 2.0
    ts = [TAU * k / 720 for k in range(720)]
    if shape in ("round", "oval"):
        pts = [(hl * math.cos(t), hw * math.sin(t)) for t in ts]
    elif shape in ("cushion", "princess"):
        e = 2.0 / (3.2 if shape == "cushion" else 12.0)
        pts = [(hl * math.copysign(abs(math.cos(t)) ** e, math.cos(t)),
                hw * math.copysign(abs(math.sin(t)) ** e, math.sin(t))) for t in ts]
    elif shape in ("emerald", "asscher", "radiant"):
        c = {"emerald": 0.18, "asscher": 0.24, "radiant": 0.13}[shape] * W
        pts = [(hl, -hw + c), (hl, hw - c), (hl - c, hw), (-hl + c, hw), (-hl, hw - c), (-hl, -hw + c),
               (-hl + c, -hw), (hl - c, -hw)]
    elif shape == "marquise":
        R = (hl * hl + hw * hw) / (2 * hw)
        xs = [hl * math.cos(math.pi * k / 180) for k in range(181)]
        top = [(x, hw - R + math.sqrt(max(0.0, R * R - x * x))) for x in xs]
        pts = top + [(x, -y) for x, y in reversed(top[1:-1])]
    elif shape == "pear":
        raw = [(math.cos(t), math.sin(t) * ((1 + math.cos(t)) / 2.0) ** 0.5) for t in ts]
        my = max(y for _, y in raw)
        pts = [(x * hl, y / my * hw) for x, y in raw]
    elif shape == "heart":
        raw = [(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t),
                16 * math.sin(t) ** 3) for t in ts]
        x0, x1 = min(x for x, _ in raw), max(x for x, _ in raw)
        my = max(abs(y) for _, y in raw)
        pts = [((x - (x0 + x1) / 2.0) / (x1 - x0) * L, y / my * hw) for x, y in raw]
    else:
        die("No outline for %s." % shape)
    x0, x1 = min(x for x, _ in pts), max(x for x, _ in pts)
    y0, y1 = min(y for _, y in pts), max(y for _, y in pts)
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    pts = [(x - cx, y - cy) for x, y in pts]
    area = sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
               for i in range(len(pts)))
    return pts if area > 0 else pts[::-1]


def ray_hit(poly, t):
    dx, dy = math.cos(t), math.sin(t)
    best = None
    n = len(poly)
    for k in range(n):
        ax, ay = poly[k]
        bx, by = poly[(k + 1) % n]
        ex, ey = bx - ax, by - ay
        den = dx * ey - dy * ex
        if abs(den) < 1e-12:
            continue
        s = (ax * ey - ay * ex) / den
        u = (ax * dy - ay * dx) / den
        if s > 1e-9 and -1e-9 <= u <= 1 + 1e-9 and (best is None or s < best):
            best = s
    return (dx * (best or 0.0), dy * (best or 0.0))


_OUTLINES = {}


def outline(shape, L, W, n, half=False):
    """n points round the outline, one along each of n evenly turned directions from the middle."""
    key = (shape, round(L, 4), round(W, 4), n, half)
    if key not in _OUTLINES:
        off = 0.5 if half else 0.0
        if shape == "round":
            pts = [(L / 2.0 * math.cos(TAU * (k + off) / n), W / 2.0 * math.sin(TAU * (k + off) / n))
                   for k in range(n)]
        else:
            poly = dense_outline(shape, L, W)
            pts = [ray_hit(poly, TAU * (k + off) / n) for k in range(n)]
        _OUTLINES[key] = pts
    return _OUTLINES[key]


def outline_at(shape, L, W, t):
    if shape == "round":
        return (L / 2.0 * math.cos(t), W / 2.0 * math.sin(t))
    key = ("dense", shape, round(L, 4), round(W, 4))
    if key not in _OUTLINES:
        _OUTLINES[key] = dense_outline(shape, L, W)
    return ray_hit(_OUTLINES[key], t)


def normals2(o):
    n, out = len(o), []
    for i in range(n):
        tx, ty = o[(i + 1) % n][0] - o[i - 1][0], o[(i + 1) % n][1] - o[i - 1][1]
        l = math.hypot(tx, ty) or 1.0
        out.append((ty / l, -tx / l))
    return out


class Stone(object):
    """A cut stone, placed: fr is (centre of the girdle, length direction, width direction, up through the table)."""

    def __init__(self, info, fr, name="stone", n=None):
        self.__dict__.update(info)
        _, _, table, crown, girdle, cut = SHAPES[self.shape]
        W = self.W
        self.fr, self.name, self.cut, self.table = fr, name, cut, table / 100.0
        self.ch = crown / 100.0 * W
        self.g = max(0.03, girdle / 100.0 * W)
        self.pav = max(0.25 * W, self.D - self.ch - self.g)
        self.n = n or (32 if self.shape == "round" else 48)
        self.o0 = outline(self.shape, self.L, W, self.n)

    def point(self, t):
        return outline_at(self.shape, self.L, self.W, t)

    def part(self):
        o0, o1 = self.o0, outline(self.shape, self.L, self.W, self.n, half=True)
        ch, g, pav, tb = self.ch, self.g, self.pav, self.table
        if self.cut == "step":
            lv = [(tb, ch, o0), (0.5 + tb / 2 + 0.03, ch * 0.5, o0), (1.0, g / 2, o0), (1.0, -g / 2, o0),
                  (0.78, -pav * 0.36, o0), (0.5, -pav * 0.72, o0)]
        else:
            lv = [(tb, ch, o0), (0.5 + tb / 2 + 0.04, ch * 0.5, o1), (1.0, g / 2, o0), (1.0, -g / 2, o0),
                  (0.5, -pav * 0.5, o1)]
        rings = [[at(self.fr, x * s, y * s, z) for x, y in o] for s, z, o in lv]
        p = Part(self.name, "stone", self.gem)
        grid(p, rings, cap0=at(self.fr, 0, 0, ch), cap1=at(self.fr, 0, 0, -pav))
        p.stone = self
        return orient(p)


def prong_angles(shape, count, L, W):
    c = math.degrees(math.atan2(W, L))
    if shape == "round":
        a = [45, 135, 225, 315] if count <= 4 else [30, 90, 150, 210, 270, 330]
    elif shape in ("oval", "cushion"):
        a = [c, 180 - c, 180 + c, 360 - c] if count <= 4 else [0, 55, 125, 180, 235, 305]
    elif shape in ("princess", "emerald", "asscher", "radiant"):
        a = [c, 180 - c, 180 + c, 360 - c]
    elif shape == "marquise":
        a = [0, 90, 180, 270] if count <= 4 else [0, 55, 125, 180, 235, 305]
    elif shape == "pear":
        a = [180, 50, 310] if count <= 3 else [180, 40, 320, 105, 255]
    else:
        a = [180, 62, 298] if count <= 3 else [180, 62, 298, 118, 242]
    return [math.radians(x) for x in a]


def prongs(st, count, r, base_at, tag="Prong"):
    out = []
    for k, t in enumerate(prong_angles(st.shape, count, st.L, st.W)):
        x, y = st.point(t)
        rr = math.hypot(x, y) or 1.0
        ux, uy = x / rr, y / rr
        tip_end = st.shape in ("pear", "marquise", "heart") and abs(math.cos(t)) > 0.99
        rk = r * (1.2 if tip_end else 1.0)
        path = catmull([base_at(at(st.fr, x * 0.42, y * 0.42, -st.pav)),
                        at(st.fr, x * 0.82, y * 0.82, -st.pav * 0.5),
                        at(st.fr, x + ux * rk * 0.5, y + uy * rk * 0.5, 0.0),
                        at(st.fr, x - ux * 0.1, y - uy * 0.1, st.ch * 0.45)], 5)
        out.append(tube("%s %d" % (tag, k + 1), path, ramp([rk * 1.15, rk, rk * 0.95, rk * 0.8], len(path))))
    return out


def rail(st, z, scale, r, name="Rail"):
    loop = [at(st.fr, x * scale, y * scale, z) for x, y in st.o0]
    return sweep_loop(name, loop, st.fr[3], circle2(r, 8))


def bezel(st, z_bot, wall, name="Bezel"):
    """A smooth metal rim round the stone, on a cup that narrows down to the band."""
    top = st.g / 2 + 0.42
    collar = -(st.g / 2 + 0.55)
    shrink = max(0.62, 1.0 - 1.1 / max(st.W, 1.0)) if z_bot < collar - 0.6 else 1.0
    prof = [(z_bot, wall, shrink), (collar, wall), (top - 0.12, wall), (top, wall - 0.14), (top, -0.2),
            (top - 0.22, -0.2), (st.g / 2 + 0.05, -0.06), (-(st.g / 2 + 0.25), -0.06),
            (z_bot, -0.06, shrink * 0.94 if shrink < 1 else 1.0)]
    loop = [at(st.fr, x, y, 0.0) for x, y in st.o0]
    return sweep_loop(name, loop, st.fr[3], prof)


def prong_r(W):
    return max(0.38, min(0.72, 0.055 * W + 0.2))


def head(st, style, count, base_at, low=None):
    """The setting that holds a stone: prongs with a rail, or a bezel."""
    if style == "bezel":
        return [bezel(st, low if low is not None else -st.pav - 0.2, max(0.45, min(0.8, 0.07 * st.W + 0.15)))]
    parts = prongs(st, count, prong_r(st.W), base_at)
    parts.append(rail(st, -st.pav * 0.5, 0.79, max(0.24, prong_r(st.W) * 0.5)))
    return parts


def halo(st, d, gem, name="Halo"):
    """Small round stones all round the centre stone, on a thin frame, with tiny beads between them."""
    gap0, z_h = 0.28, -0.32
    small = stone_info({"shape": "round", "mm": d, "gem": gem})
    o, ns = st.o0, normals2(st.o0)
    off = gap0 + d / 2.0 + 0.12
    path = [(x + nx * off, y + ny * off) for (x, y), (nx, ny) in zip(o, ns)]
    seg = [math.hypot(path[(i + 1) % len(path)][0] - path[i][0], path[(i + 1) % len(path)][1] - path[i][1])
           for i in range(len(path))]
    per = sum(seg)
    count = max(8, int(per / (d + 0.14)))
    step = per / count

    def walk(s):
        s %= per
        for i, L in enumerate(seg):
            if s <= L or i == len(seg) - 1:
                a, b = path[i], path[(i + 1) % len(path)]
                k = s / L if L else 0.0
                return (a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k)
            s -= L

    parts, stones = [], []
    for k in range(count):
        x, y = walk(k * step)
        s = Stone(small, (at(st.fr, x, y, z_h), st.fr[1], st.fr[2], st.fr[3]), "%s stone %d" % (name, k + 1), n=16)
        parts.append(s.part())
        stones.append(s)
        bx, by = walk((k + 0.5) * step)
        parts.append(sphere("%s bead %d" % (name, k + 1), at(st.fr, bx, by, z_h - s.g / 2 + 0.08),
                            0.14 + 0.06 * d, 5, 8))
    pav = stones[0].pav
    prof = [(z_h - pav - 0.3, gap0), (z_h - pav - 0.3, gap0 + d + 0.35), (z_h - 0.12, gap0 + d + 0.35),
            (z_h - 0.12, gap0)]
    parts.append(sweep_loop("%s frame" % name, [at(st.fr, x, y, 0.0) for x, y in o], st.fr[3], prof))
    return parts, small, count


# ---------------------------------------------------------------- the pieces

def band_profile(kind, w, t):
    """The band's cross-section as (along the finger, out from the inside) points, always 20 of them."""
    h = w / 2.0
    if kind == "flat":
        r = min(0.3, w / 5.0, t / 4.0)
        pts = []
        for cx, cy, a0, a1 in ((h - r, r, -90, 0), (h - r, t - r, 0, 90), (-h + r, t - r, 90, 180),
                               (-h + r, r, 180, 270)):
            for k in range(5):
                a = math.radians(a0 + (a1 - a0) * k / 4.0)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        return pts
    if kind == "round":
        return [(h * math.cos(TAU * k / 20 - math.pi / 2), t / 2 + t / 2 * math.sin(TAU * k / 20 - math.pi / 2))
                for k in range(20)]
    c = min(0.05, 0.03 * t) if kind == "d-shape" else min(0.2, 0.12 * t)
    inner = [(-h + w * k / 8.0, c * ((-h + w * k / 8.0) / h) ** 2) for k in range(9)]
    outer = []
    for k in range(11):
        u = 1 - 2 * k / 10.0
        if kind == "d-shape":
            s = 0.35 * t
            b = s + (t - s) * math.sqrt(max(0.0, 1 - u * u))
        elif kind == "knife-edge":
            s = 0.3 * t
            b = s + (t - s) * (1 - abs(u)) ** 1.2
        else:
            b = t - 0.32 * t * u * u
        outer.append((u * h * 0.97, b))
    return inner + outer


PROFILES = {"comfort": "comfort", "comfort fit": "comfort", "court": "comfort", "domed": "comfort",
            "flat": "flat", "square": "flat", "flat court": "flat", "d-shape": "d-shape", "d shape": "d-shape",
            "half round": "d-shape", "half-round": "d-shape", "knife": "knife-edge", "knife-edge": "knife-edge",
            "knife edge": "knife-edge", "round": "round", "wire": "round"}


def profile_name(text, default):
    t = str(text or default).lower().strip()
    if t not in PROFILES:
        die("Don't know the band shape '%s'. Known: comfort, flat, d-shape, knife-edge, round." % text)
    return PROFILES[t]


def setting_style(text, piece="ring"):
    t = str(text or "4 prongs").lower()
    if "bezel" in t:
        return "bezel", 0
    if "halo" in t:
        return "halo", 6 if "6" in t or "six" in t else 4
    if "three" in t or "3 stone" in t or "3-stone" in t or "trilogy" in t:
        return "three-stone", 4
    m = re.search(r"(\d)", t)
    n = int(m.group(1)) if m else (6 if "six" in t else 4)
    return "prongs", max(3, min(6, n))


def band_fns(r_in, w_b, w_t, t_b, t_t):
    def wf(th):
        return w_b + (w_t - w_b) * ((1 + math.cos(th)) / 2.0) ** 2

    def tf(th):
        return t_b + (t_t - t_b) * ((1 + math.cos(th)) / 2.0) ** 2

    def anchor(P, sink=0.35):
        th = math.atan2(P[1], P[2])
        R = r_in + tf(th) - sink
        hw = max(0.1, wf(th) / 2.0 - 0.25)
        return (max(-hw, min(hw, P[0])), R * math.sin(th), R * math.cos(th))
    return wf, tf, anchor


def band_frame(th, R, across=False):
    ez = (0.0, math.sin(th), math.cos(th))
    ex = mul((0.0, math.cos(th), -math.sin(th)), 1 if th >= 0 else -1) if across else (1.0, 0.0, 0.0)
    return frame((0.0, R * ez[1], R * ez[2]), ex, ez)


def pave_band(r_in, wf, tf, d, gem, ranges, name="Pave"):
    """Small round stones along the top of the band, with beads between them. Their seats aren't cut."""
    info = stone_info({"shape": "round", "mm": d, "gem": gem})
    parts, count = [], 0
    for a0, a1 in ranges:
        R = r_in + tf((a0 + a1) / 2.0)
        step = (d + 0.12) / R
        k = max(1, int((a1 - a0) / step))
        start = (a0 + a1) / 2.0 - (k - 1) * step / 2.0
        for i in range(k):
            th = start + i * step
            s = Stone(info, band_frame(th, r_in + tf(th) + 0.06), "%s stone %d" % (name, count + 1), n=16)
            parts.append(s.part())
            count += 1
            for side in (-1, 1):
                if i < k - 1 or a1 - a0 > TAU - 0.01:
                    tb = th + step / 2.0
                    Rb = r_in + tf(tb) + 0.05
                    parts.append(sphere("%s bead" % name, (side * d * 0.4, Rb * math.sin(tb), Rb * math.cos(tb)),
                                        0.15 + 0.05 * d, 5, 8))
    return parts, info, count


def finish_info(info, parts):
    metal = [p for p in parts if p.kind == "metal"]
    info["metal_mm3"] = sum(volume(p) for p in metal)
    info["parts"] = len(parts)
    return info


def build_ring(sp):
    piece = sp["piece"]
    d_in = sp["_inside"]
    r_in = d_in / 2.0
    b = sp.get("band") or {}
    signet = piece == "signet"
    face = sp.get("face") or {}
    kind = profile_name(b.get("profile"), "comfort")
    if signet:
        fL, fW = mmv(face.get("length"), mmv(face.get("width"), 12.0)), mmv(face.get("width"), 10.0)
        w_b = mmv(b.get("width"), 3.5)
        w_t = mmv(b.get("top_width"), min(fL * 0.82, 10.0))
        t_b, t_t = mmv(b.get("thickness"), 1.8), mmv(b.get("top_thickness"), 2.2)
    else:
        w_b = mmv(b.get("width"), 4.0 if piece == "band" else 2.0)
        w_t = mmv(b.get("top_width"), w_b)
        t_b = mmv(b.get("thickness"), 1.7 if piece == "band" else 1.6)
        t_t = mmv(b.get("top_thickness"), t_b)
    pave = str(sp.get("pave") or "none").lower()
    d_p = mmv(sp.get("pave_mm"), 1.3)
    gem = sp.get("stone", {}).get("gem", "diamond") if isinstance(sp.get("stone"), dict) else "diamond"
    gem = gem_name(gem) if gem_name(gem) in ("diamond", "lab diamond", "moissanite") else "diamond"
    pave_gem = gem_name(sp.get("pave_gem") or gem)
    if pave not in ("none", "no", "false", ""):
        need = d_p + 0.7
        w_t, w_b = max(w_t, need), (max(w_b, need) if pave in ("full", "eternity") else w_b)
    wf, tf, anchor = band_fns(r_in, w_b, w_t, t_b, t_t)
    parts = [sweep_loop("Band", [(0.0, r_in * math.sin(TAU * i / 144), r_in * math.cos(TAU * i / 144))
                                 for i in range(144)], (1.0, 0.0, 0.0), lambda i: band_profile(kind, wf(TAU * i / 144),
                                                                                                tf(TAU * i / 144)))]
    info = {"piece": piece, "inside": d_in, "stones": [], "notes": [],
            "band": "%s mm wide, %s mm thick, %s" % (num(w_b, 1) if w_b == w_t else "%s to %s" % (num(w_b, 1),
                                                                                               num(w_t, 1)),
                                                     num(t_b, 1) if t_b == t_t else "%s to %s" % (num(t_b, 1),
                                                                                                num(t_t, 1)),
                                                     {"comfort": "comfort fit", "flat": "flat", "d-shape": "D-shape",
                                                      "knife-edge": "knife edge", "round": "round wire"}[kind]),
            "min_metal": [("band", min(t_b, t_t)), ("band width", min(w_b, w_t))]}
    head_top = r_in + t_t
    head_w = 0.0
    if piece == "ring":
        st_info = stone_info(sp.get("stone") or {"shape": "round", "carat": 1.0})
        style, count = setting_style(sp.get("setting"))
        across = str(sp.get("orientation", "")).lower() in ("east-west", "east west", "across", "sideways")
        R_top = r_in + t_t
        tmp = Stone(st_info, band_frame(0, 0))
        clear = 0.35 if style == "bezel" else 0.45
        zg = R_top + clear + tmp.pav + tmp.g / 2
        st = Stone(st_info, band_frame(0.0, zg, across), "Centre stone")
        if st_info["shape"] == "pear" and not across and str(sp.get("point", "fingertip")).lower() != "wrist":
            st = Stone(st_info, frame((0.0, 0.0, zg), (-1.0, 0.0, 0.0), (0.0, 0.0, 1.0)), "Centre stone")
        parts.append(st.part())
        info["stones"].append(("Centre stone", st_info, 1))
        base = lambda P: anchor(P)
        if style == "bezel":
            parts += head(st, "bezel", 0, base, low=-(zg - R_top) - 0.3)
            info["setting"] = "bezel"
            info["min_metal"].append(("bezel wall", max(0.45, min(0.8, 0.07 * st.W + 0.15))))
        else:
            parts += head(st, "prongs", count if style != "three-stone" else 4, base)
            info["setting"] = "%d prongs" % len(prong_angles(st.shape, count, st.L, st.W)) if style == "prongs" \
                else style
            info["min_metal"].append(("prongs", 2 * prong_r(st.W)))
            got = len(prong_angles(st.shape, count, st.L, st.W))
            if style in ("prongs", "halo") and got != count and \
                    re.search(r"\d|three|four|five|six", str(sp.get("setting") or "").lower()):
                info["notes"].append("A %s stone gets %d prongs, not %d: one of them guards its point." % (
                    st.shape, got, count))
        if style == "halo":
            d_h = mmv(sp.get("halo_mm"), max(0.9, min(1.6, 0.17 * st.W)))
            hp, small, n_h = halo(st, d_h, gem_name(sp.get("halo_gem") or gem))
            parts += hp
            info["stones"].append(("Halo stones", small, n_h))
            info["setting"] = "%d prongs in a halo" % len(prong_angles(st.shape, count, st.L, st.W))
        if style == "three-stone":
            side = sp.get("side_stones") or {}
            si = stone_info({"shape": side.get("shape", "round" if st.shape != "emerald" else "emerald"),
                             "carat": side.get("carat", round(st_info["carat"] * 0.3, 2)), "mm": side.get("mm"),
                             "gem": side.get("gem", st_info["gem"]), "ratio": side.get("ratio")})
            tmp2 = Stone(si, band_frame(0, 0))
            zs = R_top + 0.4 + tmp2.pav + tmp2.g / 2
            ext_c = (st.L if across else st.W) / 2.0
            delta = (ext_c + si["W"] / 2.0 + 0.5) / ((zg + zs) / 2.0)
            for sign, label in ((-1, "Side stone 1"), (1, "Side stone 2")):
                s2 = Stone(si, band_frame(sign * delta, zs, across=True), label)
                parts.append(s2.part())
                parts += prongs(s2, 4, prong_r(s2.W), base, tag=label + " prong")
                parts.append(rail(s2, -s2.pav * 0.5, 0.79, max(0.22, prong_r(s2.W) * 0.5), label + " rail"))
            info["stones"].append(("Side stones", si, 2))
            info["setting"] = "three stones in prongs"
        head_w = (st.W if not across else st.L) / 2.0
    if signet:
        shape = {"oval": "oval", "round": "round", "cushion": "cushion", "square": "cushion",
                 "octagon": "asscher", "rectangle": "emerald"}.get(str(face.get("shape", "oval")).lower(), "oval")
        if shape in ("round", "cushion") and "length" not in face and "width" in face:
            fL = fW
        o = outline(shape, max(fL, fW), min(fL, fW), 64)
        zf = r_in + mmv(face.get("height"), 3.0)
        lv = [(0.965, zf), (1.0, zf - 0.3), (0.97, zf - 1.0), (0.76, zf - 1.9), (0.55, r_in + 0.45)]
        fr = frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0))
        p = Part("Signet face")
        grid(p, [[at(fr, x * s, y * s, z) for x, y in o] for s, z in lv], cap0=(0.0, 0.0, zf), cap1=(0.0, 0.0, r_in + 0.45))
        parts.append(orient(p))
        info["face"] = "%s face, %s x %s mm, %s mm high" % (shape if shape != "cushion" else "cushion (rounded square)",
                                                           num(max(fL, fW), 1), num(min(fL, fW), 1),
                                                           num(zf - r_in, 1))
        if face.get("engraving"):
            info["notes"].append("Engraving on the face: %s (the jeweler or an engraver adds it; it isn't in the "
                                 "3D model)" % face["engraving"])
        head_top = zf
    if pave not in ("none", "no", "false", ""):
        R = r_in + t_t
        gap = (head_w + 0.7) / R if piece == "ring" else 0.0
        if pave in ("full", "eternity"):
            ranges = [(-math.pi, math.pi)] if piece != "ring" else [(gap, TAU - gap)]
        elif pave in ("shoulders",):
            ranges = [(gap, gap + 0.9), (-gap - 0.9, -gap)]
        else:
            ranges = [(gap, math.radians(80)), (-math.radians(80), -gap)] if piece == "ring" else \
                [(-math.radians(80), math.radians(80))]
        pp, small, n_p = pave_band(r_in, wf, tf, d_p, pave_gem, ranges)
        parts += pp
        info["stones"].append(("Pave stones", small, n_p))
        info["pave"] = {"full": "all the way round", "eternity": "all the way round", "shoulders": "on the shoulders"}.get(
            pave, "across the top half")
        info["notes"].append("The pave stones' seats aren't cut into the 3D model: the setter cuts them.")
    if sp.get("engraving"):
        info["notes"].append("Engraving inside: %s (added by the jeweler; not in the 3D model)" % sp["engraving"])
    info["height"] = max(v[2] for p in parts for v in p.v) - r_in
    return parts, finish_info(info, parts)


def chain(path_pts, link=1.0, wire=0.17):
    """A cable chain along a path, for the pictures only: links turned 90 degrees one to the next."""
    pts = catmull(path_pts, 12)
    seg = [math.sqrt(dot(sub(pts[i + 1], pts[i]), sub(pts[i + 1], pts[i]))) for i in range(len(pts) - 1)]
    total, step = sum(seg), link * 1.3
    parts, s, k = [], step / 2.0, 0
    while s < total:
        acc, i = 0.0, 0
        while i < len(seg) - 1 and acc + seg[i] < s:
            acc += seg[i]
            i += 1
        f = (s - acc) / (seg[i] or 1.0)
        c = add(pts[i], mul(sub(pts[i + 1], pts[i]), f))
        t = unit(sub(pts[i + 1], pts[i]))
        side = unit(cross(t, (0.0, 0.0, 1.0) if abs(t[2]) < 0.9 else (1.0, 0.0, 0.0)))
        nrm = side if k % 2 else unit(cross(t, side))
        e1, e2 = t, unit(cross(nrm, t))
        loop = [add(c, add(mul(e1, link * math.cos(TAU * j / 16)), mul(e2, link * 0.6 * math.sin(TAU * j / 16))))
                for j in range(16)]
        parts.append(sweep_loop("Chain link", loop, nrm, circle2(wire, 6), "chain"))
        s += step
        k += 1
    return parts


def build_pendant(sp):
    style = str(sp.get("style") or ("solitaire" if sp.get("stone") else "disc")).lower()
    parts, info = [], {"piece": "pendant", "stones": [], "notes": [], "min_metal": []}
    up = (0.0, 1.0, 0.0)
    if style in ("solitaire", "stone", "drop"):
        si = stone_info(sp.get("stone") or {"shape": "round", "carat": 0.5})
        ex = (0.0, -1.0, 0.0) if si["shape"] == "pear" else up
        st = Stone(si, frame((0.0, 0.0, 0.0), ex, (0.0, 0.0, 1.0)), "Stone")
        parts.append(st.part())
        info["stones"].append(("Stone", si, 1))
        s_style, count = setting_style(sp.get("setting"), "pendant")
        if s_style == "bezel":
            parts += head(st, "bezel", 0, None, low=-st.pav - 0.15)
            info["setting"] = "bezel"
        else:
            sink = lambda P: add(P, mul(st.fr[3], -0.25))
            parts += head(st, "prongs", count, sink)
            parts.append(rail(st, -st.pav - 0.22, 0.42, 0.3, "Basket"))
            info["setting"] = "%d prongs" % len(prong_angles(st.shape, count, st.L, st.W))
        if s_style == "halo":
            hp, small, n_h = halo(st, mmv(sp.get("halo_mm"), max(0.9, min(1.5, 0.17 * st.W))),
                                  gem_name(sp.get("halo_gem") or (si["gem"] if si["gem"] in (
                                      "diamond", "lab diamond", "moissanite") else "diamond")))
            parts += hp
            info["stones"].append(("Halo stones", small, n_h))
            info["setting"] += " in a halo"
        top = max(v[1] for p in parts for v in p.v)
        zc = -0.6
        bail = ring_part("Bail", (0.0, top + 1.6 - 0.75, zc), (1.0, 0.0, 0.0), 1.6, 0.45)
        parts.append(bail)
        hook = (0.0, top + 1.6 - 0.75, zc)
        info["min_metal"].append(("bail wire", 0.9))
        info["shape_words"] = "%s on a bail" % stone_words(si)
    else:
        kind = {"disc": "round", "disk": "round", "coin": "round", "round": "round", "oval": "oval",
                "heart": "heart", "bar": "bar", "tag": "cushion", "square": "cushion"}.get(style, "round")
        th = mmv(sp.get("thickness"), 1.1)
        if kind == "bar":
            L, H = mmv(sp.get("length"), mmv(sp.get("width"), 25.0)), mmv(sp.get("height"), 5.0)
            o = [(math.copysign(abs(math.cos(TAU * k / 96)) ** 0.2, math.cos(TAU * k / 96)) * L / 2,
                  math.copysign(abs(math.sin(TAU * k / 96)) ** 0.2, math.sin(TAU * k / 96)) * H / 2)
                 for k in range(96)]
            fr = frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0))
            size_words = "%s x %s mm bar" % (num(L, 1), num(H, 1))
        else:
            D = mmv(sp.get("size"), mmv(sp.get("width"), 14.0 if kind != "heart" else 15.0))
            Lh = mmv(sp.get("height"), D * (1.25 if kind == "oval" else 1.0))
            if kind == "heart":
                o = outline("heart", Lh, D, 96)
                fr = frame((0.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
            else:
                o = outline("oval", Lh, D, 96) if kind == "oval" else outline(kind, D, D, 96)
                fr = frame((0.0, 0.0, 0.0), (0.0, 1.0, 0.0) if kind == "oval" else (1.0, 0.0, 0.0),
                           (0.0, 0.0, 1.0))
            size_words = "%s mm %s" % (num(D, 1) if kind != "oval" else "%s x %s" % (num(Lh, 1), num(D, 1)),
                                       {"round": "disc", "oval": "oval disc", "heart": "heart",
                                        "cushion": "square tag"}[kind])
        bev = min(0.2, th * 0.2)
        ns = normals2(o)
        inner = [(x - nx * bev, y - ny * bev) for (x, y), (nx, ny) in zip(o, ns)]
        lv = [(inner, th / 2), (o, th / 2 - bev * 1.25), (o, -th / 2 + bev * 1.25), (inner, -th / 2)]
        plate = Part("Pendant")
        grid(plate, [[at(fr, x, y, z) for x, y in loop] for loop, z in lv], cap0=(0.0, 0.0, th / 2),
             cap1=(0.0, 0.0, -th / 2))
        parts.append(orient(plate))
        info["min_metal"].append(("pendant", th))
        info["shape_words"] = size_words
        if sp.get("stone"):
            si = stone_info(sp["stone"])
            ys = mmv(sp.get("stone_y"), 0.0)
            tmp = Stone(si, frame((0.0, 0.0, 0.0), up, (0.0, 0.0, 1.0)))
            st = Stone(si, frame((0.0, ys, th / 2 + tmp.g / 2 + 0.05), up, (0.0, 0.0, 1.0)), "Stone")
            parts.append(st.part())
            parts.append(bezel(st, -th / 2 - 0.25 - tmp.g / 2, 0.35, "Stone bezel"))
            info["stones"].append(("Stone", si, 1))
            info["setting"] = "bezel set in the pendant"
        if sp.get("engraving"):
            info["notes"].append("Engraving: %s (the jeweler or an engraver adds it; it isn't in the 3D model)" %
                                 sp["engraving"])
        top = max(v[1] for p in parts for v in p.v)
        if kind == "bar":
            right = max(v[0] for v in parts[0].v)
            for sgn in (-1, 1):
                parts.append(ring_part("Jump ring", (sgn * (right + 0.8), 0.0, 0.0), (0.0, 0.0, 1.0), 1.4, 0.35))
            hook = None
        else:
            parts.append(ring_part("Jump ring", (0.0, top + 1.5 - 0.9, 0.0), (1.0, 0.0, 0.0), 1.5, 0.35))
            hook = (0.0, top + 1.5 - 0.9, 0.0)
        info["min_metal"].append(("jump ring wire", 0.7))
    # the chain, for the pictures
    length = str(sp.get("chain") or "18 in")
    info["chain"] = length
    if hook:
        hy, hz = hook[1] + 0.2, hook[2]
        for sgn in (-1, 1):
            parts += chain([(sgn * 0.2, hy, hz), (sgn * 3.5, hy + 1.2, hz - 0.3), (sgn * 9.0, hy + 9.0, hz - 1.2),
                            (sgn * 14.0, hy + 24.0, hz - 2.5)])
    else:
        right = max(v[0] for p in parts for v in p.v if p.name == "Jump ring")
        for sgn in (-1, 1):
            parts += chain([(sgn * (right - 0.3), 0.2, 0.0), (sgn * (right + 3), 2.0, -0.3),
                            (sgn * (right + 9), 12.0, -1.2), (sgn * (right + 14), 26.0, -2.5)])
    info["notes"].append("The chain is in the pictures only: buy it separately (%s), or ask the jeweler for one." %
                         length)
    solid = [p for p in parts if p.kind != "chain"]
    lo = [min(v[i] for p in solid for v in p.v) for i in range(3)]
    hi = [max(v[i] for p in solid for v in p.v) for i in range(3)]
    info["dims"] = "%s mm tall, %s mm wide, %s mm deep" % (num(hi[1] - lo[1], 1), num(hi[0] - lo[0], 1),
                                                         num(hi[2] - lo[2], 1))
    return parts, finish_info(info, solid)


def build_bracelet(sp):
    piece = sp["piece"]
    cuff = piece == "cuff"
    Wi, Hi = sp["_inside_wh"]
    A, B = Wi / 2.0, Hi / 2.0
    b = sp.get("band") or {}
    kind = profile_name(b.get("profile"), "flat" if cuff else "round")
    w = mmv(b.get("width"), 10.0 if cuff else 3.0)
    t = mmv(b.get("thickness"), 1.6 if cuff else 3.0 if kind == "round" else 2.0)
    prof = band_profile(kind, w, t)
    M = 180
    info = {"piece": piece, "inside_wh": (Wi, Hi), "stones": [], "notes": [],
            "band": "%s mm wide, %s mm thick, %s" % (num(w, 1), num(t, 1),
                                                      {"comfort": "comfort fit", "flat": "flat", "d-shape": "D-shape",
                                                       "knife-edge": "knife edge", "round": "round wire"}[kind]),
            "min_metal": [("bracelet", min(w, t))]}

    def pt(ph):
        return (0.0, A * math.sin(ph), B * math.cos(ph))

    def nrm(ph):
        return unit((0.0, math.sin(ph) / A, math.cos(ph) / B))

    if not cuff:
        parts = [sweep_loop("Bangle", [pt(TAU * i / M) for i in range(M)], (1.0, 0.0, 0.0), prof)]
    else:
        gap = mmv(sp.get("gap"), 26.0)
        gam = math.asin(min(0.95, gap / 2.0 / A))
        ph0, ph1 = -(math.pi - gam), math.pi - gam
        phs = [ph0 + (ph1 - ph0) * i / (M - 1) for i in range(M)]
        cx = sum(a for a, _ in prof) / len(prof)
        cy = sum(b2 for _, b2 in prof) / len(prof)
        r_end = min(w, t) / 2.0
        rings = []
        for k, ph in enumerate(phs):
            q, o = pt(ph), nrm(ph)
            rings.append([(q[0] + a, q[1] + o[1] * bb, q[2] + o[2] * bb) for a, bb in prof])

        def end_rings(ph, direction):
            q, o = pt(ph), nrm(ph)
            tg = unit(sub(pt(ph + direction * 1e-3), q))
            out = []
            for adv, sc in ((0.45, 0.8), (0.8, 0.45)):
                out.append([(q[0] + cx + (a - cx) * sc + tg[0] * r_end * adv,
                             q[1] + o[1] * (cy + (bb - cy) * sc) + tg[1] * r_end * adv,
                             q[2] + o[2] * (cy + (bb - cy) * sc) + tg[2] * r_end * adv) for a, bb in prof])
            apex = (q[0] + cx + tg[0] * r_end, q[1] + o[1] * cy + tg[1] * r_end, q[2] + o[2] * cy + tg[2] * r_end)
            return out, apex

        s_rings, s_apex = end_rings(ph0, -1)
        e_rings, e_apex = end_rings(ph1, 1)
        p = Part("Cuff")
        grid(p, s_rings[::-1] + rings + e_rings, cap0=s_apex, cap1=e_apex)
        parts = [orient(p)]
        info["gap"] = gap
    if sp.get("stones"):
        s = sp["stones"] if isinstance(sp["stones"], dict) else {}
        count = int(s.get("count", 5))
        si = stone_info({"shape": s.get("shape", "round"), "mm": s.get("mm", min(w - 1.0, 3.0)),
                         "carat": s.get("carat"), "gem": s.get("gem", "diamond")})
        R = (A + B) / 2.0 + t
        step = (si["L"] + 1.4) / R
        for k in range(count):
            ph = (k - (count - 1) / 2.0) * step
            q, o = pt(ph), nrm(ph)
            tmp = Stone(si, frame((0, 0, 0), (1.0, 0.0, 0.0), o))
            c = add(q, mul(o, t + tmp.g / 2 + 0.12))
            st = Stone(si, frame(c, (1.0, 0.0, 0.0), o), "Stone %d" % (k + 1))
            parts.append(st.part())
            parts.append(bezel(st, -0.55 - tmp.g / 2, 0.4, "Stone %d bezel" % (k + 1)))
        info["stones"].append(("Stones", si, count))
        info["setting"] = "bezel set along the top"
    if sp.get("engraving"):
        info["notes"].append("Engraving: %s (added by the jeweler; not in the 3D model)" % sp["engraving"])
    return parts, finish_info(info, parts)


PIECES = {"ring": "ring", "engagement ring": "ring", "solitaire": "ring", "band": "band", "wedding band": "band",
          "wedding ring": "band", "eternity": "band", "eternity band": "band", "signet": "signet",
          "signet ring": "signet", "pendant": "pendant", "necklace": "pendant", "bangle": "bangle",
          "bracelet": "bangle", "cuff": "cuff"}


def normalise(sp, size=None):
    """Fills in a design's defaults and reads its size. Returns a copy."""
    sp = json.loads(json.dumps(sp))
    piece = PIECES.get(str(sp.get("piece", "ring")).lower().strip())
    if not piece:
        die("Don't know the piece '%s'. Known: ring, band, signet, pendant, bangle, cuff." % sp.get("piece"))
    if piece == "ring" and not sp.get("stone"):
        piece = "band"
    sp["piece"] = piece
    sp["metal"] = metal_name(sp.get("metal"))
    sp["name"] = sp.get("name") or piece.title()
    if size:
        sp["size"] = size
    if piece in ("ring", "band", "signet"):
        sp["_size_set"] = bool(sp.get("size"))
        d, how = ring_inside(sp.get("size") or "US 6.5")
        sp["_inside"], sp["_size_read"] = d, how
    elif piece in ("bangle", "cuff"):
        sp["_size_set"] = bool(sp.get("size"))
        sp["_inside_wh"] = bangle_inside(sp.get("size"), piece == "cuff")
    if isinstance(sp.get("stone"), dict) or isinstance(sp.get("stone"), str):
        stone_info(sp["stone"])
    return sp


def build(sp):
    if sp["piece"] in ("ring", "band", "signet"):
        parts, info = build_ring(sp)
    elif sp["piece"] == "pendant":
        parts, info = build_pendant(sp)
    else:
        parts, info = build_bracelet(sp)
    info["name"], info["metal"] = sp["name"], sp["metal"]
    dens = METALS[sp["metal"]][0]
    info["grams"] = info["metal_mm3"] * dens / 1000.0
    return parts, info


def check(parts, sp, info):
    """The checks a jeweler or a printer would make. Returns (lines, all good)."""
    solid = [p for p in parts if p.kind != "chain"]
    bad = [p.name for p in solid if not closed(p)]
    neg = [p.name for p in solid if volume(p) <= 0]
    out, ok = [], not bad and not neg
    out.append(row("CLOSED", "every part is a closed solid (%d parts, %d triangles)" % (
        len(solid), sum(len(p.f) for p in solid)) if not bad else "NOT CLOSED: %s" % ", ".join(bad[:6])))
    if neg:
        out.append(row("INSIDE OUT", ", ".join(neg[:6])))
    if sp["piece"] in ("ring", "band", "signet"):
        r_in = info["inside"] / 2.0
        band = [p for p in solid if p.name == "Band"][0]
        hw = max(abs(v[0]) for v in band.v) + 2.0
        r_min = min(math.hypot(v[1], v[2]) for p in solid for v in p.v if abs(v[0]) <= hw)
        fine = r_min >= r_in - 0.01
        ok = ok and fine
        out.append(row("FITS", "%s, measured on the model" % size_text(info["inside"]) if fine
                       else "SOMETHING POKES IN: %s mm inside where it should be %s" % (num(2 * r_min),
                                                                                        num(info["inside"]))))
        out.append(row("FINGER", "nothing pokes into the finger" if fine else "a part reaches inside the ring"))
        out.append(row("HEIGHT", "the top is %s mm above the finger" % num(info["height"], 1)))
    elif sp["piece"] in ("bangle", "cuff"):
        A, B = info["inside_wh"][0] / 2.0, info["inside_wh"][1] / 2.0
        e = min((v[1] / A) ** 2 + (v[2] / B) ** 2 for p in solid for v in p.v)
        fine = e >= 0.999
        ok = ok and fine
        out.append(row("FITS", "%s x %s mm inside%s" % (num(2 * A, 1), num(2 * B, 1), ", with a %s mm opening" %
                                                         num(info.get("gap", 0), 1) if info.get("gap") else "")
                       if fine else "SOMETHING POKES IN: a part reaches inside the bracelet"))
    thin = [(n, v) for n, v in info.get("min_metal", []) if v < 0.8]
    out.append(row("THICKNESS", ", ".join("%s %s mm" % (n, num(v, 2)) for n, v in info.get("min_metal", [])) +
                   ("" if not thin else ": %s is thin for everyday wear; ask the jeweler" % thin[0][0])))
    return out, ok


def write_stl(path, parts):
    count = sum(len(p.f) for p in parts)
    with open(path, "wb") as f:
        f.write(b"jewelry.py model, units: millimetres".ljust(80, b" "))
        f.write(struct.pack("<I", count))
        for p in parts:
            v = p.v
            for a, b, c in p.f:
                A, B, C = v[a], v[b], v[c]
                n = unit(cross(sub(B, A), sub(C, A)))
                f.write(struct.pack("<12fH", n[0], n[1], n[2], A[0], A[1], A[2], B[0], B[1], B[2],
                                    C[0], C[1], C[2], 0))
    return count


# ---------------------------------------------------------------- pictures

def png_raw(w, h, n, data):
    """A PNG from raw 8-bit pixels: n is 3 (RGB) or 4 (RGBA)."""
    line = w * n
    raw = b"".join(b"\x00" + bytes(data[y * line:(y + 1) * line]) for y in range(h))

    def chunk(t, body):
        return struct.pack(">I", len(body)) + t + body + struct.pack(">I", zlib.crc32(t + body) & 0xffffffff)

    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6 if n == 4 else 2, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def data_uri(path_or_bytes, mime="image/png"):
    if isinstance(path_or_bytes, (bytes, bytearray)):
        blob = path_or_bytes
    else:
        with open(path_or_bytes, "rb") as f:
            blob = f.read()
    return "data:%s;base64,%s" % (mime, base64.b64encode(blob).decode("ascii"))


TONE = bytes(int(round(255 * (1 - math.exp(-1.35 * (i / 512.0))) ** (1 / 2.2))) for i in range(4096))
_RND = [((k * 2654435761) % 4294967296) / 4294967296.0 for k in range(1, 4098)]
_RND = [(_RND[k] * 7919.0 + _RND[(k * 31) % 4096] * 104729.0) % 1.0 for k in range(4096)]

LIGHTS = [(unit((0.0, 0.80, 0.60)), 2.8, 7.0), (unit((-0.86, 0.30, 0.40)), 2.2, 14.0),
          (unit((0.82, 0.36, -0.45)), 1.8, 12.0), (unit((0.20, 0.05, 1.0)), 0.45, 3.0),
          (unit((0.50, 0.78, 0.38)), 1.6, 60.0), (unit((-0.35, -0.25, 0.90)), 0.9, 22.0)]


def env(rx, ry, rz):
    """The studio the pieces are photographed in, by the direction a reflection goes (camera's view: x right,
    y up, z back towards the camera): a grey room, a dark floor and soft boxes."""
    if ry > 0.04:
        e = 0.09 + 0.16 * ry
    elif ry > -0.04:
        e = 0.025 + 0.065 * ((ry + 0.04) / 0.08)
    else:
        e = 0.025
    if rz > 0.25:
        # a big white card behind the camera, so flat faces look evenly lit
        w = min(1.0, (rz - 0.25) / 0.45)
        w = w * w * (3 - 2 * w)
        e = e * (1 - w) + (0.42 + 0.22 * ry) * w
    for (lx, ly, lz), I, k in LIGHTS:
        d = rx * lx + ry * ly + rz * lz
        if d > 0.5:
            e += I * math.exp(k * (d - 1.0))
    return e


_ENV = []


def env_table():
    """The studio as a 256 x 256 table (octahedral map), so each pixel only looks it up."""
    if not _ENV:
        t = array("d", [0.0]) * 65536
        for j in range(256):
            v = (j + 0.5) / 128.0 - 1.0
            for i in range(256):
                u = (i + 0.5) / 128.0 - 1.0
                z = 1.0 - abs(u) - abs(v)
                x, y = u, v
                if z < 0:
                    x, y = (1 - abs(v)) * (1 if u >= 0 else -1), (1 - abs(u)) * (1 if v >= 0 else -1)
                n = math.sqrt(x * x + y * y + z * z)
                t[j * 256 + i] = env(x / n, y / n, z / n)
        _ENV.append(t)
    return _ENV[0]


def look(back, up):
    b = unit(back)
    r = unit(cross(up, b))
    return r, cross(b, r), b


VIEWS = {
    # name: (camera from, camera up, perspective, cut away what the body hides)
    "ring": {"product": (lambda: (math.cos(math.radians(15)) * math.cos(math.radians(32)),
                                  math.cos(math.radians(15)) * math.sin(math.radians(32)), math.sin(math.radians(15))),
                         (0.0, 0.0, 1.0), True, False),
             "top": ((0.0, 0.0, 1.0), (1.0, 0.0, 0.0), False, True),
             "front": ((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), False, False),
             "side": ((0.0, -1.0, 0.0), (0.0, 0.0, 1.0), False, False)},
    "pendant": {"product": (lambda: (math.sin(math.radians(-24)) * math.cos(math.radians(14)), math.sin(math.radians(14)),
                                     math.cos(math.radians(-24)) * math.cos(math.radians(14))), (0.0, 1.0, 0.0), True, False),
                "top": ((0.0, 0.0, 1.0), (0.0, 1.0, 0.0), False, False),
                "side": ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), False, False)},
}
VIEWS["bangle"] = VIEWS["ring"]


def view_of(piece, name):
    v = VIEWS["ring" if piece in ("ring", "band", "signet") else "pendant" if piece == "pendant" else "bangle"]
    frm, up, persp, cut = v[name if name in v else "front" if name == "side" else "product"]
    return (frm() if callable(frm) else frm), up, persp, cut


class Shot(object):
    """One picture of a piece: where every triangle lands, and what colour each bit is."""

    def __init__(self, parts, piece, view, size=640, ss=2, pxmm=None, bg=True, metal=None, keep_chain=True):
        self.piece, self.view = piece, view
        frm, up, self.persp, cut = view_of(piece, view)
        R, U, B = look(frm, up)
        self.axes = (R, U, B)
        tris = []
        for pi, p in enumerate(parts):
            if p.kind == "chain" and not keep_chain:
                continue
            for f in p.f:
                if cut:
                    zc = (p.v[f[0]][2] + p.v[f[1]][2] + p.v[f[2]][2]) / 3.0
                    if zc < -0.05:
                        continue
                tris.append((pi, f))
        self.parts, self.tris = parts, tris
        solid = [p for p in parts if p.kind != "chain"] or parts
        lo = [min(v[i] for p in solid for v in p.v) for i in range(3)]
        hi = [max(v[i] for p in solid for v in p.v) for i in range(3)]
        centre = tuple((a + b) / 2.0 for a, b in zip(lo, hi))
        if piece == "pendant" and view == "top":
            centre = (0.0, 0.0, 0.0)
        extent = max(b - a for a, b in zip(lo, hi))
        self.D = extent * 4.5 if self.persp else 1000.0
        self.c = centre
        W = H = size * ss
        self.W, self.H, self.ss, self.size = W, H, ss, size

        def cam(v):
            d = (v[0] - centre[0], v[1] - centre[1], v[2] - centre[2])
            x, y, z = dot(d, R), dot(d, U), dot(d, B)
            if self.persp:
                k = self.D / (self.D - z)
                return x * k, y * k, self.D - z
            return x, y, self.D - z

        self.cams = [[cam(v) for v in p.v] for p in parts]
        if pxmm:
            f = pxmm * ss
            ox, oy = W / 2.0, H / 2.0
        else:
            pts = [q for p, cs in zip(parts, self.cams) if p.kind != "chain" for q in cs] or \
                [q for cs in self.cams for q in cs]
            x0, x1 = min(q[0] for q in pts), max(q[0] for q in pts)
            y0, y1 = min(q[1] for q in pts), max(q[1] for q in pts)
            f = min(W * 0.84 / max(x1 - x0, 1e-6), H * 0.80 / max(y1 - y0, 1e-6))
            ox = W / 2.0 - f * (x0 + x1) / 2.0
            oy = H / 2.0 + f * (y0 + y1) / 2.0 + (H * 0.03 if self.persp and piece != "pendant" else 0.0)
        self.f, self.ox, self.oy = f, ox, oy
        self.pxmm = f / ss
        self.metal = tuple(c ** 2.2 for c in (METALS[metal][3] if metal else (0.9, 0.9, 0.92)))
        self.bg = bg

    def screen(self, p):
        """Where a model point lands in the finished picture (pixels)."""
        R, U, B = self.axes
        d = (p[0] - self.c[0], p[1] - self.c[1], p[2] - self.c[2])
        x, y, z = dot(d, R), dot(d, U), dot(d, B)
        k = self.D / (self.D - z) if self.persp else 1.0
        return (self.ox + self.f * x * k) / self.ss, (self.oy - self.f * y * k) / self.ss

    def render(self):
        W, H, f, ox, oy = self.W, self.H, self.f, self.ox, self.oy
        N = W * H
        zb = array("d", [1e18]) * N
        tid = array("i", [-1]) * N
        R, U, B = self.axes
        T = []
        for pi, (a, b, c) in self.tris:
            cs = self.cams[pi]
            (X0, Y0, z0), (X1, Y1, z1), (X2, Y2, z2) = cs[a], cs[b], cs[c]
            x0, y0 = ox + f * X0, oy - f * Y0
            x1, y1 = ox + f * X1, oy - f * Y1
            x2, y2 = ox + f * X2, oy - f * Y2
            area = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if area > -1e-9:
                continue
            A1, B1 = (y2 - y0) / area, -(x2 - x0) / area
            C1 = -A1 * x0 - B1 * y0
            A2, B2 = -(y1 - y0) / area, (x1 - x0) / area
            C2 = -A2 * x0 - B2 * y0
            A0, B0, C0 = -A1 - A2, -B1 - B2, 1.0 - C1 - C2
            Az = A1 * (z1 - z0) + A2 * (z2 - z0)
            Bz = B1 * (z1 - z0) + B2 * (z2 - z0)
            Cz = z0 + C1 * (z1 - z0) + C2 * (z2 - z0)
            t = len(T)
            T.append((pi, a, b, c, A1, B1, C1, A2, B2, C2))
            ya = max(0, int(math.ceil(min(y0, y1, y2) - 0.5)))
            yb = min(H - 1, int(math.floor(max(y0, y1, y2) - 0.5)))
            xlo = max(0.0, min(x0, x1, x2) - 1)
            xhi = min(W - 1.0, max(x0, x1, x2) + 1)
            for y in range(ya, yb + 1):
                py = y + 0.5
                lo, hi = xlo, xhi
                for A, Bc, C in ((A0, B0, C0), (A1, B1, C1), (A2, B2, C2)):
                    r = Bc * py + C
                    if A > 1e-12:
                        v = -r / A
                        if v > lo:
                            lo = v
                    elif A < -1e-12:
                        v = -r / A
                        if v < hi:
                            hi = v
                    elif r < 0:
                        hi = -1.0
                xs = int(math.ceil(lo - 0.5))
                xe = int(math.floor(hi - 0.5))
                if xs < 0:
                    xs = 0
                if xe > W - 1:
                    xe = W - 1
                if xs > xe:
                    continue
                z = Az * (xs + 0.5) + Bz * py + Cz
                i = y * W + xs
                for _ in range(xe - xs + 1):
                    if z < zb[i]:
                        zb[i] = z
                        tid[i] = t
                    z += Az
                    i += 1
        return self.shade(tid, T)

    def corner_normals(self):
        """Smooth normals for metal (creases over about 40 degrees stay sharp), flat ones for stones."""
        out = []
        cos_c = math.cos(math.radians(40))
        for p in self.parts:
            fn = [unit(cross(sub(p.v[b], p.v[a]), sub(p.v[c], p.v[a]))) for a, b, c in p.f]
            if p.kind == "stone":
                out.append(None)
                continue
            inc = [[] for _ in p.v]
            for k, (a, b, c) in enumerate(p.f):
                inc[a].append(k)
                inc[b].append(k)
                inc[c].append(k)
            cn = {}
            for k, face in enumerate(p.f):
                n0 = fn[k]
                for vi in face:
                    sx = sy = sz = 0.0
                    for j in inc[vi]:
                        m = fn[j]
                        if m[0] * n0[0] + m[1] * n0[1] + m[2] * n0[2] > cos_c:
                            sx += m[0]
                            sy += m[1]
                            sz += m[2]
                    cn[(k, vi)] = unit((sx, sy, sz))
            out.append((fn, cn, {face: k for k, face in enumerate(p.f)}))
        return out

    def shade(self, tid, T):
        W, H, f, ox, oy, ss = self.W, self.H, self.f, self.ox, self.oy, self.ss
        R, U, B = self.axes
        normals = self.corner_normals()
        tone, rnd = TONE, _RND

        def to_cam(n):
            return (dot(n, R), dot(n, U), dot(n, B))

        fr, fg, fb = self.metal
        # per triangle: what the shader needs
        TT = [None] * len(T)
        stones = {}
        for t, (pi, a, b, c, A1, B1, C1, A2, B2, C2) in enumerate(T):
            p = self.parts[pi]
            if p.kind == "stone":
                st = p.stone
                gem = GEMS[st.gem]
                key = stones.setdefault(pi, len(stones) * 977)
                ex, ey, ez = st.fr[1], st.fr[2], st.fr[3]
                n = unit(cross(sub(p.v[b], p.v[a]), sub(p.v[c], p.v[a])))
                nl = (dot(n, ex), dot(n, ey), dot(n, ez))
                h = (key + int((nl[0] + 2) * 23) * 131 + int((nl[1] + 2) * 23) * 17 + int((nl[2] + 2) * 23) * 7) % 4096
                o = st.fr[0]
                loc = [(dot(sub(p.v[q], o), ex) / (st.L / 2.0), dot(sub(p.v[q], o), ey) / (st.W / 2.0)) for q in (a, b, c)]
                nc = to_cam(n)
                TT[t] = (1, A1, B1, C1, A2, B2, C2, loc[0][0], loc[0][1], loc[1][0] - loc[0][0], loc[1][1] - loc[0][1],
                         loc[2][0] - loc[0][0], loc[2][1] - loc[0][1], nc, h, gem, nl[2])
            else:
                fn, cn, fidx = normals[pi]
                k = fidx[(a, b, c)]
                n0, n1, n2 = to_cam(cn[(k, a)]), to_cam(cn[(k, b)]), to_cam(cn[(k, c)])
                TT[t] = (0, A1, B1, C1, A2, B2, C2, n0[0], n0[1], n0[2], n1[0] - n0[0], n1[1] - n0[1], n1[2] - n0[2],
                         n2[0] - n0[0], n2[1] - n0[1], n2[2] - n0[2])
        N = W * H
        rgb = bytearray(N * 3)
        persp = self.persp
        last = -2
        kind = 0
        ENV = env_table()
        sqrt, atan2 = math.sqrt, math.atan2
        covered = [i for i, t in enumerate(tid) if t >= 0]
        self.covered = covered
        vx, vy, vz = 0.0, 0.0, 1.0
        fD = f * self.D
        for i in covered:
            t = tid[i]
            if t != last:
                last = t
                data = TT[t]
                kind = data[0]
                if kind == 0:
                    (_, A1, B1, C1, A2, B2, C2, n0x, n0y, n0z, d1x, d1y, d1z, d2x, d2y, d2z) = data
                else:
                    (_, A1, B1, C1, A2, B2, C2, u0, v0, du1, dv1, du2, dv2, sn, h, gem, up) = data
                    (cr, cg, cb), spark = gem[1], gem[2]
                    lum = cr * 0.3 + cg * 0.55 + cb * 0.15
                    snx, sny, snz = sn
            y, x = divmod(i, W)
            x += 0.5
            y += 0.5
            if persp:
                vx, vy = (ox - x) / fD, (y - oy) / fD
                il = 1.0 / sqrt(vx * vx + vy * vy + 1.0)
                vx, vy, vz = vx * il, vy * il, il
            w1 = A1 * x + B1 * y + C1
            w2 = A2 * x + B2 * y + C2
            if kind == 0:
                nx = n0x + w1 * d1x + w2 * d2x
                ny = n0y + w1 * d1y + w2 * d2y
                nz = n0z + w1 * d1z + w2 * d2z
                il = 1.0 / sqrt(nx * nx + ny * ny + nz * nz)
                nx, ny, nz = nx * il, ny * il, nz * il
                d = nx * vx + ny * vy + nz * vz
                if d < 0.0:
                    d = 0.0
                rx, ry, rz = 2 * d * nx - vx, 2 * d * ny - vy, 2 * d * nz - vz
                sm = (rx if rx > 0 else -rx) + (ry if ry > 0 else -ry) + (rz if rz > 0 else -rz)
                px, py = rx / sm, ry / sm
                if rz < 0:
                    px, py = ((1 - (py if py > 0 else -py)) * (1 if px >= 0 else -1),
                              (1 - (px if px > 0 else -px)) * (1 if py >= 0 else -1))
                e = ENV[int((py + 1) * 127.99) * 256 + int((px + 1) * 127.99)]
                k = 0.2 * (1.0 - d) ** 5
                r = e * (fr + (1 - fr) * k) + 0.015 * fr
                g = e * (fg + (1 - fg) * k) + 0.015 * fg
                b = e * (fb + (1 - fb) * k) + 0.015 * fb
            else:
                u = u0 + w1 * du1 + w2 * du2
                v = v0 + w1 * dv1 + w2 * dv2
                d = snx * vx + sny * vy + snz * vz
                if d < 0.0:
                    d = 0.0
                rx, ry, rz = 2 * d * snx - vx, 2 * d * sny - vy, 2 * d * snz - vz
                sm = (rx if rx > 0 else -rx) + (ry if ry > 0 else -ry) + (rz if rz > 0 else -rz)
                px, py = rx / sm, ry / sm
                if rz < 0:
                    px, py = ((1 - (py if py > 0 else -py)) * (1 if px >= 0 else -1),
                              (1 - (px if px > 0 else -px)) * (1 if py >= 0 else -1))
                refl = ENV[int((py + 1) * 127.99) * 256 + int((px + 1) * 127.99)]
                sector = int((atan2(v, u) / TAU + 1.0) * 16) & 15
                ring = int(sqrt(u * u + v * v) * 3.2)
                q = rnd[(h + sector * 389 + ring * 1291) % 4096]
                if q < 0.30:
                    val = 0.04 + 0.08 * q
                elif q < 0.72:
                    val = 0.35 + 0.5 * (q - 0.30)
                else:
                    val = 1.1 + 2.6 * (q - 0.72) * spark
                if lum > 0.85:
                    r = g = b = val
                    if q > 0.93:
                        hue = rnd[(h * 7 + sector) % 4096] * 6.0
                        k = int(hue)
                        fpart = hue - k
                        tint = [(1, fpart, 0), (1 - fpart, 1, 0), (0, 1, fpart), (0, 1 - fpart, 1), (fpart, 0, 1),
                                (1, 0, 1 - fpart)][k % 6]
                        r = val * (0.55 + 0.45 * tint[0])
                        g = val * (0.55 + 0.45 * tint[1])
                        b = val * (0.55 + 0.45 * tint[2])
                    r *= cr
                    g *= cg
                    b *= cb
                else:
                    w = max(0.0, val - 1.0) * 0.35
                    r = cr * val * 0.9 + w
                    g = cg * val * 0.9 + w
                    b = cb * val * 0.9 + w
                kf = 0.04 + 0.5 * (1.0 - d) ** 5
                r += refl * kf
                g += refl * kf
                b += refl * kf
            j = i * 3
            r = int(r * 512)
            g = int(g * 512)
            b = int(b * 512)
            rgb[j] = tone[r if r < 4095 else 4095]
            rgb[j + 1] = tone[g if g < 4095 else 4095]
            rgb[j + 2] = tone[b if b < 4095 else 4095]
        return self.finish(tid, rgb)

    def finish(self, tid, rgb):
        """Down to the finished size (smooth edges), over the background or see-through."""
        W, ss, size = self.W, self.ss, self.size
        n = ss * ss
        bgfill = self.bg
        shadow = None
        if bgfill:
            rows = []
            for Y in range(size):
                k = Y / float(size)
                rows.append(bytes((int(246 - 14 * k), int(244 - 14 * k), int(241 - 12 * k), 255)) * size)
            out = bytearray(b"".join(rows))
            shadow = self.shadow_spot()
        else:
            out = bytearray(size * size * 4)
        cov_ = self.covered
        if not cov_:
            return out
        ys = cov_[0] // W, cov_[-1] // W
        xs = min(i % W for i in cov_[::7] + cov_[-1:]), max(i % W for i in cov_[::7] + cov_[-1:])
        X0, X1 = max(0, xs[0] // ss - 2), min(size - 1, xs[1] // ss + 2)
        Y0, Y1 = max(0, ys[0] // ss - 1), min(size - 1, ys[1] // ss + 1)
        if shadow:
            sx0, sy0, sx1, sy1 = shadow[1]
            sf = shadow[0]
            for Y in range(max(0, sy0), min(size, sy1)):
                for X in range(max(0, sx0), min(size, sx1)):
                    o = (Y * size + X) * 4
                    s = sf(X, Y)
                    out[o] = int(out[o] * s)
                    out[o + 1] = int(out[o + 1] * s)
                    out[o + 2] = int(out[o + 2] * s)
        for Y in range(Y0, Y1 + 1):
            for X in range(X0, X1 + 1):
                cov = 0
                sr = sg = sb = 0
                base = Y * ss * W + X * ss
                for i in ((base, base + 1, base + W, base + W + 1) if ss == 2 else (base,) if ss == 1 else
                          [base + dy * W + dx for dy in range(ss) for dx in range(ss)]):
                    if tid[i] >= 0:
                        cov += 1
                        j = i * 3
                        sr += rgb[j]
                        sg += rgb[j + 1]
                        sb += rgb[j + 2]
                if not cov:
                    continue
                o = (Y * size + X) * 4
                if bgfill:
                    br, bg_, bb = out[o], out[o + 1], out[o + 2]
                    out[o] = int((sr + br * (n - cov)) / n)
                    out[o + 1] = int((sg + bg_ * (n - cov)) / n)
                    out[o + 2] = int((sb + bb * (n - cov)) / n)
                    out[o + 3] = 255
                else:
                    out[o] = sr // cov
                    out[o + 1] = sg // cov
                    out[o + 2] = sb // cov
                    out[o + 3] = cov * 255 // n
        return out

    def shadow_spot(self):
        if self.piece == "pendant" or self.view != "product":
            return None
        solid = [p for p in self.parts if p.kind != "chain"]
        zmin = min(v[2] for p in solid for v in p.v)
        ymax = max(abs(v[1]) for p in solid for v in p.v)
        xmax = max(abs(v[0]) for p in solid for v in p.v)
        cx, cy = self.screen((0.0, 0.0, zmin))
        ax = abs(self.screen((0.0, ymax, zmin))[0] - cx) + abs(self.screen((xmax, 0.0, zmin))[0] - cx)
        ax = max(ax, 8.0) * 0.95
        ay = max(abs(self.screen((xmax, 0.0, zmin))[1] - cy), abs(self.screen((0.0, ymax, zmin))[1] - cy), ax * 0.08)

        def s(X, Y):
            dx, dy = (X - cx) / ax, (Y - cy) / (ay * 1.1)
            return 1.0 - 0.42 * math.exp(-(dx * dx + dy * dy) * 2.2)
        return s, (int(cx - 2 * ax), int(cy - 2.2 * ay), int(cx + 2 * ax) + 1, int(cy + 2.2 * ay) + 1)


def picture(parts, sp, view, path, size=640, ss=2, pxmm=None, bg=True):
    shot = Shot(parts, sp["piece"], view, size, ss, pxmm, bg, sp["metal"])
    px = shot.render()
    with open(path, "wb") as f:
        f.write(png_raw(size, size, 4, px))
    return shot


def top_picture(parts, sp, path):
    """The see-through picture from above, for putting it on a photo: returns where the middle of the finger,
    wrist or neck is in it, and its pixels per mm."""
    piece = sp["piece"]
    frm, up, persp, cut = view_of(piece, "top")
    R, U, B = look(frm, up)
    keep = [p for p in parts if p.kind != "chain"]
    solid_v = [v for p in keep for v in p.v if not cut or v[2] > -0.05]
    lo = [min(v[i] for v in solid_v) for i in range(3)]
    hi = [max(v[i] for v in solid_v) for i in range(3)]
    c = tuple((a + b) / 2.0 for a, b in zip(lo, hi))
    if piece == "pendant":
        c = (0.0, 0.0, 0.0)
    span = max(max(abs(dot(sub(v, c), R)), abs(dot(sub(v, c), U))) for v in solid_v)
    if piece == "pendant":
        span = max(span, (hi[1] - lo[1]) * 0.5 + 26.0)
    pxmm = min(24.0, 860.0 / (2 * span * 1.06))
    size = int(2 * span * 1.06 * pxmm) + 6
    shot = Shot(parts, piece, "top", size, 1, pxmm, False, sp["metal"])
    px = shot.render()
    if piece == "pendant":
        # the chain fades out above the pendant
        top_y = max(v[1] for p in parts if p.kind != "chain" for v in p.v)
        y_fade0 = shot.screen((0.0, top_y + 8.0, 0.0))[1]
        y_fade1 = shot.screen((0.0, top_y + 24.0, 0.0))[1]
        for Y in range(size):
            if Y < y_fade0:
                k = max(0.0, min(1.0, (Y - y_fade1) / max(1.0, y_fade0 - y_fade1)))
                for X in range(size):
                    o = (Y * size + X) * 4 + 3
                    if px[o]:
                        px[o] = int(px[o] * k)
    with open(path, "wb") as f:
        f.write(png_raw(size, size, 4, px))
    ax, ay = shot.screen((0.0, 0.0, 0.0))
    return {"pxmm": pxmm, "ax": ax, "ay": ay, "size": size}


# ---------------------------------------------------------------- pages

CSS = """
*{box-sizing:border-box}
body{margin:0;background:#f5f2ee;color:#1c1a18;font:16px/1.5 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif}
main{max-width:1120px;margin:0 auto;padding:28px 20px 60px}
h1{font-size:30px;margin:0 0 4px;letter-spacing:-.015em}
h2{font-size:19px;margin:0 0 6px}
.sub{color:#6d665e;margin:0 0 22px}
.card{background:#fff;border-radius:16px;padding:18px;box-shadow:0 1px 3px rgba(0,0,0,.08);margin:0 0 18px}
.row{display:flex;gap:12px;flex-wrap:wrap;align-items:center}
button,.btn{font:inherit;font-size:14px;border:1px solid #d9d2c9;background:#fff;color:#1c1a18;border-radius:999px;
padding:7px 15px;cursor:pointer;text-decoration:none;display:inline-block}
button.on,.btn.main{background:#1c1a18;color:#fff;border-color:#1c1a18}
.k{color:#6d665e;font-size:12px;text-transform:uppercase;letter-spacing:.07em;font-weight:700}
.muted{color:#6d665e;font-size:14px}
table{border-collapse:collapse;width:100%}td{padding:5px 0;border-bottom:1px solid #eee;vertical-align:top;font-size:14px}
td:first-child{color:#6d665e;width:34%;padding-right:10px}
"""


def esc(t):
    return html.escape(str(t), quote=True)


def spec_rows(sp, info):
    rows = [("Piece", {"ring": "Ring", "band": "Band", "signet": "Signet ring", "pendant": "Pendant",
                       "bangle": "Bangle", "cuff": "Cuff"}[sp["piece"]]), ("Metal", sp["metal"])]
    if sp["piece"] in ("ring", "band", "signet"):
        rows.append(("Size", size_text(info["inside"]) + ("" if sp.get("_size_set") else " (a guess: measure)")))
    elif sp["piece"] in ("bangle", "cuff"):
        w, h = info["inside_wh"]
        rows.append(("Inside", "%s x %s mm%s" % (num(w, 1), num(h, 1), ", %s mm opening" % num(info["gap"], 1)
                                                 if info.get("gap") else "")))
    if info.get("band"):
        rows.append(("Band" if sp["piece"] in ("ring", "band", "signet") else "Shape", info["band"]))
    if info.get("face"):
        rows.append(("Face", info["face"]))
    if info.get("shape_words") and sp["piece"] == "pendant":
        rows.append(("Pendant", info["shape_words"]))
    if info.get("dims"):
        rows.append(("Size", info["dims"]))
    for label, st, n in info["stones"]:
        rows.append((label, stone_words(st, n)))
    if info.get("setting"):
        rows.append(("Setting", info["setting"]))
    if info.get("pave"):
        rows.append(("Pave", info["pave"]))
    if sp.get("finish"):
        rows.append(("Finish", sp["finish"]))
    if sp.get("engraving"):
        rows.append(("Engraving", sp["engraving"]))
    if info.get("chain"):
        rows.append(("Chain", info["chain"] + " (bought separately)"))
    rows.append(("Metal weight", "about %s g in %s" % (num(info["grams"], 2), sp["metal"])))
    return rows


def table(rows):
    return "<table>%s</table>" % "".join("<tr><td>%s</td><td>%s</td></tr>" % (esc(a), esc(b)) for a, b in rows)


def write_gallery(folder, items, title, note):
    cards = []
    for k, it in enumerate(items):
        cards.append("""<div class="card d"><div class="k">Design %d</div><h2>%s</h2>
<img class="hero" src="%s" alt="">
<div class="row" style="align-items:flex-start;gap:16px;margin-top:10px">
<div class="top"><img src="%s" alt=""><div class="muted" style="text-align:center">From above</div></div>
<div style="flex:1;min-width:220px">%s<p class="muted" style="margin:10px 0 0">%s</p></div></div></div>""" % (
            k + 1, esc(it["sp"]["name"]), esc(os.path.basename(it["product"])), esc(os.path.basename(it["top"])),
            table(spec_rows(it["sp"], it["info"])), esc(it["sp"].get("why", ""))))
    page = """<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>%s</title><style>%s
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:18px}
.d .hero{width:100%%;border-radius:12px;display:block;margin-top:8px;background:#f3f0eb}
.top{width:140px;background:radial-gradient(#e9c9ad,#d6a988);border-radius:12px;padding:6px}
.top img{width:100%%;display:block}
</style></head><body><main>
<h1>%s</h1><p class="sub">%s</p>
<div class="grid">%s</div>
<div class="card"><div class="k">Next</div>
<p style="margin:6px 0 0">Tell Claude which one you like ("use 2"), or what to change. Then:
<b>/on-my-hand</b> puts all of them on a photo of your hand, <b>/3d-maker</b> makes the 3D files,
<b>/fair-price</b> works out what it should cost, and <b>/jeweler-order</b> writes the order.</p></div>
<p class="muted">Pictures made on your computer from the 3D model of each design, at your size. The metal weights
come from the same models.</p>
</main></body></html>""" % (esc(title), CSS, esc(title), esc(note), "".join(cards))
    path = os.path.join(folder, "designs.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    return path


VIEWER = r"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(title)s</title><style>%(css)s
#wrap{position:relative;border-radius:16px;overflow:hidden;background:radial-gradient(circle at 50%% 40%%,#fbfaf8,#e6e1da);height:min(72vh,640px);touch-action:none}
canvas{width:100%%;height:100%%;display:block;cursor:grab}
#hint{position:absolute;left:14px;bottom:10px;color:#857d73;font-size:13px}
#nogl{display:none;padding:40px;text-align:center}
</style></head><body><main>
<h1>%(title)s</h1><p class="sub">%(sub)s</p>
<div id="wrap"><canvas id="c"></canvas><div id="hint">Drag to turn it · scroll or pinch to zoom · double-click to reset</div>
<div id="nogl">This browser can't show 3D here. The pictures and the STL files are in the same folder.</div></div>
<div class="card" style="margin-top:18px"><div class="row" style="justify-content:space-between">
<div><div class="k">3D files (millimetres)</div>%(files)s</div>
<div class="row"><button id="spin" class="on">Turning</button><button id="hide">Hide the stones</button></div></div>
<div style="margin-top:12px">%(rows)s</div></div>
<p class="muted">%(notes)s</p>
</main>
<script>
const M=%(mesh)s;
function b64(s){const b=atob(s),u=new Uint8Array(b.length);for(let i=0;i<b.length;i++)u[i]=b.charCodeAt(i);return u.buffer}
const cv=document.getElementById('c');
const gl=cv.getContext('webgl',{antialias:true,premultipliedAlpha:false,alpha:true,preserveDrawingBuffer:true});
if(!gl){document.getElementById('nogl').style.display='block';cv.style.display='none'}else{
const pos=new Int16Array(b64(M.pos)),nor=new Int8Array(b64(M.nor)),col=new Uint8Array(b64(M.col));
const n=pos.length/3;
const vs=`attribute vec3 p;attribute vec3 q;attribute vec4 c;uniform mat3 R;uniform vec3 S;uniform vec3 O;uniform float Z,A,K;
varying vec3 vn;varying vec4 vc;varying vec3 vp;varying vec3 on;
void main(){vec3 w=p*S+O;vec3 e=R*w;vp=e;vn=R*normalize(q);on=normalize(q);vc=c;float d=Z-e.z;
gl_Position=vec4(e.x*A*K/d,e.y*K/d,-(e.z)/(Z*4.0),1.0);}`;
const fs=`precision highp float;varying vec3 vn;varying vec4 vc;varying vec3 vp;varying vec3 on;uniform float Z;uniform float H;
float L(vec3 r,vec3 l,float I,float k){float d=dot(r,normalize(l));return d>0.5?I*exp(k*(d-1.0)):0.0;}
float env(vec3 r){float e=r.y>0.04?0.09+0.16*r.y:(r.y>-0.04?0.025+0.065*((r.y+0.04)/0.08):0.025);
float w=smoothstep(0.25,0.7,r.z);e=mix(e,0.42+0.22*r.y,w);
e+=L(r,vec3(0.0,0.8,0.6),2.8,7.0)+L(r,vec3(-0.86,0.3,0.4),2.2,14.0)+L(r,vec3(0.82,0.36,-0.45),1.8,12.0)
+L(r,vec3(0.2,0.05,1.0),0.45,3.0)+L(r,vec3(0.5,0.78,0.38),1.6,60.0)+L(r,vec3(-0.35,-0.25,0.9),0.9,22.0);return e;}
float h3(vec3 v){return fract(sin(dot(floor(v*23.0+0.5),vec3(12.9898,78.233,37.719)))*43758.5453);}
vec3 tone(vec3 c){return pow(1.0-exp(-1.35*c),vec3(1.0/2.2));}
void main(){vec3 n=normalize(vn);vec3 v=normalize(vec3(0.0,0.0,Z)-vp);float d=max(dot(n,v),0.0);
vec3 r=reflect(-v,n);vec3 c;
if(vc.a<0.5){vec3 f=pow(vc.rgb,vec3(2.2));float k=0.2*pow(1.0-d,5.0);c=env(r)*(f+(1.0-f)*k)+0.015*f;}
else{if(H>0.5)discard;float q=h3(on);vec3 jit=vec3(h3(on+1.7),h3(on+3.1),h3(on+5.3))-0.5;
vec3 n2=normalize(n+jit*1.6);vec3 r2=reflect(-v,n2);float t=env(r2);
float val=q<0.3?0.05:(q<0.72?0.45*t+0.2:1.0*t+0.4);vec3 g=vc.rgb;float lum=dot(g,vec3(0.3,0.55,0.15));
c=lum>0.85?vec3(val)*g:g*val*0.9+vec3(max(0.0,val-1.0)*0.35);c+=env(r)*(0.04+0.5*pow(1.0-d,5.0));}
gl_FragColor=vec4(tone(c),1.0);}`;
function sh(t,s){const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))throw gl.getShaderInfoLog(o);return o}
const pr=gl.createProgram();gl.attachShader(pr,sh(gl.VERTEX_SHADER,vs));gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,fs));gl.linkProgram(pr);gl.useProgram(pr);
function buf(data,loc,size,type,norm){const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,data,gl.STATIC_DRAW);
const l=gl.getAttribLocation(pr,loc);gl.enableVertexAttribArray(l);gl.vertexAttribPointer(l,size,type,norm,0,0)}
buf(pos,'p',3,gl.SHORT,true);buf(nor,'q',3,gl.BYTE,true);buf(col,'c',4,gl.UNSIGNED_BYTE,true);
const U=k=>gl.getUniformLocation(pr,k);
gl.uniform3fv(U('S'),M.scale);gl.uniform3fv(U('O'),M.offset);gl.uniform1f(U('K'),1.45*M.dist/M.ext);gl.enable(gl.DEPTH_TEST);
let yaw=M.yaw,pitch=M.pitch,zoom=1,spin=true,hide=0,drag=null,pts=new Map(),last=performance.now();
function mat(){const cy=Math.cos(yaw),sy=Math.sin(yaw),cp=Math.cos(pitch),sp=Math.sin(pitch);
const b=M.base;// model to "standing" frame, then yaw about up, then pitch
const r=[cy,0,-sy, 0,1,0, sy,0,cy];const p=[1,0,0, 0,cp,sp, 0,-sp,cp];
const mul=(a,c)=>{const o=[];for(let i=0;i<3;i++)for(let j=0;j<3;j++){o[j*3+i]=a[i]*c[j*3]+a[3+i]*c[j*3+1]+a[6+i]*c[j*3+2]}return o};
return mul(p,mul(r,b))}
function draw(t){const dt=(t-last)/1000;last=t;if(spin&&!drag)yaw+=dt*0.5;
const w=cv.clientWidth*devicePixelRatio,h=cv.clientHeight*devicePixelRatio;if(cv.width!==w||cv.height!==h){cv.width=w;cv.height=h}
gl.viewport(0,0,w,h);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
gl.uniformMatrix3fv(U('R'),false,new Float32Array(mat()));const Z=M.dist/zoom;gl.uniform1f(U('Z'),Z);gl.uniform1f(U('A'),h/w);gl.uniform1f(U('H'),hide);
gl.drawArrays(gl.TRIANGLES,0,n);requestAnimationFrame(draw)}
requestAnimationFrame(draw);
cv.addEventListener('pointerdown',e=>{cv.setPointerCapture(e.pointerId);pts.set(e.pointerId,[e.clientX,e.clientY]);drag={x:e.clientX,y:e.clientY,d:0};cv.style.cursor='grabbing'});
cv.addEventListener('pointermove',e=>{if(!pts.has(e.pointerId))return;const old=pts.get(e.pointerId);pts.set(e.pointerId,[e.clientX,e.clientY]);
if(pts.size===2){const [a,b]=[...pts.values()];const o=[...pts.entries()].find(x=>x[0]!==e.pointerId)[1];
const d1=Math.hypot(old[0]-o[0],old[1]-o[1]),d2=Math.hypot(a[0]-b[0],a[1]-b[1]);if(d1>0)zoom=Math.min(6,Math.max(0.5,zoom*d2/d1));return}
yaw+=(e.clientX-old[0])*0.01;pitch=Math.max(-1.5,Math.min(1.5,pitch+(e.clientY-old[1])*0.01))});
const up=e=>{pts.delete(e.pointerId);if(!pts.size){drag=null;cv.style.cursor='grab'}};cv.addEventListener('pointerup',up);cv.addEventListener('pointercancel',up);
cv.addEventListener('wheel',e=>{e.preventDefault();zoom=Math.min(6,Math.max(0.5,zoom*Math.exp(-e.deltaY*0.0015)))},{passive:false});
cv.addEventListener('dblclick',()=>{yaw=M.yaw;pitch=M.pitch;zoom=1});
const sb=document.getElementById('spin');sb.onclick=()=>{spin=!spin;sb.classList.toggle('on',spin);sb.textContent=spin?'Turning':'Turn it'};
const hb=document.getElementById('hide');if(!M.stones)hb.style.display='none';hb.onclick=()=>{hide=1-hide;hb.textContent=hide?'Show the stones':'Hide the stones'};
}
</script></body></html>"""


def write_viewer(path, parts, sp, info, files, notes):
    tris = [(p, f) for p in parts for f in p.f]
    allv = [v for p in parts for v in p.v]
    lo = [min(v[i] for v in allv) for i in range(3)]
    hi = [max(v[i] for v in allv) for i in range(3)]
    solid = [v for p in parts if p.kind != "chain" for v in p.v]
    slo = [min(v[i] for v in solid) for i in range(3)]
    shi = [max(v[i] for v in solid) for i in range(3)]
    centre = [(a + b) / 2.0 for a, b in zip(slo, shi)]
    half = [max((b - a) / 2.0, 1e-3) for a, b in zip(lo, hi)]
    mid = [(a + b) / 2.0 for a, b in zip(lo, hi)]
    pos, nor, col = array("h"), array("b"), bytearray()
    shot = Shot(parts, sp["piece"], "front", 8, 1, None, False, sp["metal"])
    normals = shot.corner_normals()
    metal_rgb = bytes(int(c * 255) for c in METALS[sp["metal"]][3])
    for pi, p in enumerate(parts):
        if p.kind == "stone":
            g = GEMS[p.stone.gem][1]
            rgba = bytes(int(c * 255) for c in g) + b"\xff"
        else:
            rgba = metal_rgb + b"\x00"
            fn, cn, fidx = normals[pi]
        for k, (a, b, c) in enumerate(p.f):
            fnrm = unit(cross(sub(p.v[b], p.v[a]), sub(p.v[c], p.v[a])))
            for vi in (a, b, c):
                v = p.v[vi]
                pos.extend(int(round((v[i] - mid[i]) / half[i] * 32767)) for i in range(3))
                n = fnrm if p.kind == "stone" else cn[(k, vi)]
                nor.extend(int(round(x * 127)) for x in n)
                col += rgba
    scale = [half[i] for i in range(3)]
    offset = [mid[i] - centre[i] for i in range(3)]
    ext = max(b - a for a, b in zip(slo, shi))
    piece = sp["piece"]
    if piece in ("ring", "band", "signet", "bangle", "cuff"):
        base = [0, 0, 1, 1, 0, 0, 0, 1, 0]   # columns: model x -> z(depth), y -> x, z -> y (up)
        yaw, pitch = -0.6, 0.3
    else:
        base = [1, 0, 0, 0, 1, 0, 0, 0, 1]
        yaw, pitch = -0.4, 0.15
    mesh = {"pos": base64.b64encode(pos.tobytes()).decode("ascii"),
            "nor": base64.b64encode(nor.tobytes()).decode("ascii"),
            "col": base64.b64encode(bytes(col)).decode("ascii"),
            "scale": scale, "offset": offset, "dist": ext * 2.6, "ext": ext, "yaw": yaw, "pitch": pitch, "base": base,
            "stones": bool(info["stones"])}
    page = VIEWER % {"title": esc(sp["name"]) + " in 3D", "css": CSS,
                     "sub": esc("%s, %s. The same 3D model as the STL files, at your size." % (
                         sp["metal"], size_text(info["inside"]) if "inside" in info else
                         info.get("dims") or info.get("band", ""))),
                     "files": "".join('<div><a href="%s" download>%s</a> <span class="muted">%s</span></div>' % (
                         esc(os.path.basename(fp)), esc(os.path.basename(fp)), esc(what)) for fp, what in files),
                     "rows": table(spec_rows(sp, info)), "notes": esc(" ".join(notes)),
                     "mesh": json.dumps(mesh, separators=(",", ":")).replace("</", "<\\/")}
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    return len(tris)


HAND_PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>On my hand</title><style>%(css)s
#stage{position:relative;touch-action:none;user-select:none;-webkit-user-select:none;border-radius:12px;overflow:hidden;background:#ddd;cursor:crosshair}
#photo{display:block;width:100%%;height:auto}
#piece{position:absolute;left:0;top:0;transform-origin:0 0;display:none;pointer-events:none;filter:drop-shadow(0 5px 4px rgba(60,30,10,.38))}
.dot{position:absolute;width:14px;height:14px;margin:-7px 0 0 -7px;border-radius:50%%;background:#fff;border:3px solid #c0392b;pointer-events:none}
#how{font-weight:600}
input[type=range]{width:150px}
#grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(190px,1fr));gap:12px}
#grid figure{margin:0}#grid canvas{width:100%%;border-radius:10px;display:block}
#grid figcaption{font-size:13px;color:#6d665e;margin-top:4px}
</style></head><body><main>
<h1>On my hand</h1>
<p class="sub">Your designs on your own photo, at their real size. It all happens in this page: nothing is uploaded.</p>
<div class="card">
<div class="row" id="picks" style="margin-bottom:12px"></div>
<p id="how" style="margin:0 0 10px"></p>
<div id="stage"><img id="photo" src="%(photo)s" alt="Your photo"><img id="piece" alt=""></div>
<div class="row" style="margin-top:12px">
<label class="muted">Size <input id="size" type="range" min="80" max="125" value="100"></label>
<label class="muted">Turn <input id="turn" type="range" min="-45" max="45" value="0"></label>
<button id="flip">Flip</button><button id="again">Start again</button>
<label class="muted" id="spanbox">Width between your clicks <input id="span" type="number" step="0.5" style="width:70px"> mm</label>
<button id="save" class="on">Save picture</button></div>
<p class="muted" id="tip" style="margin:10px 0 0"></p>
</div>
<div class="card"><div class="row" style="justify-content:space-between"><div class="k">All of them on your hand</div>
<button id="saveall">Save all as one picture</button></div><div id="grid" style="margin-top:12px"></div></div>
<p class="muted">The size comes from your two clicks: %(sizehow)s A preview, not a photo of the real piece:
a real one also shows shine and shadows from your light.</p>
</main>
<script>
const D=%(designs)s;const KIND=%(kind)s;
const ph=document.getElementById('photo'),pc=document.getElementById('piece'),st=document.getElementById('stage');
const how=document.getElementById('how'),span=document.getElementById('span');
let cur=0,P=[],off=[0,0],flip=0,drag=null;const imgs=D.map(d=>{const i=new Image();i.src=d.img;return i});
span.value=D[0].span;
const TEXT={ring:['Click one side of your finger where the ring sits.','Now click the other side of the same finger.'],
wrist:['Click one side of your wrist where it sits.','Now click the other side of your wrist.'],
neck:['Click one side of your neck.','Now click the other side of your neck.']};
function picks(){const p=document.getElementById('picks');p.innerHTML='';D.forEach((d,k)=>{const b=document.createElement('button');
b.textContent=(k+1)+'. '+d.name;b.className=k===cur?'on':'';b.onclick=()=>{cur=k;if(!span.dataset.touched)span.value=D[k].span;picks();place()};p.appendChild(b)})}
function k(){return ph.clientWidth/ph.naturalWidth}
function geo(d){const a=P[0],b=P[1];const mx=(a[0]+b[0])/2+off[0],my=(a[1]+b[1])/2+off[1];
const ang=Math.atan2(b[1]-a[1],b[0]-a[0])+(+document.getElementById('turn').value)*Math.PI/180+flip*Math.PI;
const dist=Math.hypot(b[0]-a[0],b[1]-a[1]);const s=dist/(+span.value||d.span)/d.pxmm*(+document.getElementById('size').value)/100;
return {mx,my,ang,s,dist}}
function place(){st.querySelectorAll('.dot').forEach(x=>x.remove());
P.forEach(p=>{const e=document.createElement('div');e.className='dot';e.style.left=p[0]*k()+'px';e.style.top=p[1]*k()+'px';if(P.length<2)st.appendChild(e)});
if(P.length<2){pc.style.display='none';how.textContent=TEXT[KIND][P.length];return}
const d=D[cur],g=geo(d);pc.src=d.img;pc.style.display='block';const kk=k();
pc.style.transform='translate('+g.mx*kk+'px,'+g.my*kk+'px) rotate('+g.ang+'rad) scale('+g.s*kk+') translate('+(-d.ax)+'px,'+(-d.ay)+'px)';
how.textContent=KIND==='ring'?'Drag to move it along your finger. Flip it if it points the wrong way.':'Drag it to where it sits. Flip it if it points the wrong way.';
grid()}
st.addEventListener('pointerdown',e=>{const r=ph.getBoundingClientRect();const x=(e.clientX-r.left)/k(),y=(e.clientY-r.top)/k();
if(P.length<2){P.push([x,y]);if(P.length===2)off=[0,0];place();return}
drag=[x,y,off[0],off[1]];st.setPointerCapture(e.pointerId)});
st.addEventListener('pointermove',e=>{if(!drag)return;const r=ph.getBoundingClientRect();const x=(e.clientX-r.left)/k(),y=(e.clientY-r.top)/k();
off=[drag[2]+x-drag[0],drag[3]+y-drag[1]];place()});
st.addEventListener('pointerup',()=>{drag=null});
['size','turn'].forEach(i=>document.getElementById(i).addEventListener('input',place));
span.addEventListener('input',()=>{span.dataset.touched=1;place()});
document.getElementById('flip').onclick=()=>{flip=1-flip;place()};
document.getElementById('again').onclick=()=>{P=[];off=[0,0];flip=0;document.getElementById('grid').innerHTML='';place()};
window.addEventListener('resize',place);
function compose(d,crop){const g=geo(d);const c=document.createElement('canvas');
let sx=0,sy=0,sw=ph.naturalWidth,sh=ph.naturalHeight;
if(crop){const half=Math.max(g.dist*1.6,60)*(KIND==='ring'?1:1.25);sx=Math.max(0,g.mx-half);sy=Math.max(0,g.my-half*(KIND==='neck'?0.9:1));
sw=Math.min(ph.naturalWidth-sx,half*2);sh=Math.min(ph.naturalHeight-sy,half*2)}
const out=crop?Math.min(1,600/Math.max(sw,sh)):1;c.width=Math.round(sw*out);c.height=Math.round(sh*out);
const x=c.getContext('2d');x.imageSmoothingQuality='high';x.drawImage(ph,sx,sy,sw,sh,0,0,c.width,c.height);
x.save();x.shadowColor='rgba(60,30,10,0.38)';x.shadowBlur=Math.max(1,4*g.s*out);x.shadowOffsetY=Math.max(1,5*g.s*out);
x.scale(out,out);x.translate(g.mx-sx,g.my-sy);x.rotate(g.ang);x.scale(g.s,g.s);x.drawImage(imgs[D.indexOf(d)],-d.ax,-d.ay);x.restore();return c}
function grid(){const gr=document.getElementById('grid');gr.innerHTML='';if(P.length<2)return;
D.forEach((d,i)=>{const f=document.createElement('figure');const c=compose(d,true);c.onclick=()=>{cur=i;picks();place()};
const cap=document.createElement('figcaption');cap.textContent=(i+1)+'. '+d.name;f.appendChild(c);f.appendChild(cap);gr.appendChild(f)})}
function save(c,name){const a=document.createElement('a');a.href=c.toDataURL('image/jpeg',0.92);a.download=name;document.body.appendChild(a);a.click();a.remove()}
document.getElementById('save').onclick=()=>{if(P.length<2){how.textContent=TEXT[KIND][P.length];return}save(compose(D[cur],false),'on-my-hand-'+D[cur].n+'.jpg')};
document.getElementById('saveall').onclick=()=>{if(P.length<2)return;const cs=D.map(d=>compose(d,true));const h=Math.max(...cs.map(c=>c.height));
const all=document.createElement('canvas');all.width=cs.reduce((s,c)=>s+c.width,0)+(cs.length-1)*8;all.height=h;const x=all.getContext('2d');
x.fillStyle='#fff';x.fillRect(0,0,all.width,all.height);let at=0;cs.forEach(c=>{x.drawImage(c,at,0);at+=c.width+8});save(all,'on-my-hand-all.jpg')};
document.getElementById('tip').textContent=%(tip)s;
if(KIND==='ring')document.getElementById('spanbox').style.display='none';
picks();ph.complete?place():ph.addEventListener('load',place);
</script></body></html>"""


def run(cmd, timeout=180):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None


def photo_jpeg(path, max_side, tmp):
    """The computer's own image tools make a smaller JPEG of any photo (JPEG, HEIC, PNG, WebP). None if no tool."""
    out = os.path.join(tmp, "photo.jpg")
    if sys.platform == "darwin" and shutil.which("sips"):
        cmd = ["sips", "-s", "format", "jpeg", "-s", "formatOptions", "85"]
        info = run(["sips", "-g", "pixelWidth", "-g", "pixelHeight", path], 60)
        try:
            size = max(int(x) for x in re.findall(r"pixel(?:Width|Height):\s*(\d+)", info.stdout))
        except (AttributeError, ValueError):
            size = None
        if size is None or size > max_side:
            cmd += ["-Z", str(max_side)]
        r = run(cmd + [path, "--out", out])
    elif os.name == "nt":
        ps = ("Add-Type -AssemblyName System.Drawing; $i=[System.Drawing.Image]::FromFile('%s'); "
              "$k=[Math]::Min(1.0, %d/[double][Math]::Max($i.Width,$i.Height)); "
              "$w=[int][Math]::Max(1,[Math]::Round($i.Width*$k)); $h=[int][Math]::Max(1,[Math]::Round($i.Height*$k)); "
              "$b=New-Object System.Drawing.Bitmap($w,$h); $g=[System.Drawing.Graphics]::FromImage($b); "
              "$g.InterpolationMode=[System.Drawing.Drawing2D.InterpolationMode]::HighQualityBicubic; "
              "$g.DrawImage($i,0,0,$w,$h); $b.Save('%s',[System.Drawing.Imaging.ImageFormat]::Jpeg)" % (
                  path.replace("'", "''"), max_side, out.replace("'", "''")))
        r = run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps])
    else:
        tool = shutil.which("magick") or shutil.which("convert")
        if not tool:
            return None
        r = run([tool, path + "[0]", "-auto-orient", "-resize", "%dx%d>" % (max_side, max_side), "-quality", "85",
                 "JPEG:" + out])
    return out if r is not None and r.returncode == 0 and os.path.exists(out) else None


# ---------------------------------------------------------------- the order

EMAIL_PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>%(title)s</title><style>%(css)s
input,textarea{font:inherit;font-size:15px;width:100%%;border:1px solid #d9d2c9;border-radius:10px;padding:10px 12px;background:#fff}
textarea{min-height:300px;resize:vertical;line-height:1.5}
</style></head><body><main>
<h1>%(title)s</h1><p class="sub">Change anything you like, then send it from your own email. Nothing is sent from here.</p>
<div class="card"><div class="k">To</div><p style="margin:4px 0 12px">%(to)s</p>
<div class="k">Subject</div><input id="subj" value="%(subject)s">
<div class="k" style="margin-top:12px">Email</div><textarea id="body">%(body)s</textarea>
<div class="row" style="margin-top:12px">%(buttons)s<button id="copy">Copy the email</button><span id="said" class="muted"></span></div>
</div>
<div class="card"><div class="k">Attach these yourself</div><p style="margin:6px 0 0">Email links can't add files, so attach
them in your email before you send it:</p><ul>%(files)s</ul><p class="muted" style="margin:0">They're in %(folder)s</p></div>
<div class="card"><div class="k">After you send it</div><p style="margin:6px 0 0">%(after)s</p></div>
</main><script>
const TO=%(to_js)s;const s=document.getElementById('subj'),b=document.getElementById('body');
function fit(){b.style.height='auto';b.style.height=(b.scrollHeight+4)+'px'}
function links(){const su=encodeURIComponent(s.value),bo=encodeURIComponent(b.value),t=encodeURIComponent(TO);
const g=document.getElementById('gmail'),o=document.getElementById('outlook'),m=document.getElementById('mailto');
if(g)g.href='https://mail.google.com/mail/?view=cm&fs=1&to='+t+'&su='+su+'&body='+bo;
if(o)o.href='https://outlook.live.com/mail/0/deeplink/compose?to='+t+'&subject='+su+'&body='+bo;
if(m)m.href='mailto:'+TO+'?subject='+su+'&body='+bo}
s.oninput=links;b.oninput=()=>{links();fit()};links();fit();
document.getElementById('copy').onclick=async()=>{const all='Subject: '+s.value+'\n\n'+b.value;
try{await navigator.clipboard.writeText(all);document.getElementById('said').textContent='Copied.'}
catch(e){b.focus();b.select();document.getElementById('said').textContent='Selected: press Cmd+C or Ctrl+C'}};
</script></body></html>"""

ORDER_PAGE = r"""<!doctype html><html><head><meta charset="utf-8"><title>%(title)s</title><style>
*{box-sizing:border-box}body{margin:0;font:14px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;color:#1c1a18;background:#f5f2ee}
.page{max-width:820px;margin:20px auto;background:#fff;padding:34px 38px;box-shadow:0 1px 4px rgba(0,0,0,.1)}
h1{font-size:24px;margin:0}h2{font-size:13px;text-transform:uppercase;letter-spacing:.08em;color:#6d665e;margin:22px 0 6px}
.top{display:flex;justify-content:space-between;gap:20px;border-bottom:2px solid #1c1a18;padding-bottom:10px}
.pics{display:grid;grid-template-columns:2fr 1fr 1fr;gap:10px}.pics img{width:100%%;border:1px solid #eee;border-radius:8px;background:#f6f4f1}
.pics div{font-size:11px;color:#6d665e;text-align:center}
table{border-collapse:collapse;width:100%%}td{padding:5px 0;border-bottom:1px solid #eee;vertical-align:top}td:first-child{color:#6d665e;width:30%%}
ul{margin:4px 0;padding-left:18px}li{margin:3px 0}
.note{background:#f8f5f0;border-radius:8px;padding:10px 12px}
.print{position:fixed;right:18px;top:14px;font:inherit;border:1px solid #1c1a18;background:#1c1a18;color:#fff;border-radius:999px;padding:7px 16px;cursor:pointer}
@media print{body{background:#fff}.page{margin:0;box-shadow:none;padding:0;max-width:none}.print{display:none}}
</style></head><body><button class="print" onclick="print()">Print or save as PDF</button><div class="page">
<div class="top"><div><h1>%(title)s</h1><div>%(who)s</div></div><div style="text-align:right">%(date)s</div></div>
<h2>The design</h2><div class="pics">%(pics)s</div>
<h2>Specifications</h2>%(rows)s
<h2>The stones</h2>%(stones)s
<h2>3D files</h2><ul>%(files)s</ul>
%(extra)s
<h2>Please quote</h2><ul>%(quote)s</ul>
<h2>Before you make it, please confirm</h2><ul>%(confirm)s</ul>
</div></body></html>"""


def quote_lines(sp, info):
    out = ["The finished metal weight in grams (the 3D model comes to about %s g in %s) and your price for the metal" % (
        num(info["grams"], 1), sp["metal"])]
    if info["stones"]:
        out.append("Each stone separately: its exact weight, colour and clarity, natural or lab-grown, and its "
                   "certificate (GIA or IGI) if it has one")
    out.append("Making it: casting or building, %sfinishing and polishing" % ("setting the stones, " if info["stones"]
                                                                              else ""))
    if sp.get("engraving") or (sp.get("face") or {}).get("engraving"):
        out.append("The engraving")
    out.append("Anything else, such as rhodium plating, a CAD fee, a ring sizer, delivery or insurance")
    return out


def confirm_lines(sp, info):
    out = []
    if sp["piece"] in ("ring", "band", "signet"):
        out.append("The size: %s. Will you check it on my finger or with a ring sizer before casting?" % size_text(
            info["inside"]))
    out.append("Will you send me a CAD picture or a printed wax or resin model to approve before casting?")
    out.append("How long it takes, and what happens if it doesn't come out as drawn")
    if info["stones"]:
        out.append("The stones are measured in millimetres above; tell me if a stone you have in mind is a different "
                   "size, as the setting has to be made to fit it")
    if any(v < 0.9 for _, v in info.get("min_metal", [])):
        out.append("Anything you'd make thicker or stronger for everyday wear")
    out.append("Resizing, repairs and the warranty")
    return out


# ---------------------------------------------------------------- the commands

def state_path():
    return os.path.join(HOME, "state.json")


def load_state():
    try:
        with open(state_path(), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_state(st):
    os.makedirs(HOME, exist_ok=True)
    tmp = state_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, indent=1)
    os.replace(tmp, state_path())


def read_designs(path):
    try:
        with open(os.path.expanduser(path), encoding="utf-8") as f:
            data = json.load(f)
    except OSError as e:
        die("Can't open %s: %s" % (path, e.strerror))
    except ValueError as e:
        die("%s isn't valid JSON: %s" % (path, e))
    if isinstance(data, dict):
        data = data.get("designs", [data])
    if not isinstance(data, list) or not data or not all(isinstance(d, dict) for d in data):
        die("The designs file needs a list of designs, like [{\"name\": ..., \"piece\": \"ring\", ...}, ...].")
    if len(data) > 8:
        die("That's %d designs: make it 8 or fewer." % len(data))
    return data


def pick(st, n):
    ds = st.get("designs") or []
    if not ds:
        die("No designs yet: run the design command first (python3 jewelry.py design designs.json).")
    if n is None:
        n = st.get("chosen")
        if n is None:
            if len(ds) == 1:
                n = 1
            else:
                die("Which design? Say it with a number (1 to %d), or pick one first: python3 jewelry.py use 2" % len(ds))
    if not 1 <= n <= len(ds):
        die("There's no design %d: there are %d (1 to %d)." % (n, len(ds), len(ds)))
    return n, ds[n - 1]


def folder_of(st):
    f = st.get("folder")
    if not f:
        die("No designs yet: run the design command first.")
    os.makedirs(f, exist_ok=True)
    return f


def summary(sp, info, n=None):
    head = ("DESIGN %d" % n) if n else "DESIGN"
    out = [row(head, sp["name"])]
    for a, b in spec_rows(sp, info):
        out.append(row("  " + a.upper()[:13], b))
    for note in info["notes"]:
        out.append(row("  NOTE", note))
    return out


def cmd_size(a):
    if a.bangle:
        w, h = bangle_inside(a.size, False)
        print(row("BANGLE", "%s x %s mm inside (%s mm round the inside)" % (num(w, 1), num(h, 1),
                                                                            num(math.pi * (w + h) / 2.0, 0))))
        return
    d, how = ring_inside(a.size)
    print(row("READ AS", how))
    print(row("SIZE", size_text(d)))
    print(row("INSIDE", "%s mm across, %s mm round" % (num(d), num(d * math.pi, 1))))


def cmd_stone(a):
    st = {"shape": a.shape, "gem": a.gem or "diamond"}
    if a.mm:
        st["mm"] = a.mm
    else:
        st["carat"] = a.carat or 1.0
    if a.ratio:
        st["ratio"] = a.ratio
    s = stone_info(st)
    print(row("STONE", stone_words(s)))
    print(row("DEPTH", "%s mm deep (%s%% of its width)" % (num(s["D"], 1), num(s["depth"], 1))))
    if s["shape"] not in ("round", "princess", "asscher"):
        print(row("SHAPE", "%s long to 1 wide" % num(s["ratio"])))
    print(row("NOTE", "Carats from millimetres (or back) are an estimate: two stones the same size can weigh 5 to 10% "
                      "apart, from how deep they're cut. The certificate has the real weight."))


def cmd_design(a):
    raw = read_designs(a.file)
    folder = os.path.abspath(os.path.expanduser(a.out)) if a.out else os.path.dirname(os.path.abspath(
        os.path.expanduser(a.file)))
    os.makedirs(folder, exist_ok=True)
    specs, items, lines = [], [], []
    for k, d in enumerate(raw):
        sp = normalise(d, a.size)
        parts, info = build(sp)
        checks, ok = check(parts, sp, info)
        if not ok:
            die("Design %d (%s) didn't come out right:\n%s" % (k + 1, sp["name"], "\n".join(checks)))
        base = os.path.join(folder, "%d-%s" % (k + 1, slug(sp["name"], 30)))
        picture(parts, sp, "product", base + ".png", size=a.px, ss=2)
        meta = top_picture(parts, sp, base + "-top.png")
        sp["_top"] = meta
        specs.append(sp)
        items.append({"sp": sp, "info": info, "product": base + ".png", "top": base + "-top.png"})
        lines += summary(sp, info, k + 1)
        lines.append(row("  PICTURE", base + ".png"))
    title = a.title or ("Your %d designs" % len(specs) if len(specs) > 1 else specs[0]["name"])
    first = specs[0]
    note = a.note or ""
    if not note and first["piece"] in ("ring", "band", "signet"):
        note = "All at %s%s." % (size_text(first["_inside"]), "" if first["_size_set"] else
                                 " (a guess until you measure your finger)")
    page = write_gallery(folder, items, title, note)
    st = {"folder": folder, "designs": specs, "chosen": 1 if len(specs) == 1 else None, "file": os.path.abspath(a.file)}
    old = load_state()
    if old.get("photo") and old.get("folder") == folder:
        st["photo"] = old["photo"]
    save_state(st)
    print("\n".join(lines))
    print(row("PAGE", page))
    print(open_line(page))
    if any(not s["_size_set"] for s in specs if s["piece"] in ("ring", "band", "signet")):
        print(row("SIZE", "Made at US 6.5 (a guess). Give the real size before the 3D files or the order."))


def cmd_use(a):
    st = load_state()
    n, sp = pick(st, a.n)
    st["chosen"] = n
    save_state(st)
    sp2 = normalise(sp)
    parts, info = build(sp2)
    print(row("PICKED", "design %d" % n))
    print("\n".join(summary(sp2, info, n)))


def spec_for(st, n, size=None):
    n, sp = pick(st, n)
    sp = normalise({k: v for k, v in sp.items() if not k.startswith("_")}, size or (sp.get("size") or None))
    return n, sp


def cmd_model(a):
    st = load_state()
    n, sp = spec_for(st, a.n, a.size)
    folder = folder_of(st)
    parts, info = build(sp)
    checks, ok = check(parts, sp, info)
    base = os.path.join(folder, slug(sp["name"], 30))
    solid = [p for p in parts if p.kind != "chain"]
    metal = [p for p in solid if p.kind == "metal"]
    stones = [p for p in solid if p.kind == "stone"]
    files = [(base + "-print.stl", "the whole piece, to 3D print or send to a jeweler")]
    write_stl(base + "-print.stl", solid)
    write_stl(base + "-metal.stl", metal)
    files.append((base + "-metal.stl", "only the metal"))
    if stones:
        write_stl(base + "-stones.stl", stones)
        files.append((base + "-stones.stl", "only the stones, at their exact sizes"))
    views = ["product", "top", "front", "side"]
    for v in views:
        picture(parts, sp, v, "%s-%s.png" % (base, v), size=a.px if v == "product" else 420, ss=2,
                bg=True)
    notes = ["The parts overlap as separate closed solids: a 3D printer's slicer joins them by itself, and a jeweler's "
             "CAD program joins them with one click (a boolean union)."]
    if stones:
        notes.append("The stones sit in their settings, but the seats they need aren't cut into the metal: the "
                     "jeweler cuts those when setting them.")
    if any(p.kind == "chain" for p in parts):
        notes.append("The chain isn't in the 3D files: buy it separately.")
    if sp["piece"] in ("ring", "band", "signet", "bangle", "cuff") and not sp.get("_size_set"):
        notes.insert(0, "SIZE: this is a stand-in size, not yours. Give your real size with --size before a jeweler "
                        "makes it or you print a copy to try on.")
    viewer = base + "-3d.html"
    write_viewer(viewer, parts, sp, info, files, notes)
    print(row("DESIGN", "%s (design %d)" % (sp["name"], n)))
    print("\n".join(checks))
    print(row("WEIGHT", "%s g in %s" % (num(info["grams"], 2), sp["metal"])))
    others = []
    for m in ("14k yellow gold", "18k yellow gold", "platinum", "sterling silver"):
        if m != sp["metal"]:
            others.append("%s %s g" % (m.replace(" yellow", ""), num(info["metal_mm3"] * METALS[m][0] / 1000.0, 2)))
    print(row("IN OTHER METALS", ", ".join(others)))
    if info["stones"]:
        total = sum(s["carat"] * c for _, s, c in info["stones"])
        for label, s, c in info["stones"]:
            print(row("STONES", "%s: %s" % (label, stone_words(s, c))))
        print(row("TOTAL CARATS", "%s ct (estimated from the sizes)" % num(total)))
    for note in info["notes"] + notes:
        print(row("NOTE", note))
    for fp, what in files:
        print(row("FILE", "%s  (%s)" % (fp, what)))
    print(row("PICTURES", ", ".join("%s-%s.png" % (os.path.basename(base), v) for v in views)))
    print(row("3D VIEWER", viewer))
    print(open_line(viewer))
    if not ok:
        print(row("WARNING", "A check failed: don't send this one until it's fixed."))
    if a.size:
        st["designs"][n - 1]["size"] = a.size   # the size it was made at is the design's size from now on
    st["model"] = {"n": n, "base": base, "size": sp.get("size")}
    save_state(st)


def cmd_hand(a):
    st = load_state()
    folder = folder_of(st)
    photo = os.path.abspath(os.path.expanduser(a.photo or st.get("photo") or ""))
    if not (a.photo or st.get("photo")):
        die("Which photo? Give it with --photo (a photo of your hand, wrist or neck, taken from above).")
    if not os.path.isfile(photo):
        die("Can't find the photo %s" % photo)
    tmp = tempfile.mkdtemp(prefix="jewelry-")
    try:
        jpg = photo_jpeg(photo, 1800, tmp)
        if jpg:
            uri = data_uri(jpg, "image/jpeg")
        else:
            ext = os.path.splitext(photo)[1].lower()
            mime = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}.get(ext)
            if not mime:
                die("Can't read that kind of photo on this computer: save it as a JPEG first.")
            uri = data_uri(photo, mime)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    designs = st["designs"]
    nums = [int(x) for x in re.findall(r"\d+", a.designs)] if a.designs else list(range(1, len(designs) + 1))
    kinds = set()
    D = []
    for n in nums:
        n, sp = pick(st, n)
        sp = normalise({k: v for k, v in sp.items() if not k.startswith("_")})
        parts, info = build(sp)
        top = os.path.join(folder, "%d-%s-top.png" % (n, slug(sp["name"], 30)))
        meta = top_picture(parts, sp, top)
        kind = "ring" if sp["piece"] in ("ring", "band", "signet") else "wrist" if sp["piece"] in ("bangle", "cuff") \
            else "neck"
        kinds.add(kind)
        if kind == "ring":
            span = info["inside"]
        elif kind == "wrist":
            span = a.wrist or 55.0
        else:
            span = a.neck or 110.0
        ay = meta["ay"]
        if kind == "neck":
            drop = {"14": 45, "16": 63, "18": 88, "20": 114, "22": 140, "24": 165}.get(
                (re.findall(r"\d+", str(sp.get("chain") or "18")) or ["18"])[0], 88)
            ay = meta["ay"] - drop * meta["pxmm"]
        D.append({"n": n, "name": sp["name"], "img": data_uri(top), "pxmm": meta["pxmm"], "ax": meta["ax"], "ay": ay,
                  "span": round(span, 2)})
    if len(kinds) > 1:
        die("Those designs go in different places (a ring and a necklace): make a page for each, with --designs.")
    kind = kinds.pop()
    sizehow = {"ring": "your finger is as wide as the ring's inside, so it shows at its real size.",
               "wrist": "it guesses your wrist is %s mm across (measure it and change the number for the exact size)."
                        % num(a.wrist or 55.0),
               "neck": "it guesses your neck is %s mm across, so the size is close, not exact." % num(a.neck or 110.0)}[kind]
    tip = {"ring": "Tip: for the true size, take the photo from straight above your hand, about 30 cm away.",
           "wrist": "Tip: take the photo from straight above your wrist.",
           "neck": "Tip: a photo from the front, standing straight, works best."}[kind]
    page = os.path.join(folder, "on-my-hand.html")
    with open(page, "w", encoding="utf-8") as f:
        f.write(HAND_PAGE % {"css": CSS, "photo": uri, "designs": json.dumps(D).replace("</", "<\\/"),
                             "kind": json.dumps(kind), "sizehow": esc(sizehow), "tip": json.dumps(tip)})
    st["photo"] = photo
    save_state(st)
    print(row("PHOTO", photo))
    print(row("DESIGNS", ", ".join("%d. %s" % (n, d["name"]) for n, d in zip(nums, D))))
    print(row("PAGE", page))
    print(open_line(page))
    print(row("HOW", {"ring": "Click both sides of the finger where the ring goes: all the designs go on at their "
                              "real size. Then flip between them, or see them all side by side.",
                      "wrist": "Click both sides of the wrist where it goes, then flip between the designs.",
                      "neck": "Click both sides of the neck, then drag it to where it hangs."}[kind]))


def plural(word):
    if word.endswith("y") and word[-2:-1] not in "aeiou":
        return word[:-1] + "ies"
    return word + ("es" if word.endswith(("z", "s", "x", "ch", "sh")) else "s")


def a_an(word):
    return ("an " if str(word)[:1].lower() in "aeio" else "a ") + str(word)


def looks(sp, info):
    """The piece in a few words, for a picture prompt."""
    metal = sp["metal"]
    colour = ("platinum" if metal == "platinum" else "palladium" if metal == "palladium" else
              "sterling silver" if "silver" in metal else metal.split(" ", 1)[1])
    what = {"ring": "ring", "band": "band", "signet": "signet ring", "pendant": "pendant on a chain",
            "bangle": "bangle", "cuff": "cuff bracelet"}[sp["piece"]]
    bits = []
    setting = info.get("setting") or ""
    m = re.search(r"(\d) prongs", setting)
    for label, st, n in info["stones"]:
        gem = st["gem"]
        if label in ("Centre stone", "Stone") and n == 1:
            held = (" held by %s prongs" % m.group(1)) if m else " held by prongs" if "prong" in setting else \
                " in a smooth bezel" if "bezel" in setting else ""
            bits.append("a %s ct %s %s%s" % (num(st["carat"], 2), st["shape"], gem, held))
        elif label == "Halo stones":
            bits.append("a halo of %d small round %s round it" % (n, plural(gem)))
        elif label == "Pave stones":
            bits.append("%d small round %s along the band" % (n, plural(gem)))
        elif label == "Side stones":
            bits.append("a smaller %s %s on each side" % (st["shape"], gem))
        else:
            bits.append("%d %s %s set along it" % (n, st["shape"], plural(gem)))
    text = "%s %s" % (a_an(colour), what)
    if bits:
        text += " with " + ", ".join(bits)
    if sp["piece"] in ("ring", "band", "signet") and info.get("band"):
        band = info["band"]
        shape = band.rsplit(", ", 1)[-1]
        shape = "" if shape == "comfort fit" else shape + " "
        text += ", on a %s wide %sband" % (band.split(" wide")[0], shape)
    if info.get("face"):
        text += ", with %s" % a_an(info["face"].split(",")[0])
    return text


def cmd_real(a):
    st = load_state()
    if a.n is None:
        m = re.search(r"on-my-hand-(\d+)", os.path.basename(a.picture))
        a.n = int(m.group(1)) if m else None
    n, sp = spec_for(st, a.n)
    folder = folder_of(st)
    pic = os.path.abspath(os.path.expanduser(a.picture))
    if not os.path.isfile(pic):
        die("Can't find %s. Save the picture from the on-my-hand page first (its Save picture button), then give "
            "that file here." % pic)
    parts, info = build(sp)
    ref = os.path.join(folder, "%d-%s.png" % (n, slug(sp["name"], 30)))
    if not os.path.exists(ref):
        picture(parts, sp, "product", ref, size=560, ss=2)
    where = {"ring": "finger", "band": "finger", "signet": "finger", "pendant": "neck", "bangle": "wrist",
             "cuff": "wrist"}[sp["piece"]]
    piece = looks(sp, info)
    fit = {"finger": "The band wraps round the finger and sits snugly on the skin",
           "wrist": "It wraps round the wrist and rests on it naturally",
           "neck": "The chain lies round the neck and the pendant rests where it's placed"}[where]
    prompt = ("Edit the first image. It's a photo of a person's %s with a piece of jewelry placed on it: %s. Make it "
              "look like the real piece photographed on this %s. %s, with a soft contact shadow and reflections from "
              "this photo's own light. "
              "Keep the piece's design exactly as in the second image: the same metal colour, the same stones, the "
              "same shape, setting and proportions. Keep its size and position exactly as placed in the first image. "
              "Change nothing else: the same %s, skin, nails, pose, background, framing and light. Photorealistic, "
              "natural colours, sharp focus on the piece." % ("hand" if where == "finger" else where, piece,
                                                              "hand" if where == "finger" else where, fit,
                                                              "hand" if where == "finger" else where))
    save = os.path.join(folder, "%s-on-me.png" % slug(sp["name"], 30))
    print(row("DESIGN", "%s (design %d)" % (sp["name"], n)))
    print(row("IMAGES", "1. %s (your photo with it placed)" % pic))
    print(row("", "2. %s (the design)" % ref))
    print(row("PROMPT", prompt))
    print(row("SAVE AS", save))


def money(x, cur):
    s = "{:,.0f}".format(x)
    return (cur + s) if len(cur) <= 1 else (s + " " + cur)


def rng(text, what):
    if text is None:
        return None
    nums = [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", str(text))]
    if not nums:
        die("Can't read the %s range '%s': give it like 900-1400." % (what, text))
    lo, hi = (nums[0], nums[1]) if len(nums) > 1 else (nums[0], nums[0])
    return min(lo, hi), max(lo, hi)


def spots(text, metal):
    out = {}
    if not text:
        return out
    for bit in str(text).split(","):
        bit = bit.strip()
        m = re.match(r"^(?:(gold|platinum|palladium|silver)\s*[=:]?\s*)?(\d[\d,]*(?:\.\d+)?)$", bit.lower())
        if not m:
            die("Can't read the spot price '%s': give it like 2650, or gold=2650,platinum=980." % bit)
        out[m.group(1) or METALS[metal][2]] = float(m.group(2).replace(",", ""))
    return out


def cmd_price(a):
    st = load_state()
    n, sp = spec_for(st, a.n, a.size)
    parts, info = build(sp)
    cur = a.currency or "$"
    sp_ = spots(a.spot, sp["metal"])
    dens, purity, kind, _ = METALS[sp["metal"]]
    g = info["grams"]
    print(row("DESIGN", "%s (design %d)" % (sp["name"], n)))
    print(row("METAL", "%s g of %s, so %s g of pure %s" % (num(g, 2), sp["metal"], num(g * purity, 2), kind)))
    melt = None
    if kind in sp_:
        melt = g * purity * sp_[kind] / 31.1034768
        print(row("%s IN IT" % kind.upper(), "%s at %s an ounce: what the %s itself is worth today" % (
            money(melt, cur), money(sp_[kind], cur), kind)))
    else:
        print(row("%s IN IT" % kind.upper(), "give today's %s price an ounce (--spot) for its value" % kind))
    alts = []
    for m in ("14k yellow gold", "18k yellow gold", "platinum", "sterling silver"):
        if m == sp["metal"]:
            continue
        gm = info["metal_mm3"] * METALS[m][0] / 1000.0
        k2 = METALS[m][2]
        if k2 in sp_:
            alts.append("%s: %s g, %s" % (m.replace(" yellow", ""), num(gm, 1),
                                          money(gm * METALS[m][1] * sp_[k2] / 31.1034768, cur)))
        else:
            alts.append("%s: %s g" % (m.replace(" yellow", ""), num(gm, 1)))
    print(row("OTHER METALS", "; ".join(alts)))
    setting = rng(a.setting, "setting")
    stones = rng(a.stones, "stones")
    if setting:
        print(row("SETTING", "%s to %s for the %s without its stones (comparable prices you found)" % (
            money(setting[0], cur), money(setting[1], cur), {"pendant": "pendant", "bangle": "bangle",
                                                             "cuff": "cuff"}.get(sp["piece"], "ring"))))
        if melt:
            print(row("  OF WHICH", "%s is the %s; the rest is making it, the design and the shop's margin" % (
                money(melt, cur), kind)))
    if stones:
        print(row("STONES", "%s to %s (prices you found for these stones)" % (money(stones[0], cur),
                                                                             money(stones[1], cur))))
    if info["stones"] and not stones:
        print(row("STONES", "still to price: give --stones LOW-HIGH"))
    if not setting:
        print(row("SETTING", "still to price: give --setting LOW-HIGH (what similar ones sell for)"))
        return
    lo = setting[0] + (stones[0] if stones else 0)
    hi = setting[1] + (stones[1] if stones else 0)
    if info["stones"] and not stones:
        print(row("FAIR PRICE", "%s to %s plus the stones" % (money(lo, cur), money(hi, cur))))
    else:
        print(row("FAIR PRICE", "%s to %s" % (money(lo, cur), money(hi, cur))))
    if a.quote:
        q = rng(a.quote, "quote")[0]
        if q < lo * 0.8:
            verdict = "TOO LOW: %s under the fair range. Check what's different: the stone, the metal or the weight" % (
                money(lo - q, cur))
        elif q < lo:
            verdict = "GOOD: under the fair range"
        elif q <= hi:
            verdict = "FAIR: inside the range"
        elif q <= hi * 1.1:
            verdict = "A LITTLE HIGH: %s over the top of the range, worth asking about" % money(q - hi, cur)
        else:
            verdict = "HIGH: %s (%d%%) over the top of the range" % (money(q - hi, cur), round((q - hi) / hi * 100))
        print(row("QUOTE", "%s, %s" % (money(q, cur), verdict)))


def cmd_order(a):
    st = load_state()
    n, sp = spec_for(st, a.n, a.size)
    folder = folder_of(st)
    parts, info = build(sp)
    checks, ok = check(parts, sp, info)
    if not ok:
        die("This design didn't pass its checks: make it again before ordering.\n" + "\n".join(checks))
    base = os.path.join(folder, slug(sp["name"], 30))
    need = ["%s-print.stl" % base, "%s-product.png" % base]
    if any(not os.path.exists(p) for p in need) or (st.get("model") or {}).get("n") != n or \
            (st.get("model") or {}).get("size") != sp.get("size"):
        die("Make its 3D files first, so they match the order: python3 jewelry.py model %d" % n)
    pics = []
    for v, label in (("product", ""), ("top", "From above"), ("front" if sp["piece"] != "pendant" else "side",
                                                                "From the front" if sp["piece"] != "pendant"
                                                                else "From the side")):
        p = "%s-%s.png" % (base, v)
        if os.path.exists(p):
            pics.append('<div><img src="%s" alt="">%s</div>' % (data_uri(p), esc(label)))
    stones_rows = [(label, stone_words(s, c)) for label, s, c in info["stones"]] or [("Stones", "none")]
    files = [os.path.basename(p) for p in (base + "-print.stl", base + "-metal.stl", base + "-stones.stl")
             if os.path.exists(p)]
    extra = []
    if a.budget:
        extra.append(("Budget", a.budget))
    if a.deadline:
        extra.append(("Needed by", a.deadline))
    if a.notes:
        extra.append(("Notes", a.notes))
    extra_html = ("<h2>Budget and timing</h2>" + table(extra)) if extra else ""
    who = esc(a.name or "")
    title = "Order: %s" % sp["name"]
    page = os.path.join(folder, "order-sheet.html")
    with open(page, "w", encoding="utf-8") as f:
        f.write(ORDER_PAGE % {
            "title": esc(title), "who": who, "date": esc(__import__("datetime").date.today().strftime("%d %B %Y")),
            "pics": "".join(pics), "rows": table(spec_rows(sp, info)), "stones": table(stones_rows),
            "files": "".join("<li><b>%s</b></li>" % esc(x) for x in files) +
                     "<li>Millimetres, made at the size above. The parts are separate closed solids that overlap: "
                     "join them (a boolean union) before printing a casting model. The stone seats aren't cut.</li>",
            "extra": extra_html, "quote": "".join("<li>%s</li>" % esc(x) for x in quote_lines(sp, info)),
            "confirm": "".join("<li>%s</li>" % esc(x) for x in confirm_lines(sp, info))})
    # the email
    if a.body:
        try:
            with open(os.path.expanduser(a.body), encoding="utf-8") as f:
                body = f.read().strip()
        except OSError as e:
            die("Can't open %s: %s" % (a.body, e.strerror))
    else:
        first = (a.jeweler or "").split()
        if len(first) > 1 and first[0].rstrip(".").lower() not in ("mr", "mrs", "ms", "miss", "mx", "dr", "prof"):
            first = first[:1]
        lines = ["Hi%s," % ((" " + " ".join(first)) if first else ""), "",
                 "I'd like a quote to have this made:", ""]
        lines += ["- %s: %s" % (k, v) for k, v in spec_rows(sp, info) if k not in ("Metal weight",)]
        lines += ["", "I've attached the 3D model (STL, in millimetres, made at that size) and an order sheet with "
                      "pictures.", ""]
        if a.budget or a.deadline:
            lines += [" ".join(x for x in ("My budget is %s." % a.budget if a.budget else "",
                                           "I need it by %s." % a.deadline if a.deadline else "") if x), ""]
        lines += ["Could you break the quote down into the metal (with its weight), %sthe making, and anything else? "
                  "And could I see a CAD picture or a model before you cast it?" % (
                      "each stone (with its certificate), " if info["stones"] else ""), "", "Thank you,",
                  a.name or ""]
        body = "\n".join(lines).rstrip()
    subject = a.subject or "Quote for a custom %s: %s" % ({"band": "band", "signet": "signet ring", "pendant":
                                                            "pendant", "bangle": "bangle", "cuff": "cuff"}.get(
        sp["piece"], "ring"), sp["name"])
    to = (a.to or "").strip()
    if to and not re.match(r"^[^@\s,;]+@[^@\s,;]+\.[a-z]{2,}$", to, re.I):
        die("'%s' doesn't look like an email address." % to)
    buttons = ('<a class="btn main" id="gmail" target="_blank" rel="noopener">Open in Gmail</a>'
               '<a class="btn" id="outlook" target="_blank" rel="noopener">Outlook</a>'
               '<a class="btn" id="mailto">Email app</a>') if to else ""
    email = os.path.join(folder, "order-email.html")
    with open(email, "w", encoding="utf-8") as f:
        f.write(EMAIL_PAGE % {"title": "Email to the jeweler", "css": CSS, "to": esc(to or "(no address yet: copy it)"),
                              "subject": esc(subject), "body": esc(body), "buttons": buttons,
                              "files": "".join("<li>%s</li>" % esc(x) for x in files + ["order-sheet.html (or a PDF "
                                                                                          "of it)"]),
                              "folder": esc(folder),
                              "after": "Most jewelers reply with questions or a quote within a few days. Put the "
                                       "quote through /fair-price before you pay a deposit.",
                              "to_js": json.dumps(to).replace("</", "<\\/")})
    print(row("DESIGN", "%s (design %d)" % (sp["name"], n)))
    print(row("ORDER SHEET", page))
    print(open_line(page))
    print(row("EMAIL", email))
    print(open_line(email))
    print(row("ATTACH", ", ".join(files + ["order-sheet.html or a PDF of it"])))
    print(row("SUBJECT", subject))
    print(body)


def cmd_status(a):
    st = load_state()
    if not st.get("designs"):
        print(row("STATUS", "no designs yet"))
        return
    print(row("FOLDER", st["folder"]))
    for k, sp in enumerate(st["designs"]):
        mark = "  <- picked" if st.get("chosen") == k + 1 else ""
        print(row("DESIGN %d" % (k + 1), "%s (%s, %s)%s" % (sp["name"], sp["piece"], sp["metal"], mark)))
    if st.get("photo"):
        print(row("PHOTO", st["photo"]))
    if st.get("model"):
        print(row("3D FILES", "%s-print.stl (design %d)" % (st["model"]["base"], st["model"]["n"])))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="jewelry.py", description="Design jewelry, see it on you, make the 3D files, "
                                                                "price it and order it.")
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("size", help="a ring size in every system")
    p.add_argument("size", help="US 7, UK N, EU 54, 17.3mm (across the inside), 54mm round")
    p.add_argument("--bangle", action="store_true", help="a bracelet size instead")
    p = sub.add_parser("stone", help="a stone's size from its carats, or its carats from its size")
    p.add_argument("shape")
    p.add_argument("--carat", type=float)
    p.add_argument("--mm", help="like 6.5 or 8x6")
    p.add_argument("--gem")
    p.add_argument("--ratio", type=float)
    p = sub.add_parser("design", help="the 3D models and pictures of every design in a file")
    p.add_argument("file")
    p.add_argument("--size", help="the ring size for all of them")
    p.add_argument("--out", help="the folder for the pictures and pages (default: the file's folder)")
    p.add_argument("--title")
    p.add_argument("--note")
    p.add_argument("--px", type=int, default=560)
    p = sub.add_parser("use", help="pick the design to carry on with")
    p.add_argument("n", type=int, nargs="?")
    p = sub.add_parser("model", help="the 3D files, the 3D viewer and the checks")
    p.add_argument("n", type=int, nargs="?")
    p.add_argument("--size")
    p.add_argument("--px", type=int, default=640)
    p = sub.add_parser("hand", help="a page that puts the designs on a photo of you")
    p.add_argument("--photo")
    p.add_argument("--designs", help="which ones, like 1,3,4 (default: all)")
    p.add_argument("--wrist", type=float, help="your wrist's width in mm (bracelets)")
    p.add_argument("--neck", type=float, help="your neck's width in mm (necklaces)")
    p = sub.add_parser("price", help="the metal's value, and a fair price from what you found")
    p.add_argument("n", type=int, nargs="?")
    p.add_argument("--size")
    p.add_argument("--spot", help="today's price an ounce: 2650, or gold=2650,platinum=980")
    p.add_argument("--setting", help="what comparable settings sell for, LOW-HIGH")
    p.add_argument("--stones", help="what the stones cost, LOW-HIGH")
    p.add_argument("--quote", help="a price you were quoted")
    p.add_argument("--currency", default="$")
    p = sub.add_parser("order", help="the order sheet and the email to a jeweler")
    p.add_argument("n", type=int, nargs="?")
    p.add_argument("--size")
    p.add_argument("--to", help="the jeweler's email")
    p.add_argument("--jeweler", help="their name, for the greeting")
    p.add_argument("--name", help="your name")
    p.add_argument("--budget")
    p.add_argument("--deadline")
    p.add_argument("--notes")
    p.add_argument("--subject")
    p.add_argument("--body", help="a file with your own email text")
    p = sub.add_parser("real", help="the prompt for a real-looking picture of it on you")
    p.add_argument("picture", help="the picture saved from the on-my-hand page")
    p.add_argument("n", type=int, nargs="?")
    sub.add_parser("status", help="what you're working on")
    a = ap.parse_args(argv)
    if not a.cmd:
        ap.print_help()
        return
    {"size": cmd_size, "stone": cmd_stone, "design": cmd_design, "use": cmd_use, "model": cmd_model,
     "hand": cmd_hand, "price": cmd_price, "order": cmd_order, "real": cmd_real, "status": cmd_status}[a.cmd](a)


if __name__ == "__main__":
    main()
