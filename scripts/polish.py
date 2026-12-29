"""Curves written with as few pieces as they need, on the final TrueType outlines.

An eased corner or a tapered terminal comes out of the reshaping as a long string of
quadratics, in a small corner some twenty of them, 3-6 units long. Their points are
then rounded to whole units, and half a unit is a lot on a piece that short: its
direction moves by up to 14 degrees and the curve turns into a chain of small bends.

Here such a curve is fitted again between the points that hold it: corners, the ends of
straight edges, and extremes. The new curve is a chain of off-curve points only.
TrueType puts the on-curve points halfway between them, so the pieces always run into
each other without a kink, rounded or not; only the two ends have to be aimed. The
curve stays within TOL units of the old one, and of the chains that do, the one that
bends most evenly is taken. Curves without a defect are left as they are.
"""
import array
import math
from functools import lru_cache

import numpy as np
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates

TOL = (0.9, 1.4)     # font units the new curve may stray from the old: the second only
                     # where nothing even is within the first, on a curve that waves
CORNER = 25.0        # degrees: a point turning this much is a corner
KINK = (2.0, 1.5)    # degrees, units of sideways travel: a smaller turn that is still
                     # drawn, not left by rounding, is a corner too (Schibsted's §, g)
SEEN = 6             # units: a handle shorter than this is read together with what follows
HANDLE = 12          # units: shorter handles say little about the direction
SHORT = 10           # units: a line this short inside a curve belongs to the curve
STUB = 3             # units: a line this short beside a curve is a leftover, not an edge
DEFECT = 2.0         # degrees of turn at a smooth point that call for a new curve
MOST = 7             # pieces in one curve
MANY, EVENER = 5, 0.6 # a curve of this many pieces without a kink is fitted again where
                     # that takes its unevenness down to this share


def _explicit(pts):
    """[(complex, on)] with the implied on-curve points written out."""
    out = []
    for i, (p, on) in enumerate(pts):
        q, prev = pts[i - 1]
        if not on and not prev:
            out.append(((p + q) / 2, True))
        out.append((p, on))
    return out


def _segments(pts):
    """The contour as [(p0, p1)] lines and [(p0, c, p1)] quadratics, from an on-curve point."""
    P = _explicit(pts)
    k = next(i for i, (_, on) in enumerate(P) if on)
    P = P[k:] + P[:k] + [P[k]]
    out, i = [], 1
    while i < len(P):
        if P[i][1]:
            out.append((P[i - 1][0], P[i][0]))
            i += 1
        else:
            out.append((P[i - 1][0], P[i][0], P[i + 1][0]))
            i += 2
    return out


def _angle(u, v):
    return abs(math.degrees(math.atan2((u.conjugate() * v).imag, (u.conjugate() * v).real)))


def _way(segs, i, step):
    """The direction of the outline from the start of segment i, onwards (step 1) or
    backwards (-1), as a vector to the first point SEEN units away or more: the handle
    itself unless it is too short to have a direction of its own."""
    n, p = len(segs), segs[i][0]
    j = i if step == 1 else (i - 1) % n
    for _ in range(4):
        s = segs[j]
        for z in (s[1:] if step == 1 else s[-2::-1]):
            if abs(z - p) >= SEEN:
                return z - p
        j = (j + step) % n
    return z - p


def _held(segs, i):
    """How the start of segment i holds the curve: 'corner', 'level' (an extreme, with
    its handles along x or y) or None (free to go)."""
    a, b = segs[i - 1], segs[i]
    u, v = a[-1] - a[-2], b[1] - b[0]
    short = min(abs(u), abs(v))
    lines = len(a) == len(b) == 2
    turn = _angle(u, v)
    if short < SEEN and not (lines and short <= STUB):
        # a corner shows both close by and a little further out; a handle of a unit or two
        # that points anywhere shows only close by, a tight curve only further out
        turn = min(turn, _angle(-_way(segs, i, -1), _way(segs, i, 1)))
    if lines:
        return 'corner' if turn > 0 and not (turn < CORNER and short <= SHORT) else None
    if turn >= CORNER:
        return 'corner'
    if short >= HANDLE and turn >= KINK[0] and short * math.sin(math.radians(turn)) >= KINK[1]:
        return 'corner'
    if short >= SHORT and (u.real == v.real == 0 or u.imag == v.imag == 0):
        return 'level'
    return None


def _sample(run, step=2.0):
    """Points along a run of segments, evenly enough, with their lengths from the start."""
    out = [run[0][0]]
    for s in run:
        n = max(4, int(math.ceil(abs(s[-1] - s[0]) / step)))
        for j in range(1, n + 1):
            t = j / n
            out.append(s[0] + t * (s[1] - s[0]) if len(s) == 2 else
                       (1 - t) ** 2 * s[0] + 2 * t * (1 - t) * s[1] + t * t * s[2])
    q = np.array(out)
    keep = np.concatenate(([True], np.abs(np.diff(q)) > 1e-9))
    return q[keep]


@lru_cache(None)
def _basis(k, m=24):
    """Rows of weights of (p0, c1..ck, p1) at m points along each of the k pieces."""
    rows = []
    t = np.arange(m) / m
    for i in range(k):
        for u in t:
            w = np.zeros(k + 2)
            a = np.zeros(k + 2)
            b = np.zeros(k + 2)
            if i == 0:
                a[0] = 1
            else:
                a[i] = a[i + 1] = 0.5
            if i == k - 1:
                b[k + 1] = 1
            else:
                b[i + 1] = b[i + 2] = 0.5
            w += (1 - u) ** 2 * a + u * u * b
            w[i + 1] += 2 * u * (1 - u)
            rows.append(w)
    last = np.zeros(k + 2)
    last[-1] = 1
    return np.array(rows + [last])


def _off(q, curve):
    """The largest distance from the points q to the polyline `curve`."""
    a, d = curve[:-1], np.diff(curve)
    L = np.abs(d) ** 2
    L[L == 0] = 1
    r = q[:, None] - a[None]
    t = np.clip((r * d.conj()).real / L, 0, 1)
    return np.abs(r - t * d).min(axis=1)


def _solve(q, k, t0, t1):
    """Least-squares control points for k pieces; t0, t1: the unit directions the curve
    leaves its first and enters its last point with, or None where that is free."""
    W = _basis(k)
    p0, p1 = q[0], q[-1]
    length = np.concatenate(([0], np.cumsum(np.abs(np.diff(q)))))
    # unknowns: (x, y) of each control point, or its distance along a given direction
    cols = []
    for i in range(1, k + 1):
        if i == 1 and t0 is not None:
            cols.append((i, t0, p0))
        elif i == k and t1 is not None:
            cols.append((i, -t1, p1))
        else:
            cols += [(i, 1, 0), (i, 1j, 0)]
    if k == 1 and t0 is not None and t1 is not None:
        den = (t0.conjugate() * t1).imag
        if abs(den) < 1e-3:
            return None
        return [p0 + t0 * ((p1 - p0).conjugate() * t1).imag / den]
    u = np.linspace(0, 1, len(W))                    # where along q each row should be
    for _ in range(40):
        at = np.interp(u * length[-1], length, q.real) + 1j * np.interp(u * length[-1], length, q.imag)
        rhs = at - W[:, 0] * p0 - W[:, -1] * p1
        A = np.zeros((len(W), len(cols)), complex)
        for j, (i, d, o) in enumerate(cols):
            A[:, j] = W[:, i] * d
        for i, o in {i: o for i, _, o in cols}.items():
            rhs = rhs - W[:, i] * o
        x = np.linalg.lstsq(np.vstack([A.real, A.imag]), np.concatenate([rhs.real, rhs.imag]), rcond=None)[0]
        c = np.zeros(k + 2, complex)
        c[0], c[-1] = p0, p1
        for i, o in {i: o for i, _, o in cols}.items():
            c[i] = o
        for j, (i, d, _) in enumerate(cols):
            c[i] += x[j] * d
        curve = W @ c
        s = np.concatenate(([0], np.cumsum(np.abs(np.diff(curve)))))
        if s[-1] == 0:
            return None
        new = s / s[-1]
        if np.abs(new - u).max() < 1e-4:
            break
        u = new
    return list(c[1:-1])


def _aim(c, p, d):
    """The whole-unit point near c that lies best in direction d from p."""
    best = None
    for dx in range(-3, 4):
        for dy in range(-3, 4):
            r = complex(round(c.real) + dx, round(c.imag) + dy)
            if (r - p).real * d.real + (r - p).imag * d.imag <= 0:
                continue
            cost = _angle(d, r - p) + 0.25 * abs(r - c)
            if best is None or cost < best[0]:
                best = (cost, r)
    return best[1] if best else complex(round(c.real), round(c.imag))


def _turns(points):
    """Signed turns along the control polygon, small ones left out."""
    d = [b - a for a, b in zip(points, points[1:]) if a != b]
    return [(u.conjugate() * v).imag / (abs(u) * abs(v)) for u, v in zip(d, d[1:])]


def _roughness(points):
    """How unevenly a chain of off-curve points between two on-curve ones bends: the
    total change of its curvature from end to end, steps between the pieces included."""
    k = len(points) - 2
    on = [points[0], *((a + b) / 2 for a, b in zip(points[1:-1], points[2:-1])), points[-1]]
    return _variation([(on[i], points[i + 1], on[i + 1]) for i in range(k)])


def _variation(run):
    """The same of any run of segments; a kink counts as a bend HANDLE units long."""
    ks, total = [], 0.0
    for s in run:
        if len(s) == 2:
            ks += [0.0]
            continue
        p0, c, p1 = s
        u, v = c - p0, p1 - c
        if not u or not v:
            continue
        w = (u.conjugate() * v).imag / 2
        k0, k1 = w / abs(u) ** 3, w / abs(v) ** 3
        # a quadratic's curvature may peak on the way (at its vertex)
        d = v - u
        t = -(u.conjugate() * d).real / abs(d) ** 2 if d else -1
        ks += [k0, w / abs(u + t * d) ** 3, k1] if 0 < t < 1 and u + t * d else [k0, k1]
    total = sum(abs(a - b) for a, b in zip(ks, ks[1:]))
    for a, b in zip(run, run[1:]):
        total += 2 * math.radians(_angle(a[-1] - a[-2], b[1] - b[0])) / HANDLE
    return total


def _refit(run, t0, t1, tol=TOL[0]):
    """(unevenness, off-curve points) for the run: of the chains that stay within `tol`
    of it, the one that bends most evenly; None if there is none."""
    q = _sample(run)
    if len(q) < 3:
        return None
    d = np.diff(_sample(run, 6.0))
    way = np.angle(d[1:] / d[:-1])
    bends = way.max() > 0.02 and way.min() < -0.02 and min(way[way > 0].sum(), -way[way < 0].sum()) > 0.15

    few = q[np.unique(np.linspace(0, len(q) - 1, max(30, len(q) // 4)).astype(int))]

    def close(c):
        curve = _basis(len(c), 10) @ np.array([q[0], *c, q[-1]])
        return max(_off(few, curve).max(), _off(curve, q[::2] if len(q) % 2 else q).max()) <= tol

    def cost(c):
        poly = [q[0], *c, q[-1]]
        if any(a == b for a, b in zip(poly, poly[1:])):
            return math.inf
        turns = _turns(poly)
        if not bends and min(turns) < -0.004 and max(turns) > 0.004:
            return math.inf                           # it would wave
        aim = 0
        for t, handle in ((t0, c[0] - q[0]), (t1, q[-1] - c[-1])):
            if t:
                off = _angle(t, handle)
                if off and min(abs(t.real), abs(t.imag)) < 1e-9:
                    return math.inf                   # a level or upright handle stays so
                aim += off
        return _roughness(poly) + 6 * math.radians(aim) / HANDLE

    best = None
    for k in range(1, MOST + 1):
        c = _solve(q, k, t0, t1)
        if c is None:
            continue
        ends = {0: (t0, q[0], 1), k - 1: (t1, q[-1], -1)} if k > 1 else {0: (t0, q[0], 1) if t0 else (t1, q[-1], -1)}
        c = [_aim(z, ends[i][1], ends[i][0] * ends[i][2]) if i in ends and ends[i][0]
             else complex(round(z.real), round(z.imag)) for i, z in enumerate(c)]
        now = cost(c)
        # whole units leave a choice of nearby points: take the evenest within reach
        for _ in range(30):
            step = None
            for i in range(k):
                for m in (1, -1, 1j, -1j, 1 + 1j, 1 - 1j, -1 + 1j, -1 - 1j):
                    e = c[:i] + [c[i] + m] + c[i + 1:]
                    v = cost(e)
                    if v < (step[0] if step else now) - 1e-6 and close(e):
                        step = (v, e)
            if step is None:
                break
            now, c = step
        if now < math.inf and (best is None or now < 0.97 * best[0]) and close(c):
            best = (now, c)
    return best


def _faults(run, t0, t1):
    """Indices of the points of the run (0: its start, len(run): its end) at which it is
    broken: a kink, or either end of a piece too short to have a direction."""
    n, bad = len(run), set()
    if n > 1:
        bad |= {m for i, s in enumerate(run) if abs(s[-1] - s[0]) < SHORT for m in (i, i + 1)}
    into = [t0] + [s[-1] - s[-2] for s in run]
    out = [s[1] - s[0] for s in run] + [t1]
    return bad | {i for i, (u, v) in enumerate(zip(into, out)) if u and v and _angle(u, v) >= DEFECT}


def _repair(run, t0, t1):
    """The run as [(point, on)] after its first point and before its last, with its
    faults fitted again, and whether anything changed. The whole run goes first; where
    no even chain follows all of it, the shortest stretch around each fault that has
    one, between points that lie well on the curve."""
    if len(run) == 1 and len(run[0]) == 2:
        return [], False
    faults = _faults(run, t0, t1)
    if not faults:
        if len(run) < MANY:
            return _points(run), False
        fit = _refit(run, t0, t1)                 # many pieces, no kink: scalloped, perhaps
        if fit and fit[0] < EVENER * _variation(run):
            return [(c, False) for c in fit[1]], True
        return _points(run), False
    for tol in TOL:
        fit = _refit(run, t0, t1, tol)
        if fit:
            return [(c, False) for c in fit[1]], True
    n = len(run)
    good = [0] + [i for i in range(1, n) if i not in faults
                  and min(abs(run[i - 1][-1] - run[i - 1][-2]), abs(run[i][1] - run[i][0])) >= HANDLE] + [n]
    first = min(faults)
    spans = [(j - i, i, j) for i in good for j in good
             if i < j and (i < first or i == 0) and (j > first or j == n) and (i, j) != (0, n)
             and _faults(run[i:j], t0 if i == 0 else None, t1 if j == n else None)]
    for _, i, j in sorted(spans):
        a = t0 if i == 0 else _unit(run[i - 1][-1] - run[i - 1][-2])
        b = t1 if j == n else _unit(run[j][1] - run[j][0])
        fit = _refit(run[i:j], a, b)
        if fit:
            head = _points(run[:i]) + [(run[i][0], True)] if i else []
            out = head + [(c, False) for c in fit[1]]
            if j < n:
                out += [(run[j][0], True)] + _repair(run[j:], b, t1)[0]
            return out, True
    return _points(run), False


def _points(run):
    out = []
    for m, s in enumerate(run):
        if m:
            out.append((s[0], True))
        if len(s) == 3:
            out.append((s[1], False))
    return out


def _unit(d):
    return d / abs(d)


def _without_stubs(segs):
    """The segments without the 1-3 unit lines left between a curve and what it runs
    into (the curve goes on to the far end), and how many went."""
    segs, count, i = list(segs), 0, 0
    while i < len(segs):
        s, h, j = segs[i], (i - 1) % len(segs), (i + 1) % len(segs)
        if len(s) == 2 and abs(s[1] - s[0]) <= STUB and _held(segs, i) == _held(segs, j) == 'corner':
            if len(segs[h]) == 3 and abs(segs[h][2] - segs[h][1]) >= HANDLE:
                segs[h] = (*segs[h][:2], s[1])
            elif len(segs[j]) == 3 and abs(segs[j][1] - segs[j][0]) >= HANDLE:
                segs[j] = (s[0], *segs[j][1:])
            else:
                i += 1
                continue
            del segs[i]
            count += 1
            continue
        i += 1
    return segs, count


def polish_contour(pts):
    """pts: [(complex, on)]. The contour with its broken-up curves fitted again, and how
    many were."""
    if len(pts) < 4 or not any(on for _, on in pts):
        return pts, 0
    segs = [s for s in _segments(pts) if s[0] != s[-1]]
    if all(len(s) == 2 for s in segs):
        return pts, 0
    segs, count = _without_stubs(segs)
    # a short level or upright line inside a curve is its extreme: one point at its middle
    n = len(segs)
    for i in range(n):
        s, a, b = segs[i], segs[i - 1], segs[(i + 1) % n]
        if not (len(s) == 2 and abs(s[1] - s[0]) <= SHORT and len(a) == len(b) == 3):
            continue
        d = s[1] - s[0]
        if (d.real == 0 or d.imag == 0) and _angle(a[2] - a[1], d) < CORNER and _angle(d, b[1] - b[0]) < CORNER:
            m = (s[0] + s[1]) / 2
            m = complex(round(m.real), round(m.imag))
            if abs(a[2] - a[1]) >= SHORT and abs(b[1] - b[0]) >= SHORT and \
                    _angle(a[2] - a[1], d) < DEFECT and _angle(d, b[1] - b[0]) < DEFECT:
                segs[i - 1], segs[(i + 1) % n], segs[i] = (*a[:2], m), (m, *b[1:]), None
    segs = [s for s in segs if s]
    n = len(segs)
    held = [_held(segs, i) for i in range(n)]     # at the start of segment i
    long_ = [len(s) == 2 and abs(s[1] - s[0]) > SHORT for s in segs]
    ends = [i for i in range(n) if held[i] or long_[i] or long_[i - 1]]
    if not ends:
        return pts, 0
    out = []
    for e, i in enumerate(ends):
        j = ends[(e + 1) % len(ends)]
        run = [segs[(i + m) % n] for m in range((j - i) % n or n)]
        out.append((run[0][0], True))
        if len(run) == 1 and len(run[0]) == 2:
            continue
        before, after = segs[i - 1], segs[j]

        def direction(kind, line, own):
            if kind == 'corner':
                return None
            if len(line) == 2 and abs(line[1] - line[0]) > SHORT:
                return _unit(line[1] - line[0])
            return _unit(own)
        t0 = direction(held[i], before, run[0][1] - run[0][0])
        t1 = direction(held[j], after, run[-1][-1] - run[-1][-2])
        inner, changed = _repair(run, t0, t1)
        out += inner
        count += changed
    if not count:
        return pts, 0
    # points that lie halfway between their neighbours are implied again
    z = [p for i, p in enumerate(out)
         if not (p[1] and not out[i - 1][1] and not out[(i + 1) % len(out)][1]
                 and abs(out[i - 1][0] + out[(i + 1) % len(out)][0] - 2 * p[0]) < 0.01)]
    if any(p.real % 1 or p.imag % 1 for p, _ in z):             # an implied point half a unit off
        z = [(complex(math.floor(p.real + 0.5), math.floor(p.imag + 0.5)), on) for p, on in z]
    return z, count


def polish(tt, skip=()):
    """polish_contour over every simple glyph; names in `skip` are left alone.
    Returns {glyph: curves fitted again}."""
    glyf, done = tt['glyf'], {}
    for name in tt.getGlyphOrder():
        g = glyf[name]
        if name in skip or g.isComposite() or g.numberOfContours <= 0:
            continue
        pts, ends, total, start = [], [], 0, 0
        for e in g.endPtsOfContours:
            c = [(complex(*g.coordinates[i]), bool(g.flags[i] & 1)) for i in range(start, e + 1)]
            start = e + 1
            c, count = polish_contour(c)
            total += count
            pts += c
            ends.append(len(pts) - 1)
        if not total:
            continue
        g.coordinates = GlyphCoordinates([(int(p.real), int(p.imag)) for p, _ in pts])
        g.flags = array.array('B', [int(on) for _, on in pts])
        g.endPtsOfContours = ends
        g.recalcBounds(glyf)
        tt['hmtx'][name] = tt['hmtx'][name][0], g.xMin
        done[name] = total
    return done


def _anchored(pts):
    """A contour of off-curve points only, [(x, y)], as [(x, y, on)] with one of the
    points TrueType implies halfway between them written out: at an extreme if it can,
    and where that is a whole unit, so the shape stays exactly as it was."""
    n = len(pts)

    def cost(i):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        return ((x0 + x1) % 2 + (y0 + y1) % 2, x0 != x1 and y0 != y1)
    i = min(range(n), key=cost)
    (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
    rest = pts[i + 1:] + pts[:i + 1]
    return [((x0 + x1) // 2, (y0 + y1) // 2, True)] + [(x, y, False) for x, y in rest]


def anchor(tt):
    """Give every contour an on-curve point. TrueType allows contours without one, but
    not every CAD program and PDF writer reads them. Returns the names of the glyphs changed."""
    glyf, done = tt['glyf'], []
    for name in tt.getGlyphOrder():
        g = glyf[name]
        if g.isComposite() or g.numberOfContours <= 0:
            continue
        pts, ends, start, changed = [], [], 0, False
        for e in g.endPtsOfContours:
            c = [(*g.coordinates[i], bool(g.flags[i] & 1)) for i in range(start, e + 1)]
            start = e + 1
            if not any(on for *_, on in c):
                c, changed = _anchored([(x, y) for x, y, _ in c]), True
            pts += c
            ends.append(len(pts) - 1)
        if changed:
            g.coordinates = GlyphCoordinates([(x, y) for x, y, _ in pts])
            g.flags = array.array('B', [int(on) for *_, on in pts])
            g.endPtsOfContours = ends
            g.recalcBounds(glyf)
            done.append(name)
    return done
