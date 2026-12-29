"""Draw the added Greek and maths glyphs for one style of Schibsted Grotesk.

    python3 scripts/draw.py upstream/SchibstedGrotesk-Regular.ttf sources/Regular.ufo

Each glyph is a recipe: built from the font's own letters (cut, joined, mirrored)
where a Greek letter shares their structure, drawn as a stroked centre-line
where it doesn't. Stem widths, heights and sidebearings are measured from the
font, so the same recipes serve every weight and the italic.

Glyphs listed in sources/hand-edited.txt are left alone, so a glyph can be
finished by hand in a font editor without being overwritten.
"""
import cmath
import math
import sys
from pathlib import Path

import pathops
import ufoLib2
from fontTools.ttLib import TTFont

from geometry import (BUTT, JOIN_MITER, Skeleton, bounds, ellipse_ring, glyph_path,
                      intersect, move, polygon, rect, slant, stroke, subtract,
                      transform, union)

BIG = 10000
LAMBDA_SLANT = 0.6          # share of the italic slant that λ keeps
DIAMETER_SIZE = 1.0         # ⌀: the circle's height as a share of the figures' (0 with overshoot)


class Font:
    """The base font, un-slanted, with its measured proportions."""

    def __init__(self, path):
        self.tt = TTFont(path)
        self.gs = self.tt.getGlyphSet()
        self.cmap = self.tt.getBestCmap()
        self.italic = -self.tt['post'].italicAngle  # 12 for the italic
        self._cache = {}
        os2 = self.tt['OS/2']
        self.xh, self.cap = os2.sxHeight, os2.sCapHeight
        # The italic is slanted about mid-x-height, so un-slanted (about the baseline)
        # every glyph sits this far left of where an upright one would: v is -66/162.
        # lsb, rsb and fit take it out and put it back, so recipes think upright.
        self.shift = math.tan(math.radians(self.italic)) * self.xh / 2
        o = self.bounds('o')
        self.os = o[3] - self.xh                      # overshoot
        self.asc = self.bounds('l')[3]
        self.desc = self.bounds('p')[1]
        self.V = self.hspan('n', self.xh * 0.45)[0][1]           # straight stem
        self.Vr = self.hspan('o', (o[1] + o[3]) / 2)[0][1]       # round stem
        self.H = self.vspan('o', (o[0] + o[2]) / 2)[-1][1]       # thin horizontal
        self.CV = self.hspan('H', self.cap * 0.25)[0][1]
        self.CH = self.vspan('E', (self.bounds('E')[0] + self.bounds('E')[2]) / 2)[-1][1]
        self.D = self.hspan('v', self.xh * 0.6)[0][1]            # diagonal, measured across
        self.SB = self.lsb('n')                                  # straight sidebearing
        self.SBr = self.lsb('o')                                 # round
        self.SBd = self.lsb('v')                                 # diagonal

    def name(self, ch):
        return self.cmap[ord(ch)] if len(ch) == 1 else ch

    def path(self, ch):
        n = self.name(ch)
        if n not in self._cache:
            self._cache[n] = glyph_path(self.gs, n, unslant=self.italic)
        return self._cache[n]

    def bounds(self, ch):
        return bounds(self.path(ch))

    def adv(self, ch):
        return self.tt['hmtx'][self.name(ch)][0]

    def lsb(self, ch):
        """Left sidebearing as it would be upright (un-slanted, less the italic's shift)."""
        return self.bounds(ch)[0] + self.shift

    def rsb(self, ch):
        return self.adv(ch) - self.bounds(ch)[2] - self.shift

    def fit(self, p, lsb, rsb):
        """Place the outline at the given (upright) sidebearings; returns (outline, advance)."""
        x0, _, x1, _ = bounds(p)
        return move(p, lsb - self.shift - x0), round(x1 - x0 + lsb + rsb)

    def ease(self, p, keep):
        """Take back part of the italic slant so that `keep` of it is left once the
        glyph is slanted; the baseline stays put. For glyphs made of diagonals."""
        return transform(p, c=-(1 - keep) * math.tan(math.radians(self.italic)))

    def hspan(self, ch, y):
        """[(x, width), ...] of the ink crossed by a horizontal line at y."""
        cut = intersect(self.path(ch), rect(-BIG, y - 0.5, BIG, y + 0.5))
        return sorted((c[0], c[2] - c[0]) for c in (_cb(k) for k in cut.contours))

    def vspan(self, ch, x):
        """[(y, height), ...] of the ink crossed by a vertical line at x, bottom up."""
        cut = intersect(self.path(ch), rect(x - 0.5, -BIG, x + 0.5, BIG))
        return sorted((c[1], c[3] - c[1]) for c in (_cb(k) for k in cut.contours))


def _cb(contour):
    import pathops
    p = pathops.Path()
    contour.draw(p.getPen())
    return p.bounds


def _extremes(p):
    """{'left', 'right', 'bottom', 'top': (x, y)}: where the outline of `p` reaches
    furthest each way, i.e. where its edge runs exactly upright or level. In an
    un-slanted italic those points are not opposite each other, nor at half height,
    so a stem that takes over from a curve has to start at them, one by one."""
    pts, cur = [], None
    for verb, args in p:                          # move, line, quad, close
        if not args:
            continue
        P = [cur, *args]
        for k in (0, 1) if len(P) > 2 else ():    # curves: where they turn back in x or y
            v = [q[k] for q in P]
            if len(P) == 3:                       # where the derivative is 0
                roots = [(v[0] - v[1]) / (v[0] - 2 * v[1] + v[2])] if abs(v[0] - 2 * v[1] + v[2]) > 1e-9 else []
            elif len(P) == 4:
                a, b, c = v[3] - 3 * v[2] + 3 * v[1] - v[0], 2 * (v[2] - 2 * v[1] + v[0]), v[1] - v[0]
                disc = b * b - 4 * a * c
                if abs(a) < 1e-9:
                    roots = [-c / b] if abs(b) > 1e-9 else []
                else:
                    roots = [(-b + r * math.sqrt(disc)) / (2 * a) for r in (1, -1)] if disc >= 0 else []
            else:
                roots = []
            n = len(P) - 1
            pts += [tuple(sum(math.comb(n, i) * (1 - t) ** (n - i) * t ** i * P[i][m] for i in range(n + 1))
                          for m in (0, 1)) for t in roots if 0 < t < 1]
        cur = args[-1]
        pts.append(tuple(cur))
    return {'left': min(pts), 'right': max(pts),
            'bottom': min(pts, key=lambda q: q[1]), 'top': max(pts, key=lambda q: q[1])}


def _counter(p):
    """The largest counter of `p`, as a filled shape."""
    return subtract(_filled(p), p)


def para(x0, y0, x1, y1, w):
    """A diagonal stroke with horizontal ends, `w` wide measured horizontally."""
    return polygon((x0 - w / 2, y0), (x0 + w / 2, y0), (x1 + w / 2, y1), (x1 - w / 2, y1))


# ---------- recipes: each returns (outline, advance) in upright space ----------

def r_kappa(f):
    return intersect(f.path('k'), rect(-BIG, -BIG, BIG, f.xh)), f.adv('k')


def r_rho(f):
    o, p = f.bounds('o'), f.bounds('p')
    sx = (p[2] - p[0]) / (o[2] - o[0])
    bowl = transform(f.path('o'), a=sx, e=p[0] - o[0] * sx)
    mid = (o[1] + o[3]) / 2
    # up the left side to where the bowl's edge runs upright, so stem and bowl share one edge
    stem = polygon((p[0], f.desc), (p[0] + f.V, f.desc), (p[0] + f.V, mid), (p[0], _extremes(bowl)['left'][1]))
    return union(bowl, stem), f.adv('p')


def r_sigma(f):
    o = f.bounds('o'); cx = (o[0] + o[2]) / 2
    top = o[3]                  # the bar sits on the bowl's overshoot, so they meet flush
    bowl = subtract(f.path('o'), rect(cx, top, BIG, BIG))
    # The end of the bar is spaced like the end of t's bar, so σ's doesn't run into τ's;
    # it gives up the difference in length, which leaves the bowl where it was.
    tip = f.lsb('t')
    reach = 0.1 * (o[2] - o[0]) - (tip - f.SBd * 0.6)
    bar = rect(cx - 0.04 * (o[2] - o[0]), top - f.H, o[2] + reach, top)
    return f.fit(union(bowl, bar), f.SBr, tip)


def _lunate(f, y0, y1, width, v, h, bar=True):
    """∈-like: a semicircle open to the right with a middle bar."""
    L = f.SB
    lc = L + v / 2
    yc = (y0 + y1) / 2
    ry = (y1 - y0 - h) / 2
    rx = ry * 0.98
    cx = lc + rx
    R = L + width
    s = (Skeleton(R, y1 - h / 2).line(cx, y1 - h / 2)
         .arc(cx, yc, rx, ry, 90, 270).line(R, y0 + h / 2))
    out = stroke(s, v, h)
    if bar:
        out = union(out, rect(lc, yc - h / 2, R - 0.06 * width, yc + h / 2))
    return f.fit(out, L, f.SB * 0.55)


def r_epsilon_lunate(f):        # ϵ (\epsilon in unicode-math)
    o = f.bounds('o')
    return _lunate(f, -f.os, f.xh + f.os, 0.8 * (o[2] - o[0]), f.Vr, f.H)


def r_element(f):               # ∈
    m = f.bounds('×')
    yc = (m[1] + m[3]) / 2
    half = 0.56 * (m[3] - m[1])
    return _lunate(f, yc - half, yc + half, 0.86 * 2 * half, f.V, f.H)


def r_epsilon(f):               # ε (\varepsilon)
    o = f.bounds('o'); w = o[2] - o[0]
    v, h = f.Vr * 0.97, f.H
    L = f.SBr
    mid = f.xh * 0.53
    # upper bowl: smaller, sits on the middle
    ux0, ux1, uy0, uy1 = L + 0.06 * w, L + 0.86 * w, mid - h / 2, f.xh + f.os
    ucx, ucy = (ux0 + ux1) / 2 + 0.04 * w, (uy0 + uy1) / 2
    urx, ury = ucx - ux0 - v / 2, (uy1 - uy0 - h) / 2
    upper = Skeleton(*_pt(ucx, ucy, urx, ury, 18)).arc(ucx, ucy, urx, ury, 18, 270)
    # lower bowl: wider
    lx0, lx1, ly0, ly1 = L, L + 0.9 * w, -f.os, mid + h / 2
    lcx, lcy = (lx0 + lx1) / 2 + 0.04 * w, (ly0 + ly1) / 2
    lrx, lry = lcx - lx0 - v / 2, (ly1 - ly0 - h) / 2
    lower = Skeleton(*_pt(lcx, lcy, lrx, lry, 90)).arc(lcx, lcy, lrx, lry, 90, 342)
    middle = rect(ucx - 0.12 * w, mid - h / 2, ucx + 0.02 * w, mid + h / 2)
    out = union(stroke(upper, v, h), stroke(lower, v, h), middle)
    return f.fit(out, L, f.SBr * 0.7)


def _split(p):
    """The contours of `p`, each as a path of its own."""
    import pathops
    out = []
    for c in p.contours:
        q = pathops.Path()
        c.draw(q.getPen())
        out.append(q)
    return out


def _filled(p):
    """The outline's outer contour, filled: the glyph with its counters closed."""
    import pathops
    best = None
    for c in p.contours:
        q = pathops.Path()
        c.draw(q.getPen())
        b = q.bounds
        if best is None or (b[2] - b[0]) * (b[3] - b[1]) > best[0]:
            best = ((b[2] - b[0]) * (b[3] - b[1]), q)
    return union(best[1])


def _pt(cx, cy, rx, ry, a):
    t = math.radians(a)
    return cx + rx * math.cos(t), cy + ry * math.sin(t)


def r_lambda(f):
    """λ: a long stroke from the ascender down to the right foot and a short left
    leg. Neither stroke is upright, so the italic keeps only part of the slant:
    slanted in full, the long stroke stands almost vertical and the right leg
    reaches a third as far as in the upright."""
    d = f.D
    left, right = f.SBd + d / 2, f.SBd + 0.92 * (f.adv('v') - 2 * f.SBd) - d / 2
    top = (left + 0.2 * (right - left), f.asc)
    long_ = para(top[0], top[1], right, 0, d)
    t = 0.56                                   # where the short leg meets the long one
    meet = (top[0] + (right - top[0]) * t, f.asc * (1 - t))
    short = para(left, 0, meet[0], meet[1], d)
    out = intersect(union(long_, short), rect(-BIG, 0, BIG, f.asc))
    out, adv = f.fit(out, f.SBd, f.SBd)      # spaced at its feet, which easing leaves in place
    return f.ease(out, LAMBDA_SLANT), adv


def r_chi(f):
    d = f.D * 1.02
    w = f.adv('x') - 2 * f.SBd
    l, r = f.SBd + d / 2, f.SBd + w - d / 2
    out = union(para(l, f.xh, r, f.desc, d), para(r, f.xh, l, f.desc, d))
    out = intersect(out, rect(-BIG, f.desc, BIG, f.xh))
    return f.fit(out, f.SBd, f.SBd)


def r_gamma(f):
    d = f.D
    w = f.adv('v') - 2 * f.SBd
    l, r = f.SBd + d / 2, f.SBd + w - d / 2
    cx = (l + r) / 2
    arms = union(para(l, f.xh, cx, 0, d), para(r, f.xh, cx, 0, d))
    arms = intersect(arms, rect(-BIG, 0, BIG, f.xh))
    tail = rect(cx - f.V / 2, f.desc, cx + f.V / 2, f.H)
    # the arms are a little wider than the tail at the baseline: each outer edge runs
    # on until it meets the tail's, instead of stepping in to it
    k = (cx - l) / f.xh
    y0 = -(d - f.V) / 2 / k
    outer = polygon((cx - f.V / 2, y0), (cx + f.V / 2, y0),
                    (cx + f.V / 2 + k * (f.xh - y0), f.xh), (cx - f.V / 2 - k * (f.xh - y0), f.xh))
    arms = union(arms, intersect(outer, rect(-BIG, -BIG, BIG, f.H)))
    return f.fit(intersect(union(arms, tail), union(outer, rect(cx - f.V / 2, f.desc, cx + f.V / 2, y0 + 1))),
                 f.SBd, f.SBd)


def r_delta(f):
    """δ: o with a stroke that leaves the bowl at its top, rises steeply to the left
    and curls over to the right, ending in a terminal cut level like c's."""
    bowl = f.path('o')
    o = bounds(bowl); w = o[2] - o[0]; cx = (o[0] + o[2]) / 2
    v, h = f.Vr, f.H
    yt = f.asc - h / 2
    cut = yt - 0.19 * f.xh                        # underside of the terminal
    s = (Skeleton(cx + 0.10 * w, f.xh - 1.2 * h)
         .curve(cx - 0.10 * w, f.xh + 0.03 * f.xh, cx - 0.29 * w, f.xh + 0.06 * f.xh,
                cx - 0.29 * w, f.xh + 0.18 * f.xh)
         .curve(cx - 0.29 * w, yt - 0.07 * f.xh, cx - 0.18 * w, yt, cx + 0.01 * w, yt)
         .curve(cx + 0.19 * w, yt, cx + 0.31 * w, yt - 0.07 * f.xh,
                cx + 0.33 * w, yt - 0.30 * f.xh))
    # less contrast than elsewhere: the rising stroke is shallow and would get too thin
    top = subtract(stroke(s, v, (v + h) / 2), rect(cx, -BIG, BIG, cut))
    top = subtract(top, _filled(bowl))            # it starts inside: meets the bowl cleanly
    return f.fit(union(bowl, top), f.SBr, f.SBr * 0.8)


def r_zeta(f):
    o = f.bounds('o'); w = (o[2] - o[0]) * 0.84
    v, h = f.Vr, f.H
    L = f.SBr + v / 2
    R = L + w - v
    yt = f.asc - h / 2
    yb = h / 2
    p1 = (R, yt)
    p2 = (L + 0.12 * w, f.xh * 0.40)
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    n = math.hypot(dx, dy)
    c1 = (p2[0] + dx / n * 0.16 * f.xh, p2[1] + dy / n * 0.16 * f.xh)   # keep the spine's direction
    s = (Skeleton(L - 0.02 * w, yt).line(*p1).line(*p2)
         .curve(*c1, L + 0.02 * w, yb, L + 0.36 * w, yb)
         .line(R - 0.24 * w, yb)
         .curve(R - 0.06 * w, yb, R, yb - 0.08 * f.xh, R, yb - 0.22 * f.xh)
         .line(R, f.desc * 0.82))
    return f.fit(stroke(s, v, h, join=JOIN_MITER), f.SBr, f.SBr * 0.8)


def r_xi(f):
    """ξ: ζ's top and tail, the spine replaced by two bowls open to the right like ε's,
    the upper one smaller and hung from the top bar."""
    o = f.bounds('o'); w = (o[2] - o[0]) * 0.84
    v, h = f.Vr, f.H
    L = f.SBr + v / 2
    R = L + w - v
    yt = f.asc - h / 2
    yb = h / 2
    ym = yb + 0.57 * (yt - yb)                    # the middle, where the bowls meet
    ux = L + 0.08 * w                             # the upper bowl's left, set in
    urx, ury = 0.34 * w, (yt - ym) / 2
    ucx, ucy = ux + urx, ym + ury
    lrx, lry = 0.42 * w, (ym - yb) / 2
    lcx, lcy = L + lrx, yb + lry
    tip = ucx + 0.16 * w                          # end of the middle stroke
    bar = Skeleton(R, yt).line(ucx, yt).arc(ucx, ucy, urx, ury, 90, 270).line(tip, ym)
    low = (Skeleton(tip, ym).line(lcx, ym).arc(lcx, lcy, lrx, lry, 90, 270)
           .line(R - 0.24 * w, yb)
           .curve(R - 0.06 * w, yb, R, yb - 0.08 * f.xh, R, yb - 0.22 * f.xh)
           .line(R, f.desc * 0.82))
    out = union(stroke(bar, v, h), stroke(low, v, h))
    return f.fit(out, f.SBr, f.SBr * 0.8)


def r_final_sigma(f):
    """ς: the top of c, terminal cut level, its lower half running on along the
    baseline into a tail like ζ's."""
    import modify
    c = modify._level_terminals(f, 'c')
    b = bounds(c); cx = (b[0] + b[2]) / 2
    cy = (b[1] + b[3]) / 2
    v = f.Vr
    # the bowl ends where its two edges run level, the outer at its lowest point, the inner
    # at the lowest point of the counter, which in the italics are not above each other
    low = _extremes(c)['bottom']
    inside = subtract(rect(b[0] + v, low[1] + 1, cx + v, cy), c)        # the counter's lower part
    sill = _extremes(max(_split(inside), key=lambda q: bounds(q)[2] - bounds(q)[0]))['bottom']
    yb, hb = (low[1] + sill[1]) / 2, sill[1] - low[1]
    past = lambda dx: polygon((low[0], -BIG), low, ((low[0] + sill[0]) / 2 - dx, yb), sill,
                              (sill[0], cy), (BIG, cy), (BIG, -BIG))
    bowl = subtract(c, past(0))
    R = b[2] - 0.06 * (b[2] - b[0]) - v / 2       # the tail's centre line
    w = b[2] - b[0]
    turn = max(R - 0.26 * w, low[0], sill[0])     # not before the bowl has ended
    R = max(R, min(turn + v / 2 + 0.1 * w, b[2] - v / 2))    # and with room for the inner turn
    tail = (Skeleton(min(low[0], sill[0]) - 40, yb).line(turn, yb)
            .curve(turn + 0.77 * (R - turn), yb, R, yb - 0.08 * f.xh, R, yb - 0.24 * f.xh)
            .line(R, f.desc * 0.72))
    out = union(bowl, intersect(stroke(tail, v, hb), past(20)))   # overlapping only inside the stroke
    return f.fit(out, f.SBr, f.SBr * 0.8)


def r_theta(f):
    o = f.bounds('o'); w = 0.9 * (o[2] - o[0])
    ring = ellipse_ring(0, -f.os, w, f.asc + f.os, f.Vr, f.H)
    yc = f.asc / 2
    bar = rect(f.Vr / 2, yc - f.H / 2, w - f.Vr / 2, yc + f.H / 2)
    return f.fit(union(ring, bar), f.SBr, f.SBr)


def r_theta_symbol(f):
    """ϑ: one stroke. It starts like υ, turns through υ's round bottom, rises to the
    ascender, loops back over to the left and runs out to the right across itself."""
    o = f.bounds('o'); w = o[2] - o[0]
    v, h = f.Vr, f.H
    L, R = v / 2, w - v / 2
    inner = R - max(0.64 * w - v, v + 0.24 * w)   # the left side of the loop, open in Bold too
    top, low = f.asc + f.os - h / 2, h / 2 - f.os
    across = 0.50 * f.asc                         # where it crosses its right side
    ry, rt = 0.42 * f.xh - low, 0.24 * f.asc
    turn = 0.11 * f.asc
    s = (Skeleton(L, 0.56 * f.xh).line(L, low + ry)
         .arc((L + R) / 2, low + ry, (R - L) / 2, ry, 180, 360).line(R, top - rt)
         .arc((inner + R) / 2, top - rt, (R - inner) / 2, rt, 0, 180).line(inner, across + turn)
         .arc((inner + R) / 2, across + turn, (R - inner) / 2, turn, 180, 270).line(R + v / 2 + 0.17 * w, across))
    return f.fit(stroke(s, v, h), f.SBr, f.lsb('t'))


def r_eta(f):
    # n's right stem carried on down along its own two edges, which rounding leaves a
    # hair off upright in the un-slanted italic
    (xa, wa), (xb, wb) = f.hspan('n', 2)[-1], f.hspan('n', f.xh * 0.4)[-1]
    ya, yb = 2, f.xh * 0.4
    left = lambda y: xa + (xb - xa) * (y - ya) / (yb - ya)
    right = lambda y: xa + wa + (xb + wb - xa - wa) * (y - ya) / (yb - ya)
    top = f.H
    n = subtract(f.path('n'), rect((f.bounds('n')[0] + f.bounds('n')[2]) / 2, -BIG, BIG, top))
    leg = polygon((left(f.desc), f.desc), (right(f.desc), f.desc), (right(top), top), (left(top), top))
    return union(n, leg), f.adv('n')


def r_tau(f):
    """τ: t below the x-height, with a crossbar that runs out clearly on both
    sides and a foot that stops well short of it. t's foot ends right under the
    end of its bar, so on t's own bar τ read as ι with a flag on the left."""
    t = intersect(f.path('t'), rect(-BIG, -BIG, BIG, f.xh - f.H / 2))   # cut mid-bar: not on its edge
    stem = f.hspan('t', f.xh * 0.5)[0]
    sc = stem[0] + stem[1] / 2
    bar = f.hspan('t', f.xh - f.H / 2)[0]
    reach = 1.1 * max(bar[0] + bar[1] - sc, sc - bar[0])           # a little wider than t's, symmetric
    foot = round(sc + stem[1] / 2 + 0.5 * (reach - stem[1] / 2))  # foot cut off square here
    t = intersect(t, rect(-BIG, -BIG, foot, BIG))
    under = f.vspan('t', bar[0] + 0.1 * bar[1])                     # t's bar, near its left end
    under = min((y for y, _ in under), key=lambda y: abs(y - (f.xh - f.H)))
    out = union(t, rect(sc - reach, under, sc + reach, f.xh))      # flush with the underside of t's own bar
    return f.fit(out, f.lsb('t'), f.rsb('t'))                      # spaced like t


def _cup(f):
    """The bottom of o with straight sides: each of the four edges goes straight up
    from the point where o's own edge runs upright."""
    def tall(p):
        e = _extremes(p)
        (x0, y0), (x1, y1) = e['left'], e['right']
        return union(p, polygon((x0, y0), (x1, y1), (x1, BIG), (x0, BIG)))
    o = f.path('o')
    return intersect(subtract(tall(_filled(o)), tall(_counter(o))), rect(-BIG, -BIG, BIG, f.xh))


def r_upsilon(f):
    return _cup(f), f.adv('o')


def nu(f):
    """The outline of ν as segments, lines of two points and curves of four, its left
    top corner at x = 0, and how wide it is.

    v's left stroke, and a right side that is upright at the x-height and bends in one
    even curve, an arc of a circle, down into the foot, so ν = 0.3 can't be read as
    v = 0.3. The inside of the arc has the same centre, so the stroke is even too."""
    v, top, foot = f.bounds('v'), f.hspan('v', f.xh - 2)[0][1], f.hspan('v', 4)[0]
    w, s = 0.94 * (v[2] - v[0]), 0.97 * f.V             # narrower than v, whose arm leans out
    middle = w * ((foot[0] + foot[1] / 2 - v[0]) / (v[2] - v[0]) - 0.03)
    left, right = complex(middle - foot[1] / 2, 0), complex(middle + foot[1] / 2, 0)
    start, inner = complex(0, f.xh), complex(top, f.xh)
    run = w - right.real
    radius = (run ** 2 + f.xh ** 2) / (2 * run)
    centre = complex(w - radius, f.xh)

    def arc(r, angle):
        """From the top, where it is upright, through `angle` downwards."""
        k, turn = 4 / 3 * math.tan(angle / 4) * r, cmath.rect(1, -angle)
        end = centre + r * turn
        return centre + r, centre + r - 1j * k, end + 1j * k * turn, end
    outer = arc(radius, 2 * math.atan2(run, f.xh))
    # the inner arc ends where it meets the inside of the left stroke
    along = (left - start) / abs(left - start)
    off = inner - centre
    b = (off.conjugate() * along).real
    crotch = inner + along * (-b + math.sqrt(b * b - abs(off) ** 2 + (radius - s) ** 2))
    inside = arc(radius - s, -cmath.phase(crotch - centre))
    return [outer, (right, left), (left, start), (start, inner), (inner, crotch), inside[::-1],
            (inside[0], outer[0])], w


def r_nu(f):
    """ν: see nu()."""
    segments, _ = nu(f)
    path = pathops.Path()
    path.moveTo(segments[0][0].real, segments[0][0].imag)
    for _, *points in segments:
        (path.lineTo if len(points) == 1 else path.cubicTo)(*(c for p in points for c in (p.real, p.imag)))
    path.close()
    return f.fit(path, f.lsb('v'), 0.7 * f.rsb('u') + 0.3 * f.rsb('v'))    # upright only at the top


def r_psi(f):
    cup = _cup(f); o = bounds(cup); cx = (o[0] + o[2]) / 2
    stem = rect(cx - f.V / 2, f.desc, cx + f.V / 2, f.asc)
    return f.fit(union(cup, stem), f.SBr, f.SBr)


def r_phi(f):
    o = f.bounds('o'); w = 1.06 * (o[2] - o[0])
    ring = ellipse_ring(0, -f.os, w, f.xh + f.os, f.Vr, f.H)
    stem = rect(w / 2 - f.V / 2, f.desc, w / 2 + f.V / 2, f.asc)
    return f.fit(union(ring, stem), f.SBr, f.SBr)


def r_omega(f):
    o = f.bounds('o'); w = 1.42 * (o[2] - o[0])
    v, h = f.Vr, f.H
    L, R = v / 2, w - v / 2
    M = w / 2
    cy = f.xh * 0.42
    ry = cy - (-f.os + h / 2)
    top = f.xh * 0.62
    left = (Skeleton(L, f.xh).line(L, cy)
            .arc((L + M) / 2, cy, (M - L) / 2, ry, 180, 360).line(M, top))
    right = (Skeleton(R, f.xh).line(R, cy)
             .arc((R + M) / 2, cy, (R - M) / 2, ry, 360, 180).line(M, top))
    out = union(stroke(left, v, h), stroke(right, v, h))
    return f.fit(out, f.SBr, f.SBr)


# capitals

def r_Gamma(f):
    e = f.bounds('E')
    # the stem's right edge as it runs above E's lower bar and above its middle bar
    ya, yb = f.cap * 0.25, f.cap * 0.75
    xa, xb = (sum(f.hspan('E', y)[0]) for y in (ya, yb))
    edge = lambda y: xa + (xb - xa) * (y - ya) / (yb - ya)
    under = f.vspan('E', (e[0] + e[2]) / 2)[-1][0]                # the underside of the top bar
    keep = union(polygon((-BIG, 0), (edge(0), 0), (edge(f.cap), f.cap), (-BIG, f.cap)),
                 rect(-BIG, under, BIG, BIG))
    return intersect(f.path('E'), keep), f.adv('E') - round(0.04 * (e[2] - e[0]))


def r_Lambda(f):
    return transform(f.path('V'), d=-1, f=f.cap), f.adv('V')


def r_Theta(f):
    O = f.bounds('O'); w = O[2] - O[0]
    yc = (O[1] + O[3]) / 2
    bar = rect(O[0] + 0.3 * w, yc - f.CH / 2, O[2] - 0.3 * w, yc + f.CH / 2)
    return union(f.path('O'), bar), f.adv('O')


def r_Xi(f):
    S = f.bounds('Σ'); x0, x1 = S[0] + 0.02 * (S[2] - S[0]), S[2] - 0.02 * (S[2] - S[0])
    inset = 0.12 * (x1 - x0)
    yc = f.cap / 2
    out = union(rect(x0, f.cap - f.CH, x1, f.cap), rect(x0, 0, x1, f.CH),
                rect(x0 + inset, yc - f.CH / 2, x1 - inset, yc + f.CH / 2))
    return out, f.adv('Σ')


def r_Phi(f):
    O = f.bounds('O'); w = 1.0 * (O[2] - O[0])
    ring = ellipse_ring(0, f.cap * 0.16, w, f.cap * 0.84, f.CV, f.CH)
    stem = rect(w / 2 - f.CV / 2, 0, w / 2 + f.CV / 2, f.cap)
    return f.fit(union(ring, stem), f.SBr, f.SBr)


def r_Psi(f):
    O = f.bounds('O'); w = 1.0 * (O[2] - O[0])
    v, h = f.CV, f.CH
    L, R = v / 2, w - v / 2
    cx = w / 2
    ybot = f.cap * 0.30 + h / 2
    rx = (R - L) / 2
    ry = rx * 0.82
    yc = ybot + ry
    cup = Skeleton(L, f.cap).line(L, yc).arc(cx, yc, rx, ry, 180, 360).line(R, f.cap)
    stem = rect(cx - v / 2, 0, cx + v / 2, f.cap)
    return f.fit(union(stroke(cup, v, h), stem), f.SB * 0.6, f.SB * 0.6)


# maths

def r_nabla(f):
    return transform(f.path('Δ'), d=-1, f=f.cap), f.adv('Δ')


def r_forall(f):
    return transform(f.path('A'), d=-1, f=f.cap), f.adv('A')


def r_exists(f):
    p = transform(f.path('E'), a=-1)
    return f.fit(p, f.rsb('E'), f.lsb('E'))


def r_minusplus(f):
    b = f.bounds('±')
    return transform(f.path('±'), d=-1, f=b[1] + b[3]), f.adv('±')



def r_perp(f):
    """⊥: an upturned T in the weight of +, as wide as +, cap height tall."""
    b = f.bounds('+')
    cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    v = f.hspan('+', (cy + b[3]) / 2)[0][1]       # vertical arm, across
    h = f.vspan('+', (b[0] + cx) / 2)[0][1]       # horizontal arm, up
    bar = rect(b[0], 0, b[2], h)
    stem = rect(cx - v / 2, 0, cx + v / 2, f.cap)
    return union(bar, stem), f.adv('+')


def _op(f):
    """Stroke weight of the operators (+ − = → are monoline)."""
    b = f.bounds('+')
    return f.hspan('+', (b[1] + b[3]) * 0.5 + (b[3] - b[1]) * 0.25)[0][1]


def _set_box(f):
    """Vertical extent and width shared by ∈ ⊂ ∪ ∧ and their relatives."""
    m = f.bounds('×')
    yc = (m[1] + m[3]) / 2
    half = 0.56 * (m[3] - m[1])
    return yc - half, yc + half, 0.86 * 2 * half


def _subset(f):                 # the ∈ curve without its bar: ⊂
    y0, y1, w = _set_box(f)
    return _lunate(f, y0, y1, w, f.V, f.H, bar=False)


def _mirror(f, recipe):
    """Turn a glyph drawn open to the right into one open to the left, sidebearings swapped."""
    p, adv = recipe(f)
    x0, _, x1, _ = bounds(p)
    lsb, rsb = x0 + f.shift, adv - x1 - f.shift
    return f.fit(transform(p, a=-1), rsb, lsb)


def r_subset(f):                # ⊂
    return _subset(f)


def r_superset(f):              # ⊃
    return _mirror(f, _subset)


def _subseteq(f):
    """⊂ over a bar, as far below it as the bars of = are apart; together as tall as
    ⊂ and half a step, centred where ⊂ is."""
    y0, y1, w = _set_box(f)
    e = f.bounds('=')
    gap = f.vspan('=', (e[0] + e[2]) / 2)[1][0] - (e[1] + f.H)  # inner gap of =
    lo, hi = y0 - (gap + f.H) / 4, y1 + (gap + f.H) / 4
    p, adv = _lunate(f, lo + f.H + gap, hi, w, f.V, f.H, bar=False)
    x0, _, x1, _ = bounds(p)
    bar = rect(x0 + f.V / 2, lo, x1, lo + f.H)
    return union(p, bar), adv


def r_subseteq(f):              # ⊆
    return _subseteq(f)


def r_superseteq(f):            # ⊇
    return _mirror(f, _subseteq)


def r_notelement(f):
    """∉: ∈ with a slash as heavy as the slash of ≠, steeper, since ∈ is narrower than =."""
    p, adv = r_element(f)
    n = f.bounds('≠')
    ya, yb = n[1] + 20, n[3] - 20
    (xa, wa), (xb, _) = f.hspan('≠', ya)[0], f.hspan('≠', yb)[0]
    perp = wa * math.cos(math.atan((xb - xa) / (yb - ya)))   # the slash's own thickness
    b = bounds(p)
    ext = 0.06 * (b[3] - b[1])
    lo, hi = b[1] - ext, b[3] + ext
    k = 0.55 * (b[2] - b[0]) / (hi - lo)                     # run per unit height
    cx, cy = (b[0] + b[2]) / 2 + 0.05 * (b[2] - b[0]), (b[1] + b[3]) / 2
    slash = para(cx + k * (lo - cy), lo, cx + k * (hi - cy), hi, perp / math.cos(math.atan(k)))
    out = union(p, slash)
    x0, _, x1, _ = bounds(out)
    return move(out, f.SB - f.shift - b[0]), round(adv + max(0, b[0] - x0) + max(0, x1 - b[2]))


def _setcup(f, flip=False):
    y0, y1, w = _set_box(f)
    v, h = f.V, f.H
    L, R = f.SB + v / 2, f.SB + w - v / 2
    rx = (R - L) / 2
    ry = rx * 1.05
    yb = y0 + h / 2
    s = (Skeleton(L, y1).line(L, yb + ry).arc((L + R) / 2, yb + ry, rx, ry, 180, 360)
         .line(R, y1))
    out = stroke(s, v, h)
    if flip:
        out = transform(out, d=-1, f=y0 + y1)
    return f.fit(out, f.SB, f.SB)


def r_cup(f):                   # ∪
    return _setcup(f)


def r_cap(f):                   # ∩
    return _setcup(f, flip=True)


def _wedge(f, flip=False):
    """∧: two diagonals meeting in a flat-topped apex, like Λ, in the maths weight."""
    y0, y1, w = _set_box(f)
    t = _op(f)
    L, R = 0, w
    cx = w / 2
    dy = y1 - y0
    ang = math.atan2(dy, cx)                        # of each arm, from the horizontal
    d = t / math.sin(ang)                           # its width measured across
    out = union(para(L + d / 2, y0, cx, y1, d), para(R - d / 2, y0, cx, y1, d))
    out = intersect(out, rect(-BIG, y0, BIG, y1))
    if flip:
        out = transform(out, d=-1, f=y0 + y1)
    return f.fit(out, f.SBd, f.SBd)


def r_and(f):                   # ∧
    return _wedge(f)


def r_or(f):                    # ∨
    return _wedge(f, flip=True)


def _double_arrow(f, ch):
    """⇒ ⇔ from → ↔: the heads kept as they are, the shaft doubled at the spacing of =."""
    p = f.path(ch)
    b = bounds(p)
    mid, ym = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
    y0, t = min(f.vspan(ch, mid), key=lambda s: abs(s[0] + s[1] / 2 - ym))   # the shaft
    cy = y0 + t / 2
    e = f.bounds('=')
    off = (f.vspan('=', (e[0] + e[2]) / 2)[1][0] - e[1]) / 2   # = bars, centre to centre / 2
    band = rect(-BIG, cy - t / 2 - 0.5, BIG, cy + t / 2 + 0.5)
    # The inner edge and the middle of each arm, the upper and the lower measured on their
    # own: un-slanted, the italic's arrowheads are not symmetrical.
    near, away = t / 2 + 40, t / 2 + 240
    inner, middle = {}, {}
    for s in (1, -1):
        for (xa, wa), (xb, wb), (xc, wc) in zip(f.hspan(ch, cy + s * near), f.hspan(ch, cy + s * away),
                                                f.hspan(ch, cy + s * off)):
            right = xa + wa / 2 > mid
            e1, e2 = (xa, xb) if right else (xa + wa, xb + wb)
            run = (e2 - e1) / (away - near)                       # per unit outwards
            e1 += (0.5 if right else -0.5) * abs(run)             # hspan's slice is a unit high
            inner[right, s] = (e1, run)
            middle[right, s] = xc + wc / 2                        # the shafts end mid-arm
    sides = {right for right, _ in inner}
    far = 4 * BIG
    heads = p
    for right in sides:
        edge = lambda s, d: (inner[right, s][0] + inner[right, s][1] * (d - near), cy + s * d)
        # the tip of the wedge: where the inner edges of the two arms cross
        (x1, k1), (x2, k2) = inner[right, 1], inner[right, -1]
        a1, a2 = x1 - k1 * near, x2 - k2 * near                  # at the shaft's centre
        d = (a2 - a1) / (k1 + k2)                                # above it, on both edges
        wedge = polygon((a1 + k1 * d, cy + d), edge(1, far), edge(-1, far))
        if len(sides) == 2:
            wedge = intersect(wedge, rect(mid, -BIG, BIG, BIG) if right else rect(-BIG, -BIG, mid, BIG))
        heads = subtract(heads, intersect(band, wedge))          # the single shaft goes
    shafts = union(*(rect(middle.get((False, s), b[0]), cy + s * off - t / 2,
                          middle.get((True, s), b[2]), cy + s * off + t / 2) for s in (1, -1)))
    return union(heads, shafts), f.adv(ch)


def r_implies(f):               # ⇒
    return _double_arrow(f, '→')


def r_iff(f):                   # ⇔
    return _double_arrow(f, '↔')


def r_propto(f):
    """∝: ∞ with its right loop cut open, the ends cut upright."""
    p = f.path('∞')
    b = bounds(p)
    xr = b[2] - 0.13 * (b[2] - b[0])
    out = intersect(p, rect(-BIG, -BIG, xr, BIG))
    return f.fit(out, f.lsb('∞'), f.rsb('∞') + 0.04 * (b[2] - b[0]))


def r_parallel(f):              # ∥: two bars of |, as far apart as the bars of =
    p = f.path('|')
    b = bounds(p)
    e = f.bounds('=')
    t = _op(f)
    gap = f.vspan('=', (e[0] + e[2]) / 2)[1][0] - (e[1] + t)
    w = b[2] - b[0]
    return f.fit(union(p, move(p, w + gap)), f.lsb('|'), f.rsb('|'))


def r_angle(f):
    """∠: a base on the baseline and an arm rising from its left end."""
    _, y1, w = _set_box(f)
    t = _op(f)
    top = y1
    run = top / math.tan(math.radians(52))
    s = (Skeleton(w, t / 2).line(0, t / 2).line(run * 1.1, top * 1.1))
    out = stroke(s, t, t, join=JOIN_MITER)
    out = intersect(out, rect(-BIG, 0, BIG, top))
    out = intersect(out, rect(-BIG, -BIG, w, BIG))
    return f.fit(out, f.SBd, f.SB * 0.8)


def r_triangle(f):
    """△: an outlined equilateral triangle on the baseline, its apex at cap height,
    in the maths weight with sharp corners."""
    t = _op(f)
    hgt = f.cap + f.os                              # outer apex, overshooting like A's
    # skeleton triangle: the outer edge sits t/2 outside it
    hs = hgt - t / 2 - t                            # apex of the skeleton: miter = t at 60°
    side = hs * 2 / math.sqrt(3)
    s = Skeleton(0, t / 2).line(side, t / 2).line(side / 2, t / 2 + hs).close()
    out = stroke(s, t, t, join=JOIN_MITER)
    return f.fit(out, f.SBd, f.SBd)


def _struck(f):
    """The slash of Ø as it crosses O (upright): unit direction of its axis, centre,
    width across the axis, and how far it reaches past O along the axis."""
    O = f.bounds('O')
    cx, cy = (O[0] + O[2]) / 2, (O[1] + O[3]) / 2
    side = f.hspan('O', cy)[0][1]
    mids = []
    for y in (cy - 0.12 * (O[3] - O[1]), cy + 0.12 * (O[3] - O[1])):
        inner = [(x, w) for x, w in f.hspan('Ø', y) if O[0] + side < x and x + w < O[2] - side]
        x, w = inner[0]
        mids.append((x + w / 2, y, w))
    (x0, y0, hw), (x1, y1, _) = mids
    L = math.hypot(x1 - x0, y1 - y0)
    u = ((x1 - x0) / L, (y1 - y0) / L)

    def reach(ch):                     # furthest the outline goes along the axis, from the centre
        from fontTools.pens.recordingPen import RecordingPen
        rec = RecordingPen()
        f.path(ch).draw(rec)
        pts = [a for _, args in rec.value for a in args if a]
        return max((q[0] - cx) * u[0] + (q[1] - cy) * u[1] for q in pts)
    return u, (cx, cy), hw * abs(u[1]), reach('Ø') - reach('O')


def r_diameter(f):
    """⌀ (diameter sign), for sizes beside figures: a circle as tall as the
    figures (overshooting as 0 does) in the weights of 0, its sides and its top,
    struck through as O is in Ø: the slash at Ø's angle and width, through the
    centre, square-ended, reaching as far past the circle as Ø's reaches past O.
    Spaced like 0."""
    z = f.bounds('zero')
    R = (z[3] - z[1]) / 2 * DIAMETER_SIZE
    y0, y1 = (z[1] + z[3]) / 2 - R, (z[1] + z[3]) / 2 + R
    zc = (z[0] + z[2]) / 2
    side = f.hspan('zero', (y0 + y1) / 2)[0][1]
    top = f.vspan('zero', zc)[-1][1]
    cx, cy = R, y0 + R
    ring = ellipse_ring(cx - R, y0, cx + R, y1, side, top)
    u, _, w, over = _struck(f)
    n = (-u[1], u[0])
    L = R + over
    sl = polygon(*[(cx + a * L * u[0] + b * w / 2 * n[0], cy + a * L * u[1] + b * w / 2 * n[1])
                   for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    dx = f.lsb('zero') - f.shift - (cx - R)
    out = move(union(ring, sl), dx)
    return out, round(2 * R + f.lsb('zero') + f.rsb('zero'))


def _merge_lines(p, tol=0.6):
    """`p` without the points that boolean operations leave along straight edges: a run
    of lines that stays within `tol` units of one straight line becomes that line."""
    import pathops
    out = pathops.Path()
    for c in p.contours:
        segs, cur = [], None
        for verb, args in c:
            if not args:
                continue
            if cur is not None:
                segs.append((cur, *args))
            cur = args[-1]
        if cur != segs[0][0]:
            segs.append((cur, segs[0][0]))
        segs = [q for q in segs if len(q) > 2 or math.dist(*q) > 0.1]
        segs = [(segs[i - 1][-1], *q[1:]) for i, q in enumerate(segs)]    # close the gaps

        def straight(run):
            a, b = run[0][0], run[-1][1]
            L = math.dist(a, b)
            return L > 0 and all(
                abs((b[0] - a[0]) * (q[1] - a[1]) - (b[1] - a[1]) * (q[0] - a[0])) / L <= tol
                and -1e-6 <= (b[0] - a[0]) * (q[0] - a[0]) + (b[1] - a[1]) * (q[1] - a[1]) <= L * L + 1e-6
                for q in (r[1] for r in run[:-1]))
        # start at a real corner or a curve, so no run is cut in two
        for i in range(len(segs)):
            if len(segs[i - 1]) > 2 or len(segs[i]) > 2 or not straight([segs[i - 1], segs[i]]):
                segs = segs[i:] + segs[:i]
                break
        merged, i = [], 0
        while i < len(segs):
            j = i + 1
            if len(segs[i]) == 2:
                while j < len(segs) and len(segs[j]) == 2 and straight(segs[i:j + 1]):
                    j += 1
            merged.append((segs[i][0], segs[j - 1][1]) if j > i + 1 else segs[i])
            i = j
        out.moveTo(*merged[0][0])
        for q in merged:
            (out.lineTo if len(q) == 2 else out.quadTo if len(q) == 3 else out.cubicTo)(
                *(v for pt in q[1:] for v in pt))
        out.close()
    return out


# name -> (unicode, recipe or alias base)
GLYPHS = {
    # Greek capitals that are Latin letters
    'uni0391': (0x0391, 'A'), 'uni0392': (0x0392, 'B'), 'uni0395': (0x0395, 'E'),
    'uni0396': (0x0396, 'Z'), 'uni0397': (0x0397, 'H'), 'uni0399': (0x0399, 'I'),
    'uni039A': (0x039A, 'K'), 'uni039C': (0x039C, 'M'), 'uni039D': (0x039D, 'N'),
    'uni039F': (0x039F, 'O'), 'uni03A1': (0x03A1, 'P'), 'uni03A4': (0x03A4, 'T'),
    'uni03A5': (0x03A5, 'Y'), 'uni03A7': (0x03A7, 'X'),
    # drawn capitals
    'uni0393': (0x0393, r_Gamma), 'uni0398': (0x0398, r_Theta), 'uni039B': (0x039B, r_Lambda),
    'uni039E': (0x039E, r_Xi), 'uni03A6': (0x03A6, r_Phi), 'uni03A8': (0x03A8, r_Psi),
    # lowercase
    'uni03BF': (0x03BF, 'o'), 'uni03B9': (0x03B9, 'ı'), 'uni03BD': (0x03BD, r_nu),
    'uni03B3': (0x03B3, r_gamma), 'uni03B4': (0x03B4, r_delta), 'uni03B5': (0x03B5, r_epsilon),
    'uni03B6': (0x03B6, r_zeta), 'uni03B7': (0x03B7, r_eta), 'uni03B8': (0x03B8, r_theta),
    'uni03D1': (0x03D1, r_theta_symbol),
    'uni03BA': (0x03BA, r_kappa), 'uni03BB': (0x03BB, r_lambda), 'uni03C1': (0x03C1, r_rho),
    'uni03C3': (0x03C3, r_sigma), 'uni03C4': (0x03C4, r_tau), 'uni03C5': (0x03C5, r_upsilon),
    'uni03C6': (0x03C6, r_phi), 'uni03C7': (0x03C7, r_chi), 'uni03C8': (0x03C8, r_psi),
    'uni03C9': (0x03C9, r_omega), 'uni03BE': (0x03BE, r_xi), 'uni03C2': (0x03C2, r_final_sigma), 'uni03D5': (0x03D5, r_phi), 'uni03F5': (0x03F5, r_epsilon_lunate),
    # maths
    'uni2207': (0x2207, r_nabla), 'uni2208': (0x2208, r_element), 'uni2200': (0x2200, r_forall),
    'uni2203': (0x2203, r_exists), 'uni2213': (0x2213, r_minusplus),
    'uni22C5': (0x22C5, '·'), 'uni223C': (0x223C, '~'),
    'uni22A5': (0x22A5, r_perp),
    'uni2209': (0x2209, r_notelement), 'uni2282': (0x2282, r_subset), 'uni2283': (0x2283, r_superset),
    'uni2286': (0x2286, r_subseteq), 'uni2287': (0x2287, r_superseteq),
    'uni2229': (0x2229, r_cap), 'uni222A': (0x222A, r_cup),
    'uni2227': (0x2227, r_and), 'uni2228': (0x2228, r_or),
    'uni21D2': (0x21D2, r_implies), 'uni21D4': (0x21D4, r_iff),
    'uni221D': (0x221D, r_propto), 'uni2225': (0x2225, r_parallel),
    'uni2220': (0x2220, r_angle), 'uni25B3': (0x25B3, r_triangle),
    'uni2300': (0x2300, r_diameter),
}


def draw(font_path, ufo_path, only=None):
    f = Font(font_path)
    keep = set()
    hand = Path(__file__).resolve().parent.parent / 'sources' / 'hand-edited.txt'
    if hand.exists():
        keep = {ln.split('#')[0].strip() for ln in hand.read_text().splitlines()} - {''}
    ufo_path = Path(ufo_path)
    ufo = ufoLib2.Font.open(ufo_path) if ufo_path.exists() else ufoLib2.Font()
    ufo.info.unitsPerEm = f.tt['head'].unitsPerEm
    ufo.info.xHeight, ufo.info.capHeight = f.xh, f.cap
    ufo.info.italicAngle = -f.italic
    for name, (uni, recipe) in GLYPHS.items():
        if name in keep or (only and name not in only):
            continue
        if name in f.tt.getGlyphOrder():
            continue  # the font already has it
        if name in ufo:
            del ufo[name]
        g = ufo.newGlyph(name)
        g.unicodes = [uni]
        if isinstance(recipe, str):
            base = f.name(recipe)
            g.width = f.adv(recipe)
            g.getPen().addComponent(base, (1, 0, 0, 1, 0, 0))
            continue
        outline, width = recipe(f)
        outline = slant(_merge_lines(outline), f.italic)
        g.width = width
        outline.draw(g.getPen())
    ufo.save(ufo_path, overwrite=True)
    return f


if __name__ == '__main__':
    draw(sys.argv[1], sys.argv[2], set(sys.argv[3:]) or None)
