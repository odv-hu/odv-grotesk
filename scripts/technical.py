"""odv Grotesk Technical: odv Grotesk for drawings and schedules (issue #52).

    technical(tt)    # a finished odv Grotesk style in, the same style of Technical out

The letters, their widths and their kerning are odv Grotesk's, taken from the finished
font. What differs:

  - a family name of its own, so both can be installed side by side, and a drawing set
    in Technical does not move when odv Grotesk is updated;
  - one line height. odv Grotesk carries two, 2528 units and, for older Windows
    programs, 3070; here every program gets 2528;
  - characters drawings need: subscripts ₀-₉, the hyphens U+2010 and U+2011 (no line
    break), spaces of fixed width and □ for square sections, beside ⌀.

It has no Medium: Windows puts Medium in a family of its own, "... Technical Medium",
macOS in the main one, so a drawing set in it can lose its font on the way between the
two. Regular, Bold and their italics have the same family name on both.

Until 1.0 the widths and the line height may still change.
"""
import io
import math

import numpy as np
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

import polish

FAMILY, PS_FAMILY = 'odv Grotesk Technical', 'odvGroteskTechnical'
STYLES = ('Regular', 'Bold', 'Italic', 'BoldItalic')   # one family name on macOS and Windows
FIGURES = ('zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine')
DROP = 280           # units a subscript's foot is under the baseline: centred on it by a
                     # third, clear of the line below, about as low as ² stands high
SQUARE = 0.91        # the side of □ in capital heights: a square as tall as ⌀ looks larger
EM, THIN, HAIR = 2048, 0.17, 0.08
LINE = (2000, 528)   # above and below the baseline, in every table


def _contours(tt, name):
    glyf = tt['glyf']
    coords, ends, flags = glyf[name].getCoordinates(glyf)
    out, start = [], 0
    for e in ends:
        pts = [(complex(*coords[i]), bool(flags[i] & 1)) for i in range(start, e + 1)]
        out.append(polish._sample(polish._segments(pts)))
        start = e + 1
    return out


def _stroke(tt, name, level):
    """The first stroke crossed in `name`: by a level line at half height (level), or
    by an upright one through the middle."""
    lines = [q if level else q.imag + 1j * q.real for q in _contours(tt, name)]
    q = np.concatenate(lines)
    at = (q.imag.min() + q.imag.max()) / 2 + 0.137
    xs = []
    for q in lines:
        a, b = q[:-1], q[1:]
        hit = (a.imag <= at) != (b.imag <= at)
        xs += list(a.real[hit] + (at - a.imag[hit]) * (b.real - a.real)[hit] / (b.imag - a.imag)[hit])
    xs.sort()
    return round(xs[1] - xs[0])


def _square(tt, slope):
    """□: upright sides and level bars in the weights of 0, centred on the figures."""
    v, h = _stroke(tt, 'zero', True), _stroke(tt, 'zero', False)
    cap = tt['OS/2'].sCapHeight
    side, lsb = round(SQUARE * cap), tt['hmtx']['H'][1] if not slope else round(0.075 * EM)
    y0 = round((cap - side) / 2)
    pen = TTGlyphPen(None)
    mid = tt['OS/2'].sxHeight / 2                    # the italic slants about here

    def box(x0, y0, x1, y1):
        return [(round(x + (y - mid) * slope), y) for x, y in ((x0, y0), (x0, y1), (x1, y1), (x1, y0))]
    for pts in (box(lsb, y0, lsb + side, y0 + side),
                box(lsb + v, y0 + h, lsb + side - v, y0 + side - h)[::-1]):
        pen.moveTo(pts[0])
        for p in pts[1:]:
            pen.lineTo(p)
        pen.closePath()
    return pen.glyph(), side + 2 * lsb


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


def add_characters(tt):
    slope = math.tan(math.radians(-tt['post'].italicAngle))
    glyphs = tt.getGlyphSet()
    for i, figure in enumerate(FIGURES):
        pen = TTGlyphPen(glyphs)
        pen.addComponent(f'{figure}.dnom', (1, 0, 0, 1, round(-DROP * slope), -DROP))
        _add(tt, f'uni208{i}', chr(0x2080 + i), pen.glyph(), tt['hmtx'][f'{figure}.dnom'][0])
    for char in '\u2010\u2011':                      # the hyphen itself, kerning and all
        _map(tt, tt.getBestCmap()[ord('-')], char)
    cmap = tt.getBestCmap()
    figure, period = (tt['hmtx'][cmap[ord(c)]][0] for c in '0.')
    for code, width in ((0x2002, EM / 2), (0x2003, EM), (0x2007, figure), (0x2008, period),
                        (0x2009, THIN * EM), (0x200A, HAIR * EM), (0x202F, THIN * EM)):
        _add(tt, f'uni{code:04X}', chr(code), TTGlyphPen(None).glyph(), width)
    _add(tt, 'uni25A1', '□', *_square(tt, slope))
    tt.setGlyphOrder(tt['glyf'].glyphOrder)


def rename(tt):
    for rec in tt['name'].names:
        s = rec.toUnicode()
        if rec.nameID in (1, 3, 4, 6, 16, 18, 21):
            rec.string = s.replace('odv Grotesk', FAMILY).replace('odvGrotesk', PS_FAMILY)


def one_line_height(tt):
    up, down = LINE
    hhea, os2 = tt['hhea'], tt['OS/2']
    hhea.ascent, hhea.descent, hhea.lineGap = up, -down, 0
    os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap = up, -down, 0
    os2.usWinAscent, os2.usWinDescent = up, down
    os2.fsSelection |= 1 << 7                        # USE_TYPO_METRICS


def technical(tt):
    raw = io.BytesIO()
    tt.save(raw)
    new = TTFont(io.BytesIO(raw.getvalue()))
    add_characters(new)
    one_line_height(new)
    rename(new)
    new['OS/2'].recalcUnicodeRanges(new)
    raw = io.BytesIO()
    new.save(raw)
    new = TTFont(io.BytesIO(raw.getvalue()))
    differences = list(compare(TTFont(io.BytesIO(_bytes(tt))), new))
    assert not differences, differences[:9]
    return new


def _bytes(tt):
    raw = io.BytesIO()
    tt.save(raw)
    return raw.getvalue()


def compare(grotesk, tech):
    """Where a character of odv Grotesk is drawn, spaced or mapped differently in Technical."""
    a, b = grotesk.getBestCmap(), tech.getBestCmap()
    for code, name in a.items():
        if b.get(code) != name:
            yield f'U+{code:04X} maps to {b.get(code)}, not {name}'
    ga, gb = grotesk['glyf'], tech['glyf']
    for name in grotesk.getGlyphOrder():
        if grotesk['hmtx'][name] != tech['hmtx'][name]:
            yield f'{name}: width or side differs'
        x, y = ga[name].getCoordinates(ga), gb[name].getCoordinates(gb)
        if (list(x[0]), list(x[1]), bytes(x[2])) != (list(y[0]), list(y[1]), bytes(y[2])):
            yield f'{name}: outline differs'
    for tag in ('GPOS', 'GSUB'):
        if grotesk[tag].compile(grotesk) != tech[tag].compile(tech):
            yield f'{tag} differs'
