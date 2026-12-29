"""No join thinner than a set share of its stem (issue #27).

Where an arch or a bowl leaves a stem, the stroke is thinnest between the crotch, the
corner where its outside meets the stem, and the counter. Where that is less than the
floor, the outside is moved out: fully at the crotch, fading to nothing at the top or
bottom of the arch. The crotch slides along the stem; the arch keeps its height, the
counter its shape and the letter its width.

Works on the final TrueType outlines, upright and slanted alike.
"""
import array
import math

import numpy as np
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates

import polish

LETTERS = 'nmhurbdpqaþρημα'
# The least join / stem by weight class. Upright: what the n has since 0.4.0, so h m r u
# b d p q a match it. Italic: about halfway there from where its thinnest joins were;
# all the way fills the notch of n h m in Bold Italic and flattens their arches.
FLOOR = {400: 0.64, 500: 0.59, 700: 0.48}
FLOOR_ITALIC = {400: 0.57, 500: 0.53, 700: 0.43}
SLACK = 0.02         # what rounding to whole units may take off again
FIT = (0.9, 1.4, 2.2)       # units the new outside may stray from its exact course


def floor_of(tt):
    table = FLOOR_ITALIC if tt['post'].italicAngle else FLOOR
    return table[tt['OS/2'].usWeightClass]


def _poly(segs, step=3.0):
    return polish._sample(segs, step)


def _through(p, inward, edges):
    """The shortest way from p through the ink to the other side of the stroke: the
    nearest outline point within 60 degrees of `inward` whose edge faces p."""
    d = edges[0] - p
    r = np.abs(d)
    ok = (r > 12) & ((d * inward.conjugate()).real > 0.5 * r)
    # the outline runs with its ink on the right, so on the far side its left faces away
    ok &= (d * (edges[1] * 1j).conjugate()).real > 0
    return r[ok].min() if ok.any() else math.inf


def _edges(contours):
    pts, way = [], []
    for segs in contours:
        q = _poly(segs)
        pts.append((q[:-1] + q[1:]) / 2)
        d = np.diff(q)
        way.append(d / np.abs(d))
    return np.concatenate(pts), np.concatenate(way)


def _joins(contours, slant, ch):
    """[(contour, segment index of the crotch, step)]: step +1 where the arch runs on
    from the crotch, -1 where it runs into it. The other side of the crotch is the stem,
    or in m the end of the first arch."""
    out = []
    for k, segs in enumerate(contours):
        n = len(segs)
        for i in range(n):
            a, b = segs[i - 1], segs[i]
            u, v = a[-1] - a[-2], b[1] - b[0]
            if (u.conjugate() * v).imag <= 0 or polish._angle(u, v) < polish.CORNER:
                continue                                      # not a corner into the ink
            for step, arch in ((1, b), (-1, a)):
                if len(arch) != 3:
                    continue
                w = _side(segs, i, step)
                w = w[min(len(w) - 1, 40)] - w[0]
                if abs(w.real - w.imag * slant) < 0.5 * abs(w) or ch == 'm' and step == 1:
                    out.append((k, i, step))
    return out


def _side(segs, i, step):
    """The edge the crotch at i can slide along, away from it, one point a unit."""
    s = segs[(i - 1) % len(segs)] if step == 1 else segs[i]
    q = _poly([s], 1.0) if len(s) == 3 else s[0] + (s[1] - s[0]) * np.linspace(0, 1, max(2, int(abs(s[1] - s[0]))))
    return q[::-1] if step == 1 else q


def _stem(contours, p, slant, xh):
    """The width of the stem at p: the narrowest ink, measured level, whose edge is in
    line with p, between a third and two thirds of the x-height."""
    best = math.inf
    lines = [_poly(segs) for segs in contours]
    for y in np.linspace(0.34, 0.62, 6) * xh + 0.137:
        xs = []
        for q in lines:
            a, b = q[:-1], q[1:]
            hit = (a.imag <= y) != (b.imag <= y)
            xs += list(a.real[hit] + (y - a.imag[hit]) * (b.real - a.real)[hit] / (b.imag - a.imag)[hit])
        xs.sort()
        x = p.real + (y - p.imag) * slant
        for l, r in zip(xs[::2], xs[1::2]):
            if min(abs(l - x), abs(r - x)) < 45 and r - l > 60:
                best = min(best, r - l)
    return best


def _arch(segs, i, step):
    """The run of segments from the crotch at i to the next point that holds the curve,
    in reading order away from the crotch: (polyline, indices)."""
    n, idx = len(segs), []
    j = i if step == 1 else (i - 1) % n
    while True:
        idx.append(j)
        end = (j + 1) % n if step == 1 else j
        if len(idx) == n or polish._held(segs, end) or len(segs[(j + step) % n]) == 2:
            break
        j = (j + step) % n
    run = [segs[m] for m in (idx if step == 1 else idx[::-1])]
    q = _poly(run)
    return (q if step == 1 else q[::-1]), idx


def _raise(contours, k, i, step, floor, slant, xh):
    """Measure the join whose crotch starts segment i of contour k and, if it is thinner
    than `floor` of its stem, move its outside out. Returns {'was': join / stem} and, if
    it moved, 'moved': True; None if this corner is not a join."""
    segs = contours[k]
    n = len(segs)
    q, idx = _arch(segs, i, step)
    side = _side(segs, i, step)
    edges = _edges(contours)
    # the arch as far as its top or bottom
    y = q.imag
    sign = 1 if y[min(len(y) - 1, 8)] > y[0] else -1
    top = int(np.argmax(sign * y))
    if top < 4 or abs(y[top] - y[0]) < 15:
        return None
    s = np.concatenate(([0], np.cumsum(np.abs(np.diff(q)))))
    d = np.gradient(q)
    out = d / np.abs(d) * (1j if step == 1 else -1j)           # away from the ink
    stem = _stem(contours, q[0], slant, xh)
    if not math.isfinite(stem):
        return None
    near = [t for t in range(0, max(top * 2 // 3, 1), 3)]

    def thin(line, crotch):
        best = _through(crotch, _into(line, side, crotch), edges)
        for t in near:
            if t < len(line):
                best = min(best, _through(line[t], -out[min(t, len(out) - 1)], edges))
        return best

    def moved(gain):
        fade = np.clip(1 - s / s[top], 0, 1)
        line = q + gain * fade * fade * (3 - 2 * fade) * out
        # carried on to the edge along its first direction, then cut where it meets it
        lead = line[0] + (line[0] - line[3]) / abs(line[0] - line[3]) * np.linspace(4 * gain + 40, 0, 40)
        line = np.concatenate((lead[:-1], line))
        for a in range(len(line) - 1, 0, -1):
            hit = _cross(line[a - 1], line[a], side)
            if hit is not None:
                return np.concatenate(([hit[0]], line[a:])), hit[0], hit[1]
        return None
    now = thin(q, q[0])
    if not math.isfinite(now) or now > 0.95 * stem:
        return None
    info = dict(was=float(now / stem))
    if now >= floor * stem:
        return info
    lo, hi = 0.0, 1.2 * (floor * stem - now) + 6
    for _ in range(12):
        g = (lo + hi) / 2
        r = moved(g)
        if r is None:
            hi = g
            continue
        if thin(r[0], r[1]) < floor * stem:
            lo = g
        else:
            hi = g
    r = moved(hi)
    if r is None:
        return info
    line, crotch, cut = r
    crotch = complex(round(crotch.real), round(crotch.imag))
    line = np.concatenate(([crotch], line[np.abs(line - crotch) > 4]))
    after = segs[(idx[-1] + step) % n]
    # the direction the arch ends in, unless a corner
    last = polish._held(segs, (idx[-1] + 1) % n if step == 1 else idx[-1])
    if step == 1:
        t0, t1 = None, None if last == 'corner' else polish._unit(after[1] - after[0])
        path = line
    else:
        t0, t1 = None if last == 'corner' else polish._unit(after[-1] - after[-2]), None
        path = line[::-1]
    run = list(zip(path[:-1], path[1:]))
    for tol in FIT:
        fit = polish._refit(run, t0, t1, tol)
        if fit:
            break
    if not fit:
        return info
    points = [path[0], *fit[1], path[-1]]
    on = [points[0], *((a + b) / 2 for a, b in zip(points[1:-1], points[2:-1])), points[-1]]
    new = [(on[m], points[m + 1], on[m + 1]) for m in range(len(fit[1]))]
    j = (i - 1) % n if step == 1 else i
    o = segs[j]
    if len(o) == 2:
        o = (o[0], crotch) if step == 1 else (crotch, o[1])
    else:                                                      # a curve: the part that is left
        # its handle keeps its direction where it runs on into the rest of the outline
        if step == 1:
            c = polish._aim(o[0] + (o[1] - o[0]) * (1 - cut), o[0], polish._unit(segs[(j - 1) % n][-1] - segs[(j - 1) % n][-2]))
            o = (o[0], c, crotch)
        else:
            c = polish._aim(o[1] + (o[2] - o[1]) * cut, o[2], polish._unit(segs[(j + 1) % n][0] - segs[(j + 1) % n][1]))
            o = (crotch, c, o[2])
    keep = {m: s for m, s in enumerate(segs) if m not in idx}
    keep[j] = o
    first = min(idx) if max(idx) - min(idx) == len(idx) - 1 else (idx[0] if step == 1 else idx[-1])
    order = [(first + z) % n for z in range(n)]
    contours[k] = new + [keep[z] for z in order if z in keep]
    info['moved'] = True
    return info


def _into(line, side, crotch):
    """From the crotch into the ink: opposite to the middle of the white wedge."""
    a = polish._unit(line[min(6, len(line) - 1)] - crotch)
    b = polish._unit(side[min(8, len(side) - 1)] - crotch)
    w = a + b
    return -w / abs(w) if abs(w) > 1e-6 else -a


def _cross(a, b, side):
    """Where the segment a-b meets the polyline `side`: (point, share of side passed)."""
    p, d = side[:-1], np.diff(side)
    e = b - a
    den = (e.conjugate() * d).imag
    den[den == 0] = 1e-12
    t = ((p - a).conjugate() * d).imag / den
    u = ((p - a).conjugate() * e).imag / den
    ok = np.nonzero((t >= 0) & (t <= 1) & (u >= 0) & (u <= 1))[0]
    if not len(ok):
        return None
    k = ok[0]
    return p[k] + u[k] * d[k], (k + u[k]) / len(d)


def raise_joins(tt, floor=None, letters=LETTERS):
    """Apply the floor to `letters`; returns {letter: [{'at', 'was', 'moved'}]}, a join each.
    With floor 0 nothing moves: it only measures."""
    glyf, cmap = tt['glyf'], tt.getBestCmap()
    floor = floor_of(tt) if floor is None else floor
    slant = math.tan(math.radians(-tt['post'].italicAngle))
    report = {}
    for ch in letters:
        g = glyf[cmap[ord(ch)]]
        if g.isComposite():
            continue
        contours, start = [], 0
        for e in g.endPtsOfContours:
            contours.append(polish._segments([(complex(*g.coordinates[i]), bool(g.flags[i] & 1))
                                              for i in range(start, e + 1)]))
            start = e + 1
        found, done = [], []
        while True:
            todo = [(k, i, st, contours[k][i][0]) for k, i, st in _joins(contours, slant, ch)]
            todo = [t for t in todo if not any(t[2] == st and abs(t[3] - p) < 90 for st, p in done)]
            if not todo:
                break
            k, i, st, p = todo[0]
            done.append((st, p))
            info = _raise(contours, k, i, st, floor, slant, tt['OS/2'].sxHeight)
            if info:
                found.append({**info, 'at': p})
        report[ch] = found
        if any('moved' in f for f in found):
            pts, ends = [], []
            for segs in contours:
                c = []
                for s in segs:
                    c.append((s[0], True))
                    if len(s) == 3:
                        c.append((s[1], False))
                m = len(c)
                c = [p for z, p in enumerate(c) if not (p[1] and not c[z - 1][1] and not c[(z + 1) % m][1]
                     and abs(c[z - 1][0] + c[(z + 1) % m][0] - 2 * p[0]) < 0.01)]
                pts += [(math.floor(p.real + .5), math.floor(p.imag + .5), on) for p, on in c]
                ends.append(len(pts) - 1)
            g.coordinates = GlyphCoordinates([(x, y) for x, y, _ in pts])
            g.flags = array.array('B', [int(on) for *_, on in pts])
            g.endPtsOfContours = ends
            g.recalcBounds(glyf)
            tt['hmtx'][cmap[ord(ch)]] = tt['hmtx'][cmap[ord(ch)]][0], g.xMin
    return report


def too_thin(tt):
    """The joins still under the floor, as text, for the outline check."""
    low = floor_of(tt) - SLACK
    for ch, joins in raise_joins(tt, 0.0).items():
        for j in joins:
            if j['was'] < low:
                yield f'{ch} join at {j["at"]:.0f} is {j["was"]:.2f} of its stem, under {floor_of(tt):.2f}'
