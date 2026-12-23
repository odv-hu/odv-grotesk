"""Final Greek outline and spacing corrections on the compiled quadratic geometry."""
import math
from array import array
from fontTools.ttLib.tables._g_l_y_f import GlyphCoordinates
from functools import lru_cache

import numpy as np
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables import otTables

import kern
from greek_spacing import ACCENTS, PAIRS, profile
from weight_proof import paths

# 1/64 em. Reserve ink clearance in unkerned text as well.
GAP = 32


def omega(tt, name):
    """Refit both open counters with matched quadratic quarter ellipses.

    Recover the six vertical edges, baseline, inner depth, notch and bar height
    from this weight. Consecutive controls imply exact tangent joins even after
    rounding. Reflect the left lobe before applying the italic shear.
    """
    g = tt["glyf"][name]
    g.recalcBounds(tt["glyf"])
    slope = math.tan(math.radians(-tt['post'].italicAngle))
    points = [(x - y * slope, y) for (x, y), flag in zip(g.coordinates, g.flags) if flag & 1]
    top = max(y for x, y in points)
    bar = max(y for x, y in points if y < top)
    left, inside, far, right = sorted(x for x, y in points if y == top)
    mid = (left + right) / 2
    stem = min(x for x, y in points if y == bar)
    join = max(y for x, y in points if y < bar)
    bottom = g.yMin
    # Vertical cut through the counter: the upper crossing is the actual
    # floor, including extrema between two off-curve points.
    line = next(paths(tt, name))[0]
    cx = (inside + stem) / 2
    floor = max(
        a.imag + (b.imag - a.imag) * (cx - a.real) / (b.real - a.real)
        for a, b in zip(line, line[1:] + line[:1])
        if min(a.real, b.real) <= cx < max(a.real, b.real)
    )
    notch = min(y for x, y in points if abs(x - mid) < 3)
    # The tangent intersections of four equal arcs of a unit quarter circle.
    t = math.tan(math.pi / 16)
    quarter = [
        (
            math.cos(i * math.pi / 8) - t * math.sin(i * math.pi / 8),
            math.sin(i * math.pi / 8) + t * math.cos(i * math.pi / 8),
        )
        for i in range(4)
    ]

    def controls(lo, hi, low):
        cx, rx = (lo + hi) / 2, (hi - lo) / 2
        return [(cx - rx * x, join - (join - low) * y) for x, y in quarter]

    def reflect(p):
        return 2 * mid - p[0], p[1]

    def pt(p):
        x, y = p
        return round(x + y * slope), round(y)

    inner = controls(inside, stem, floor)
    inner += [(inside + stem - x, y) for x, y in reversed(inner)]
    centre = (inside + stem) / 2
    outer = controls(left, 2 * centre - left, bottom)
    # Match the curvature across the last implied midpoint. The first
    # control mirrors its neighbour across the bottom tangent. The next
    # rises in proportion to the remaining distance to the centre notch.
    dx = centre - outer[-1][0]
    run = mid - centre
    x = 0.73 * run
    outer += [(centre + dx, bottom), (centre + x, bottom + (x - dx) * (notch - bottom) / run)]
    pen = TTGlyphPen(None)
    pen.moveTo(pt((left, join)))
    pen.lineTo(pt((left, top)))
    pen.lineTo(pt((inside, top)))
    pen.lineTo(pt((inside, join)))
    pen.qCurveTo(*map(pt, inner), pt((stem, join)))
    pen.lineTo(pt((stem, bar)))
    pen.lineTo(pt(reflect((stem, bar))))
    pen.lineTo(pt(reflect((stem, join))))
    pen.qCurveTo(*(pt(reflect(p)) for p in reversed(inner)), pt((far, join)))
    pen.lineTo(pt((far, top)))
    pen.lineTo(pt((right, top)))
    pen.lineTo(pt((right, join)))
    pen.qCurveTo(*(pt(reflect(p)) for p in outer), pt((mid, notch)))
    pen.qCurveTo(*(pt(p) for p in reversed(outer)), pt((left, join)))
    pen.closePath()
    result = pen.glyph()
    # Snap the tangent handles to the rounded stems on inclined outlines.
    for i, flag in enumerate(result.flags):
        if not flag & 1:
            continue
        for direction in (1, -1):
            j = (i + direction) % len(result.flags)
            if result.flags[j] & 1 and not result.flags[i - direction] & 1:
                x, y = result.coordinates[i]
                u, v = result.coordinates[j]
                if v != y:
                    cy = result.coordinates[i - direction][1]
                    result.coordinates[i - direction] = round(x + (cy - y) * (u - x) / (v - y)), cy
    return result


def sigma(g):
    """Replace the upright bar's one-unit ledge with a horizontal tangent."""
    top = g.yMax
    for i, (x, y) in enumerate(g.coordinates):
        if i < 4 or y != top or g.coordinates[i - 1] != (x, top - 1):
            continue
        x0, y0 = g.coordinates[i - 4]
        x1, y1 = g.coordinates[i - 3]
        # Intersect the incoming tangent with the bar and carry the bowl to
        # its centre. Remove the vertical edge entirely.
        ctrl = round(x1 + (x1 - x0) * (top - y1) / (y1 - y0))
        g.coordinates[i - 2] = ctrl, top
        g.coordinates[i - 1] = round(x + (x - ctrl) * 0.30), top
        del g.coordinates[i]
        del g.flags[i]
        g.endPtsOfContours = [e - 1 if e >= i else e for e in g.endPtsOfContours]
        break

    # Remove tiny curve fragments at horizontal extrema. Extend the incoming
    # and outgoing tangents to a shared horizontal tangent, using the implied
    # midpoint between the two controls to avoid a short flat.
    start, nodes, ends = 0, [], []
    for end in g.endPtsOfContours:
        pts = [
            (x, y, bool(g.flags[i] & 1)) for i in range(start, end + 1) for x, y in [g.coordinates[i]]
        ]
        start = end + 1
        for level in (min(q[1] for q in pts), max(q[1] for q in pts)):
            near = [i for i, (_, y, _) in enumerate(pts) if abs(y - level) <= 8]
            if len(near) < 4 or len(near) == len(pts):
                continue
            first = next(i for i in near if (i - 1) % len(pts) not in near)
            pts = pts[first:] + pts[:first]
            k = len(near)
            if any((q - first) % len(pts) >= k for q in near):
                continue
            if pts[0][2] or pts[k - 1][2] or not (pts[-1][2] and pts[k][2]):
                continue

            def handle(i, j):
                x, y, _ = pts[i]
                u, v, _ = pts[j]
                return (round(x + (level - y) * (u - x) / (v - y)), level, False)

            pts = [handle(-1, -2), handle(k, k + 1)] + pts[k:]
        # A tiny leading quadratic after the bar in the inclined Bold.
        for i in range(2, len(pts) - 2):
            a, b, c, d, e = pts[i - 2 : i + 3]
            if (
                a[2]
                and b[2]
                and not c[2]
                and d[2]
                and not e[2]
                and a[1] == b[1]
                and 0 < b[1] - d[1] < 8
                and abs(b[0] - d[0]) < 8
            ):
                del pts[i : i + 2]
                break

        # Prefer an exact implicit join to a rounded near-midpoint.
        def redundant(i):
            x, y, on = pts[i]
            a, b, prev = pts[i - 1]
            c, d, nxt = pts[(i + 1) % len(pts)]
            return on and not (prev or nxt) and math.hypot(a + c - 2 * x, b + d - 2 * y) <= 4

        nodes.extend(pt for i, pt in enumerate(pts) if not redundant(i))
        ends.append(len(nodes) - 1)
    g.coordinates = GlyphCoordinates([(x, y) for x, y, on in nodes])
    g.flags = array('B', [int(on) for x, y, on in nodes])
    g.endPtsOfContours = ends


def refine(tt):
    cmap, glyf = tt.getBestCmap(), tt['glyf']
    glyph = glyf[cmap[ord('σ')]]
    glyph.recalcBounds(glyf)
    sigma(glyph)
    name = cmap[ord('ω')]
    glyf[name] = omega(tt, name)
    for c in 'σωώ':
        name = cmap[ord(c)]
        glyf[name].recalcBounds(glyf)
        tt['hmtx'][name] = tt['hmtx'][name][0], glyf[name].xMin


def protect_accents(tt):
    """Cover both plain advance-based typesetting and the kern feature.

    Give the affected accented composites enough room even in unkerned CAD
    text. In kerned Greek, take the extra room back for each safe neighbour.
    Keep the original class rules intact, especially the shared Latin classes.
    """
    cmap, glyf, metrics = tt.getBestCmap(), tt['glyf'], tt['hmtx']
    ys = np.arange(-tt['head'].unitsPerEm, 2 * tt['head'].unitsPerEm) + 0.5

    @lru_cache(None)
    def edges(c):
        name = cmap[ord(c)]
        return profile([line for line, _ in paths(tt, name, unslant=False)], ys)

    gaps, left_pad, right_pad = {}, {}, {}
    for a, b in PAIRS:
        advance = metrics[cmap[ord(a)]][0]
        gap = math.floor(float((edges(b)[0] - edges(a)[1]).min()) + advance)
        gaps[a, b] = gap
        if gap < GAP:
            pad, c = (left_pad, b) if b in ACCENTS else (right_pad, a)
            pad[c] = max(pad.get(c, 0), GAP - gap)

    for c in left_pad.keys() | right_pad.keys():
        name = cmap[ord(c)]
        glyph = glyf[name]
        dx = left_pad.get(c, 0)
        if dx:
            for comp in glyph.components:
                comp.x += dx
            glyph.recalcBounds(glyf)
        metrics[name] = metrics[name][0] + dx + right_pad.get(c, 0), glyph.xMin

    k = kern.Kerning(tt)
    if (
        len(k.singles) != 1
        or k.subs[0] is not k.singles[0]
        or k.singles[0].ValueFormat1 != 4
        or k.singles[0].ValueFormat2
    ):
        raise ValueError('Expected a leading pair adjustment table with XAdvance only')
    sub = k.singles[0]
    sets = dict(zip(sub.Coverage.glyphs, sub.PairSet))
    pairs = {(l, r.SecondGlyph): r for l, ps in sets.items() for r in ps.PairValueRecord}
    for (a, b), gap in gaps.items():
        old = k.get(a, b)
        value = max(old, GAP - gap) - right_pad.get(a, 0) - left_pad.get(b, 0)
        if value == old:
            continue
        l, r = cmap[ord(a)], cmap[ord(b)]
        if l not in sets:
            sets[l] = otTables.PairSet()
            sets[l].PairValueRecord = []
        rec = pairs.get((l, r))
        if rec is None:
            rec = otTables.PairValueRecord()
            rec.SecondGlyph, rec.Value1, rec.Value2 = r, None, None
            sets[l].PairValueRecord.append(rec)
        kern._set_x(rec, value)

    for ps in sets.values():
        ps.PairValueRecord.sort(key=lambda r: tt.getGlyphID(r.SecondGlyph))
        ps.PairValueCount = len(ps.PairValueRecord)
    sub.Coverage.glyphs = list(sets)
    sub.PairSet = list(sets.values())
    sub.PairSetCount = len(sub.PairSet)
    kern._sort_coverage(tt, sub, 'PairSet')
