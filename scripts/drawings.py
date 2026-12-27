"""The outlines of the fonts, from the drawings in drawings/*.ufo.

    apply(tt, style)     # draw every outline of a finished style again

drawings/ holds the letters as cubic Bezier curves with few points, at the extremes, for
Regular, Bold, Italic and Bold Italic. They can be opened and edited in any font editor.
The drawings of a letter in Regular and Bold (and in Italic and Bold Italic) have the same
points in the same order, so Medium has no drawings: it is calculated, a quarter of the
way from Regular to Bold. A letter that is drawn too differently in the two has a drawing
of its own in Medium.ufo and MediumItalic.ufo.

Where two curves run into each other they have the same curvature, not only the same
direction, so a curvature view of a letter shows no steps.

Everything else still comes from the scripts that run before this one: widths, kerning,
features, and the accented letters, which are put together from these drawings.

    python3 scripts/drawings.py     # check that the drawings fit together
"""
import cmath
import math
import sys
from functools import lru_cache
from pathlib import Path

import ufoLib2
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from ufoLib2.objects import Contour, Glyph, Point

import modify

FOLDER = Path(__file__).resolve().parent.parent / 'drawings'
BETWEEN = {'Medium': ('Regular', 'Bold', .25), 'MediumItalic': ('Italic', 'BoldItalic', .25)}
ERROR = .6           # units a TrueType curve may stray from the drawing
STEP = .1            # largest jump in curvature where two curves meet, as a share of it


@lru_cache
def drawings(style):
    return ufoLib2.Font.open(FOLDER / f'{style}.ufo', lazy=False)


def structure(glyph):
    return [[p.type for p in c.points] for c in glyph.contours]


def between(a, b, t):
    """The drawing a share t of the way from a to b."""
    if structure(a) != structure(b):
        raise ValueError(f'{a.name}: the two drawings do not have the same points in the same order')
    mid = Glyph(a.name, width=a.width + (b.width - a.width) * t)
    for c, d in zip(a.contours, b.contours):
        mid.contours.append(Contour([Point(p.x + (q.x - p.x) * t, p.y + (q.y - p.y) * t, p.type, p.smooth)
                                     for p, q in zip(c.points, d.points)]))
    return mid


def drawing(style, name, width):
    """The outline of a letter, in its width."""
    own = drawings(style)
    if name in own or style not in BETWEEN:
        glyph = own[name]
        if glyph.width != width:
            raise ValueError(f'{style} {name}: drawn {glyph.width} wide, but the font has {width} (scripts/space.py)')
        return glyph
    a, b, t = BETWEEN[style]
    glyph = between(drawings(a)[name], drawings(b)[name], t)
    glyph.move(((width - glyph.width) / 2, 0))      # Medium keeps the widths it was released with
    return glyph


def outline(glyph):
    """The drawing as a TrueType glyph."""
    pen = TTGlyphPen(None)
    out = Cu2QuPen(pen, max_err=ERROR, reverse_direction=True)
    record = RecordingPen()
    glyph.draw(record)
    last = None
    for op, args in record.value:
        if op != 'lineTo' or args[-1] != last:      # a point doubled to match the other weight
            getattr(out, op)(*args)
        last = args[-1] if args else None
    glyph = pen.glyph(round=float)
    modify.round_smooth(glyph)                      # whole units, placed so that smooth joins stay smooth
    return glyph


def names(style):
    a = BETWEEN.get(style, (style,))[0]
    return set(drawings(a).keys())


def apply(tt, style):
    glyf, hmtx = tt['glyf'], tt['hmtx']
    outlines = {n for n in tt.getGlyphOrder() if glyf[n].numberOfContours > 0}
    if outlines != names(style):
        raise ValueError(f'{style}: no drawing of {sorted(outlines - names(style))}, '
                         f'no glyph for {sorted(names(style) - outlines)}')
    for name in sorted(outlines):
        glyf[name] = outline(drawing(style, name, hmtx[name][0]))
    for name in tt.getGlyphOrder():                 # composites last: their parts have moved
        if glyf[name].isComposite() or name in outlines:
            glyf[name].recalcBounds(glyf)
            hmtx[name] = hmtx[name][0], glyf[name].xMin
    return len(outlines)


def _bend(a, b, c):
    """Curvature at the end `a` of a cubic with the handle b and the next point c."""
    u, v = b - a, c - b
    return 2 / 3 * (u.conjugate() * v).imag / abs(u) ** 3


def _flat(a, b, c, d):
    """A curve that is as good as a straight line, because it is one in the other weight."""
    return a == d or max(abs(((d - a).conjugate() * (q - a)).imag) for q in (b, c)) < 1.5 * abs(d - a)


def steps(glyph):
    """(point, share) for every join of two curves where the curvature jumps. Left out are
    corners, flat curves, and places where the outline turns from one side to the other."""
    for contour in glyph.contours:
        pts, n = [complex(p.x, p.y) for p in contour.points], len(contour.points)
        for i, p in enumerate(contour.points):
            if p.type != 'curve' or contour.points[(i + 1) % n].type is not None:
                continue
            q = [pts[(i + k) % n] for k in range(-3, 4)]
            u, v = q[3] - q[2], q[4] - q[3]
            if not u or not v or abs(cmath.phase(v / u)) > math.radians(2.5) or _flat(*q[:4]) or _flat(*q[3:]):
                continue
            before, after = -_bend(q[3], q[2], q[1]), _bend(q[3], q[4], q[5])
            if before * after < 0 and min(abs(before), abs(after)) > 3e-4:
                continue
            step = abs(before - after) / max((abs(before) + abs(after)) / 2, 1e-3)
            if step > STEP:
                yield (p.x, p.y), step


def problems():
    for style, (a, b, _) in BETWEEN.items():
        a_, b_, own = drawings(a), drawings(b), drawings(style)
        for name in sorted(set(a_.keys()) ^ set(b_.keys())):
            yield f'{name}: only in one of {a} and {b}'
        for name in sorted(set(a_.keys()) & set(b_.keys())):
            if name not in own and structure(a_[name]) != structure(b_[name]):
                yield f'{name}: other points in {a} than in {b}, and no drawing in {style}'
        for name in own.keys():
            if name not in a_:
                yield f'{name}: in {style}, but not in {a}'
        for weight in (a, b):
            for glyph in drawings(weight):
                for at, step in steps(glyph):
                    yield f'{glyph.name}: the curvature jumps by {step:.0%} at {at} in {weight}'


if __name__ == '__main__':
    found = list(problems())
    print('\n'.join(found) or 'The drawings fit together.')
    sys.exit(bool(found))
