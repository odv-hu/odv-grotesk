"""Measure how thin the strokes get where an arch or a bowl joins a stem (issue #27).

    python3 scripts/joins.py                     # odv Grotesk (fonts/ttf) and Schibsted (upstream/)
    python3 scripts/joins.py --sheet joins.png   # also draw where each join was measured

For each join (n h r m u, b d p q, the bowl of a) the script finds the thinnest
section of the arch or bowl next to the stem and divides it by that glyph's
stem. The section is the shortest line across the ink from the counter's edge
to the outside (on a 2 px/unit raster), so it is measured across the stroke
whatever its direction, and through the crotch where that is thinnest. The
open counters of n h m r u are closed for this by filling the half of the
x-height away from the join. Italics are slanted upright first, by the font's
italic angle.

The search area for a join is the side of the stem the arch or bowl leaves
from, out to half the counter's width, at the height of the join: above 0.6
or below 0.4 of the x-height for n h r m u, above or below the middle of the
counter for b d p q a.

Needs cairosvg and scipy on top of requirements.txt.
Measures only: nothing in the fonts changes.
"""
import argparse
import io
import math
import sys
from pathlib import Path

import cairosvg
import numpy as np
from PIL import Image
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from scipy import ndimage

ROOT = Path(__file__).resolve().parent.parent
STYLES = ['Regular', 'Medium', 'Bold', 'Italic', 'MediumItalic', 'BoldItalic']
S = 2                       # raster pixels per font unit

# glyph: joins as (stem, half). Stem L, R or M (the middle stem of m: its second
# arch leaves from it); half 'top' or 'bottom'
JOINS = {
    'n': [('L', 'top')],
    'h': [('L', 'top')],
    'r': [('L', 'top')],
    'm': [('L', 'top'), ('M', 'top')],
    'u': [('R', 'bottom')],
    'b': [('L', 'top'), ('L', 'bottom')],
    'p': [('L', 'top'), ('L', 'bottom')],
    'd': [('R', 'top'), ('R', 'bottom')],
    'q': [('R', 'top'), ('R', 'bottom')],
    'a': [('R', 'top'), ('R', 'bottom')],
}
BOWLS = set('bdpqa')        # joins placed by the counter, not by the x-height


class Raster:
    """One glyph, slanted upright, as ink, with its holes."""

    def __init__(self, tt, name):
        gs = tt.getGlyphSet()
        k = math.tan(math.radians(tt['post'].italicAngle))   # negative for a right lean
        self.m = (1, 0, k, 1, 0, 0)                           # x + y tan(angle): upright
        bp = BoundsPen(gs)
        gs[name].draw(TransformPen(bp, self.m))
        x0, y0, x1, y1 = bp.bounds
        self.x0, self.y1 = math.floor(x0) - 10, math.ceil(y1) + 10
        w, h = math.ceil(x1) + 10 - self.x0, self.y1 - (math.floor(y0) - 10)
        pen = SVGPathPen(gs)
        gs[name].draw(TransformPen(pen, self.m))
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w * S}" height="{h * S}" '
               f'viewBox="0 0 {w} {h}"><rect width="100%" height="100%" fill="white"/>'
               f'<path transform="matrix(1 0 0 -1 {-self.x0} {self.y1})" d="{pen.getCommands()}"/></svg>')
        img = Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode()))).convert('L')
        self.ink = np.asarray(img) < 128
        holes = ndimage.binary_fill_holes(self.ink) & ~self.ink
        lab, nh = ndimage.label(holes)
        self.holes = []                                             # (area, y0, y1) in units
        for i in range(1, nh + 1):
            ys = np.nonzero(lab == i)[0]
            self.holes.append((len(ys), self.uy(ys.max()), self.uy(ys.min())))

    def px(self, x):
        return min(max(int(round((x - self.x0) * S)), 0), self.ink.shape[1])

    def py(self, y):
        return min(max(int(round((self.y1 - y) * S)), 0), self.ink.shape[0])

    def ux(self, c):
        return c / S + self.x0

    def uy(self, r):
        return self.y1 - r / S

    def runs(self, y):
        """Ink runs across the glyph at height y, as (x0, x1) in units."""
        row = self.ink[self.py(y)]
        edges = np.flatnonzero(np.diff(np.r_[0, row.astype(np.int8), 0]))
        return [(self.ux(a), self.ux(b)) for a, b in zip(edges[::2], edges[1::2])]


def measure(tt, name):
    """[(join label, stem width, join thickness, (x0, y0, x1, y1) of the thinnest section)]."""
    r = Raster(tt, name)
    xh = tt['OS/2'].sxHeight
    ink = r.ink.copy()
    if name not in BOWLS:
        # close the counters of n h m r u: fill the half of the x-height away
        # from the join across the glyph's width, and r's under its arm with a
        # line down from the arm's end
        cols = np.flatnonzero(r.ink.any(axis=0))
        c0, c1 = cols.min(), cols.max() + 1
        if name == 'u':
            ink[:r.py(xh / 2), c0:c1] = True
        else:
            ink[r.py(xh / 2):, c0:c1] = True
        if name == 'r':
            top = r.ink[r.py(xh):r.py(xh / 2)]
            c = np.flatnonzero(top.any(axis=0)).max() - 2 * S
            ink[r.py(xh):r.py(xh / 2), c - 2:c + 2] = True
    lab, _ = ndimage.label(~ink)
    border = set(np.r_[lab[0], lab[-1], lab[:, 0], lab[:, -1]]) - {0}
    outside = np.isin(lab, list(border))
    counter = ~ink & ~outside
    edge = counter & ndimage.binary_dilation(ink)               # counter pixels next to ink
    dist, (iy, ix) = ndimage.distance_transform_edt(~outside, return_indices=True)
    out = []
    for stem, half in JOINS[name]:
        if name in BOWLS:
            # the counter: the largest hole, the lowest for the two-storey a
            hs = sorted(r.holes, key=lambda h: (h[1] if name == 'a' else -h[0]))
            area, hy0, hy1 = hs[0]
            yref = (hy0 + hy1) / 2
            band = (yref, hy1 + 0.5 * xh) if half == 'top' else (hy0 - 0.5 * xh, yref)
        else:
            yref = 0.7 * xh if name == 'u' else 0.3 * xh
            band = (0.6 * xh, 1.5 * xh) if half == 'top' else (-0.5 * xh, 0.4 * xh)
        runs = r.runs(yref)
        i = {'L': 0, 'R': len(runs) - 1, 'M': 1}[stem]
        s0, s1 = runs[i]
        width = s1 - s0
        if stem == 'R':
            reach = s0 - runs[i - 1][1]
            xs = (s0 - 0.5 * reach, s0 + 2)
        else:
            if i + 1 < len(runs):
                reach = runs[i + 1][0] - s1
            else:                       # r: no second stem, reach to the arm's end
                cols = np.flatnonzero(r.ink[r.py(band[1]):r.py(band[0])].any(axis=0))
                reach = r.ux(cols.max()) - s1
            xs = (s1 - 2, s1 + 0.5 * reach)
        box = np.zeros_like(edge)
        box[r.py(band[1]):r.py(band[0]), r.px(xs[0]):r.px(xs[1])] = True
        ys, xs_ = np.nonzero(edge & box)
        if not len(ys):
            continue
        j = np.argmin(dist[ys, xs_])
        t = dist[ys[j], xs_[j]] / S
        k = math.tan(math.radians(tt['post'].italicAngle))
        ax, ay = r.ux(xs_[j]), r.uy(ys[j])
        bx, by = r.ux(ix[ys[j], xs_[j]]), r.uy(iy[ys[j], xs_[j]])
        out.append((f'{name} {"left" if stem == "L" else "right" if stem == "R" else "middle"} '
                    f'{half}', width, t, (ax - k * ay, ay, bx - k * by, by)))
    return out


def fonts():
    odv = {s: ROOT / 'fonts/ttf' / f'odvGrotesk-{s}.ttf' for s in STYLES}
    up = {s: ROOT / 'upstream' / f'SchibstedGrotesk-{s}.ttf' for s in STYLES}
    return odv, up


def table(res, styles):
    labels = [lab for lab, *_ in res[styles[0]]]
    head = '| join | ' + ' | '.join(styles) + ' |'
    lines = [head, '|' + '---|' * (len(styles) + 1)]
    for i, lab in enumerate(labels):
        cells = []
        for s in styles:
            _, w, t, _ = res[s][i]
            cells.append(f'{t:.0f} / {w:.0f} = {t / w:.2f}')
        lines.append(f'| {lab} | ' + ' | '.join(cells) + ' |')
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sheet', help='draw the measured places into this PNG (odv Grotesk)')
    args = ap.parse_args()
    odv, up = fonts()
    sets = [('odv Grotesk', odv)]
    if all(p.exists() for p in up.values()):
        sets.append(('Schibsted Grotesk', up))
    else:
        print('upstream/ not found: run scripts/build.py first for the Schibsted numbers',
              file=sys.stderr)
    for title, paths in sets:
        res = {}
        for s in STYLES:
            tt = TTFont(paths[s])
            res[s] = [m for g in JOINS for m in measure(tt, g)]
        print(f'## {title}\n\njoin thickness / stem = ratio (font units, 2048 to the em)\n')
        print(table(res, STYLES))
        print()
        if args.sheet and title == 'odv Grotesk':
            sheet(paths, res, args.sheet)


def sheet(paths, res, out):
    """Each style's glyphs in a row, a circle where each join was measured."""
    rows = []
    for s in STYLES:
        tt = TTFont(paths[s])
        gs = tt.getGlyphSet()
        x, parts = 0, []
        for g in JOINS:
            pen = SVGPathPen(gs)
            gs[g].draw(pen)
            dots = ''.join(
                f'<line x1="{ax + x}" y1="{ay}" x2="{bx + x}" y2="{by}" stroke="#e22" stroke-width="14"/>'
                for lab, w, t, (ax, ay, bx, by) in res[s] if lab.split()[0] == g)
            parts.append(f'<path transform="translate({x} 0)" d="{pen.getCommands()}" fill="#111"/>{dots}')
            x += tt['hmtx'][g][0]
        rows.append((x, parts))
    W = max(w for w, _ in rows)
    body = ''.join(f'<g transform="matrix(1 0 0 -1 50 {1500 * (i + 1)})">{"".join(p)}</g>'
                   for i, (_, p) in enumerate(rows))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{(W + 100) // 4}" '
           f'height="{(1500 * len(rows) + 300) // 4}" viewBox="0 0 {W + 100} {1500 * len(rows) + 300}">'
           f'<rect width="100%" height="100%" fill="white"/>{body}</svg>')
    cairosvg.svg2png(bytestring=svg.encode(), write_to=out)


if __name__ == '__main__':
    main()
