"""odv Grotesk Technical: odv Grotesk for drawings and schedules (issue #52).

    technical(tt)    # a finished odv Grotesk style in, the same style of Technical out

The letters, their widths and their kerning are odv Grotesk's, taken from the finished
font, and so are the signs for drawings (scripts/characters.py). What differs:

  - a family name of its own, so both can be installed side by side, and a drawing set
    in Technical does not move when odv Grotesk is updated;
  - one line height. odv Grotesk carries two, 2528 units and, for older Windows
    programs, 3070; here every program gets 2528.

It has no Medium: Windows puts Medium in a family of its own, "... Technical Medium",
macOS in the main one, so a drawing set in it can lose its font on the way between the
two. Regular, Bold and their italics have the same family name on both.

Until 1.0 the widths and the line height may still change.
"""
import io

from fontTools.ttLib import TTFont

FAMILY, PS_FAMILY = 'odv Grotesk Technical', 'odvGroteskTechnical'
STYLES = ('Regular', 'Bold', 'Italic', 'BoldItalic')   # one family name on macOS and Windows
LINE = (2000, 528)   # above and below the baseline, in every table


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
