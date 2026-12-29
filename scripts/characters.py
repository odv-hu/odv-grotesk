"""Characters made from the finished letters and signs, for odv Grotesk and Technical.

    add(tt)     # a finished style; the characters below are added to it

They are put together from outlines that are already there, or are plain shapes in their
weights, so they need no drawing of their own in drawings/:

  - subscripts ₀-₉ and the raised signs ⁺ ⁻, for CO₂, m⁻¹ and 10⁻³;
  - the hyphens U+2010 and U+2011 (no line break) and spaces of fixed width, among them the
    thin space and the narrow space without a line break;
  - the fractions ⅓ ⅔ ⅛ ⅜ ⅝ ⅞, their figures as far from the bar as in ½ and ¾;
  - ≅ and ‖;
  - signs for schedules and legends: ✓, the boxes ☐ ☑ □ ■, and ● ▲ ▼ beside ○ △.
"""
import math

import numpy as np
from fontTools.pens.ttGlyphPen import TTGlyphPen

import polish

FIGURES = ('zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine')
FRACTIONS = {'⅓': (1, 3), '⅔': (2, 3), '⅛': (1, 8), '⅜': (3, 8), '⅝': (5, 8), '⅞': (7, 8)}
DROP = 280           # units a subscript's foot is under the baseline: centred on it by a
                     # third, clear of the line below, about as low as ² stands high
SQUARE = 0.91        # the side of □ in capital heights: a square as tall as ⌀ looks larger
RAISED = 0.62        # the length of ⁺ ⁻ as a share of + −: about as wide as a raised figure
CHECK = ((0, 0.50), (0.34, 0), (0.98, 1))    # the bend and the ends of ✓, in shares of its height
CHECK_WEIGHT = 1.15  # ✓ against the bars of +: it stands alone, and its strokes are diagonals
IN_BOX = 0.80        # the height of the ✓ in ☑ as a share of the room inside the box
WAVE_GAP = 1.15      # ≅: the room under the wave, in gaps between the bars of ≡
EM, THIN, HAIR = 2048, 0.17, 0.08


def _contours(tt, name):
    """The outlines of a glyph as dense polygons."""
    glyf = tt['glyf']
    coords, ends, flags = glyf[name].getCoordinates(glyf)
    out, start = [], 0
    for e in ends:
        pts = [(complex(*coords[i]), bool(flags[i] & 1)) for i in range(start, e + 1)]
        out.append(polish._sample(polish._segments(pts)))
        start = e + 1
    return out


def _crossings(lines, at):
    """Where a level line at height `at` crosses the polygons."""
    xs = []
    for q in lines:
        a, b = q[:-1], q[1:]
        hit = (a.imag <= at) != (b.imag <= at)
        xs += list(a.real[hit] + (at - a.imag[hit]) * (b.real - a.real)[hit] / (b.imag - a.imag)[hit])
    return sorted(xs)


def _stroke(tt, name, level, at=.5):
    """The first stroke crossed in `name`: by a level line at half height (level), or
    by an upright one through the middle."""
    lines = [q if level else q.imag + 1j * q.real for q in _contours(tt, name)]
    q = np.concatenate(lines)
    xs = _crossings(lines, q.imag.min() + at * (q.imag.max() - q.imag.min()) + 0.137)
    return round(xs[1] - xs[0])


class _Slant:
    """Upright shapes in, leaned like the rest of an italic, about half the x-height."""

    def __init__(self, tt):
        self.slope = math.tan(math.radians(-tt['post'].italicAngle))
        self.mid = tt['OS/2'].sxHeight / 2

    def __call__(self, points):
        return [(round(x + (y - self.mid) * self.slope), round(y)) for x, y in points]

    def upright(self, points):
        return [(x - (y - self.mid) * self.slope, y) for x, y in points]


def _polygons(*contours):
    """Straight-sided contours, given clockwise (counters the other way round)."""
    pen = TTGlyphPen(None)
    for pts in contours:
        pen.moveTo(pts[0])
        for p in pts[1:]:
            pen.lineTo(p)
        pen.closePath()
    return pen.glyph()


def _box(x0, y0, x1, y1):
    return [(x0, y0), (x0, y1), (x1, y1), (x1, y0)]


def _outer(tt, name):
    """The largest contour of a glyph on its own: ○ and △ filled in."""
    glyf = tt['glyf']
    coords, ends, flags = glyf[name].getCoordinates(glyf)
    parts, start = [], 0
    for e in ends:
        parts.append([(coords[i], flags[i] & 1) for i in range(start, e + 1)])
        start = e + 1
    return max(parts, key=lambda c: max(p[0][0] for p in c) - min(p[0][0] for p in c))


def _filled(points):
    from fontTools.ttLib.tables._g_l_y_f import Glyph, GlyphCoordinates
    from fontTools.ttLib.tables import ttProgram
    g = Glyph()
    g.numberOfContours = 1
    g.endPtsOfContours = [len(points) - 1]
    g.coordinates = GlyphCoordinates([p for p, _ in points])
    g.flags = bytearray(int(on) for _, on in points)
    g.program = ttProgram.Program()
    g.program.fromBytecode(b'')
    return g


def _add(tt, name, char, glyph, width):
    glyf = tt['glyf']
    glyf[name] = glyph
    glyph.recalcBounds(glyf)
    tt['hmtx'][name] = round(width), getattr(glyph, 'xMin', 0)
    if 'GDEF' in tt and tt['GDEF'].table.GlyphClassDef:
        tt['GDEF'].table.GlyphClassDef.classDefs[name] = 1
    _map(tt, name, char)


def _map(tt, name, char):
    for table in tt['cmap'].tables:
        if table.isUnicode():
            table.cmap[ord(char)] = name


def _composite(tt, *parts):
    pen = TTGlyphPen(tt.getGlyphSet())
    for name, x, y in parts:
        pen.addComponent(name, (1, 0, 0, 1, round(x), round(y)))
    return pen.glyph()


# ---------- the characters ----------

def subscripts(tt, lean):
    for i, figure in enumerate(FIGURES):
        _add(tt, f'uni208{i}', chr(0x2080 + i),
             _composite(tt, (f'{figure}.dnom', -DROP * lean.slope, -DROP)), tt['hmtx'][f'{figure}.dnom'][0])


def raised_signs(tt, lean):
    """⁺ ⁻: + and − made shorter, in the weight of the raised 0's level strokes, as high in the raised
    figures as + is in the full ones."""
    glyf, cmap = tt['glyf'], tt.getBestCmap()
    plus, two, zero = cmap[ord('+')], glyf[cmap[ord('²')]], cmap[ord('⁰')]
    t = _stroke(tt, zero, False)
    pts = lean.upright([tuple(p) for p in glyf[plus].getCoordinates(glyf)[0]])
    span = RAISED * (max(x for x, _ in pts) - min(x for x, _ in pts))
    cap = tt['OS/2'].sCapHeight
    foot = two.yMin                                      # flat, on the raised baseline
    tall = tt['glyf'][cmap[ord('¹')]].yMax - foot
    cy = foot + tall * (glyf[plus].yMin + glyf[plus].yMax) / 2 / cap
    side = RAISED * tt['hmtx'][plus][0] / 2 - span / 2    # the room beside +, shortened alike
    x0, x1, cx = side, side + span, side + span / 2
    bar = _box(x0, cy - t / 2, x1, cy + t / 2)
    a, b, c, d = cx - t / 2, cx + t / 2, cy - t / 2, cy + t / 2
    top, low = cy + span / 2, cy - span / 2
    cross = [(a, low), (a, c), (x0, c), (x0, d), (a, d), (a, top), (b, top), (b, d), (x1, d), (x1, c), (b, c), (b, low)]
    width = span + 2 * side
    _add(tt, 'uni207A', '⁺', _polygons(lean(cross)), width)
    _add(tt, 'uni207B', '⁻', _polygons(lean(bar)), width)


def hyphens_and_spaces(tt):
    for char in '\u2010\u2011':                      # the hyphen itself, kerning and all
        _map(tt, tt.getBestCmap()[ord('-')], char)
    cmap = tt.getBestCmap()
    figure, period = (tt['hmtx'][cmap[ord(c)]][0] for c in '0.')
    for code, width in ((0x2002, EM / 2), (0x2003, EM), (0x2007, figure), (0x2008, period),
                        (0x2009, THIN * EM), (0x200A, HAIR * EM), (0x202F, THIN * EM)):
        _add(tt, f'uni{code:04X}', chr(code), TTGlyphPen(None).glyph(), width)


def _gap(left, right):
    """The smallest level distance between two shapes, the left one's right side to the
    right one's left side."""
    lo = max(min(q.imag.min() for q in s) for s in (left, right))
    hi = min(max(q.imag.max() for q in s) for s in (left, right))
    gaps = []
    for y in np.linspace(lo, hi, 80)[1:-1]:
        a, b = _crossings(left, y + .137), _crossings(right, y + .137)
        if a and b:
            gaps.append(b[0] - a[-1])
    return min(gaps)


def fractions(tt):
    glyf, hmtx, cmap = tt['glyf'], tt['hmtx'], tt.getBestCmap()
    parts = lambda c: [(p.glyphName, p.x, p.y) for p in glyf[cmap[ord(c)]].components]
    at = lambda name, x, y=0: [q + complex(x, y) for q in _contours(tt, name)]
    (one, *_), (bar, half_bar, _), (two, half_x, low) = parts('½')
    (three, *_), (_, most_bar, _), _ = parts('¾')
    above = {one: _gap(at(one, 0), at(bar, half_bar)), three: _gap(at(three, 0), at(bar, most_bar))}
    below = _gap(at(bar, half_bar), at(two, half_x, low))
    for char, (top, bottom) in FRACTIONS.items():
        upper, lower = f'{FIGURES[top]}.numr', f'{FIGURES[bottom]}.numr'
        x = round(above.get(upper, above[three]) - _gap(at(upper, 0), at(bar, 0)))
        end = round(x + below - _gap(at(bar, 0), at(lower, 0, low)))
        _add(tt, f'uni{ord(char):04X}', char, _composite(tt, (upper, 0, 0), (bar, x, 0), (lower, end, low)),
             end + hmtx[lower][0] + (hmtx[cmap[ord('½')]][0] - half_x - hmtx[two][0]))


def congruent(tt, lean):
    """≅: the two lower bars of ≡ and ∼ over them, a little further off than the bars are apart."""
    glyf, hmtx, cmap = tt['glyf'], tt['hmtx'], tt.getBestCmap()
    same, tilde = cmap[ord('≡')], cmap[ord('~')]
    bars = sorted(_contours(tt, same), key=lambda q: q.imag.min())
    gap = bars[1].imag.min() - bars[0].imag.max()
    coords, ends, _ = glyf[same].getCoordinates(glyf)
    boxes, start = [], 0
    for e in ends:
        boxes.append([tuple(coords[i]) for i in range(start, e + 1)])
        start = e + 1
    low = sorted(boxes, key=lambda b: min(y for _, y in b))[:2]
    wave = _outer(tt, tilde)
    foot = min(p[1] for p, _ in wave)
    up = round(bars[1].imag.max() + WAVE_GAP * gap - foot)
    down = -round((up + max(p[1] for p, _ in wave) + bars[0].imag.min()) / 2
                  - (bars[0].imag.min() + bars[2].imag.max()) / 2)      # centred where ≡ is
    move = lambda pts, dy: [(round(x + dy * lean.slope), y + dy) for x, y in pts]
    glyph = _polygons(*(move(b, down) for b in low))
    points = move([p for p, _ in wave], up + down)
    glyph.coordinates.extend(points)
    glyph.flags.extend(int(on) for _, on in wave)
    glyph.endPtsOfContours.append(len(glyph.coordinates) - 1)
    glyph.numberOfContours += 1
    _add(tt, 'uni2245', '≅', glyph, hmtx[same][0])


def _tick(height, weight, x=0, y=0):
    """✓: two strokes meeting in a point, their ends cut level like the letters'."""
    (ax, ay), (bx, by), (cx, cy) = [(px * height, py * height) for px, py in CHECK]
    half = lambda dx, dy: weight / 2 * math.hypot(dx, dy) / abs(dy)      # half the stroke, across
    p, q = half(bx - ax, by - ay), half(cx - bx, cy - by)
    s, t = (bx - ax) / (by - ay), (cx - bx) / (cy - by)                  # run per unit height
    line = lambda x0, y0, k: (lambda yy: x0 + k * (yy - y0))
    left_in, left_out = line(ax + p, ay, s), line(ax - p, ay, s)
    right_in, right_out = line(cx - q, cy, t), line(cx + q, cy, t)
    meet = lambda f, g: (g(0) - f(0)) / ((f(1) - f(0)) - (g(1) - g(0)))
    yi, yo = meet(left_in, right_in), meet(left_out, right_out)
    pts = [(left_out(yo), yo), (ax - p, ay), (ax + p, ay), (left_in(yi), yi), (cx - q, cy), (cx + q, cy)]
    k = height / (cy - yo)                                               # as tall as asked, point included
    x0 = min(a for a, _ in pts)
    return [((a - x0) * k + x, (b - yo) * k + y) for a, b in pts]


def signs(tt, lean):
    glyf, hmtx, cmap = tt['glyf'], tt['hmtx'], tt.getBestCmap()
    cap = tt['OS/2'].sCapHeight
    v, h = _stroke(tt, 'zero', True), _stroke(tt, 'zero', False)
    # □ and its kin: upright sides and level bars in the weights of 0, centred on the figures
    side, lsb = round(SQUARE * cap), hmtx['H'][1] if not lean.slope else round(0.075 * EM)
    y0 = round((cap - side) / 2)
    full = _box(lsb, y0, lsb + side, y0 + side)
    hole = _box(lsb + v, y0 + h, lsb + side - v, y0 + side - h)[::-1]
    width = side + 2 * lsb
    _add(tt, 'uni25A1', '□', _polygons(lean(full), lean(hole)), width)
    _map(tt, 'uni25A1', '☐')
    _add(tt, 'uni25A0', '■', _polygons(lean(full)), width)
    weight = CHECK_WEIGHT * _stroke(tt, cmap[ord('+')], True, .2)
    tick = _tick(side, weight)
    _add(tt, 'uni2713', '✓', _polygons(lean([(x + lsb / 2, y + y0) for x, y in tick])),
         max(x for x, _ in tick) + lsb)
    room = side - 2 * max(v, h)
    small = _tick(IN_BOX * room, min(weight, 0.24 * room))
    across = max(x for x, _ in small)
    small = [(x + lsb + (side - across) / 2, y + y0 + (side - IN_BOX * room) / 2) for x, y in small]
    _add(tt, 'uni2611', '☑', _polygons(lean(full), lean(hole), lean(small)), width)
    disc, triangle = _outer(tt, cmap[ord('○')]), _outer(tt, cmap[ord('△')])
    _add(tt, 'uni25CF', '●', _filled(disc), hmtx[cmap[ord('○')]][0])
    _add(tt, 'uni25B2', '▲', _filled(triangle), hmtx[cmap[ord('△')]][0])
    pts = lean.upright([p for p, _ in triangle])
    ends = min(y for _, y in pts) + max(y for _, y in pts)
    over = lean([(x, ends - y) for x, y in pts])[::-1]
    _add(tt, 'uni25BC', '▼', _polygons(over), hmtx[cmap[ord('△')]][0])


def add(tt):
    lean = _Slant(tt)
    before = set(tt.getBestCmap())
    subscripts(tt, lean)
    hyphens_and_spaces(tt)
    raised_signs(tt, lean)
    fractions(tt)
    congruent(tt, lean)
    _map(tt, tt.getBestCmap()[ord('∥')], '‖')
    signs(tt, lean)
    tt.setGlyphOrder(tt['glyf'].glyphOrder)
    return len(set(tt.getBestCmap()) - before)
