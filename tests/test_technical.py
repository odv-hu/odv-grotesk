import unittest

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

from scripts import check_outlines  # noqa: F401  (puts scripts/ on the path)
import technical


def box(x0, y0, x1, y1, inner=None):
    pen = TTGlyphPen(None)
    pts = [[(x0, y0), (x0, y1), (x1, y1), (x1, y0)]]
    if inner:
        a, b = inner
        pts.append([(x0 + a, y0 + b), (x1 - a, y0 + b), (x1 - a, y1 - b), (x0 + a, y1 - b)])
    for c in pts:
        pen.moveTo(c[0])
        for p in c[1:]:
            pen.lineTo(p)
        pen.closePath()
    return pen.glyph()


def font():
    figures = list(technical.FIGURES)
    order = ['.notdef', 'H', 'hyphen', 'period', *figures, *(f'{f}.dnom' for f in figures)]
    fb = FontBuilder(2048)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap({ord('H'): 'H', ord('-'): 'hyphen', ord('.'): 'period',
                          **{ord('0') + i: f for i, f in enumerate(figures)}})
    glyphs = {'.notdef': TTGlyphPen(None).glyph(), 'H': box(164, 0, 1310, 1440), 'hyphen': box(100, 500, 800, 700),
              'period': box(190, 0, 380, 190)}
    for f in figures:
        glyphs[f] = box(100, 0, 1100, 1440, (170, 140))
        glyphs[f'{f}.dnom'] = box(60, 0, 690, 880, (120, 100))
    fb.setupGlyf(glyphs)
    fb.setupHorizontalMetrics({n: (1200, getattr(glyphs[n], 'xMin', 0) if n != '.notdef' else 0) for n in order})
    fb.setupHorizontalHeader(ascent=2000, descent=-528)
    fb.setupOS2(sTypoAscender=2000, sTypoDescender=-528, usWinAscent=2502, usWinDescent=568,
                sxHeight=1080, sCapHeight=1440)
    fb.setupNameTable({'familyName': 'odv Grotesk', 'styleName': 'Regular', 'psName': 'odvGrotesk-Regular'})
    fb.setupPost()
    return fb.font


class TechnicalTest(unittest.TestCase):
    def setUp(self):
        self.text = font()
        technical_compare, technical.compare = technical.compare, lambda a, b: []   # no GPOS here
        try:
            self.tech = technical.technical(self.text)
        finally:
            technical.compare = technical_compare

    def test_own_name(self):
        name = self.tech['name']
        self.assertEqual(name.getDebugName(1), 'odv Grotesk Technical')
        self.assertEqual(name.getDebugName(6), 'odvGroteskTechnical-Regular')
        self.assertEqual(self.text['name'].getDebugName(1), 'odv Grotesk')

    def test_styles_share_a_family_name(self):
        # Medium is a family of its own on Windows (RIBBI naming), so it stays out
        self.assertEqual(set(technical.STYLES), {'Regular', 'Bold', 'Italic', 'BoldItalic'})

    def test_one_line_height(self):
        os2, hhea = self.tech['OS/2'], self.tech['hhea']
        self.assertEqual({(hhea.ascent, -hhea.descent), (os2.sTypoAscender, -os2.sTypoDescender),
                          (os2.usWinAscent, os2.usWinDescent)}, {(2000, 528)})

    def test_characters(self):
        cmap, hmtx, glyf = self.tech.getBestCmap(), self.tech['hmtx'], self.tech['glyf']
        self.assertEqual(cmap[0x2011], cmap[ord('-')])
        self.assertEqual(hmtx[cmap[0x2007]][0], hmtx['zero'][0])
        self.assertEqual(glyf[cmap[0x2082]].yMin, -technical.DROP)
        square = glyf[cmap[0x25A1]]
        self.assertEqual(square.xMax - square.xMin, square.yMax - square.yMin)
        self.assertEqual(square.yMin + square.yMax, 1440)


if __name__ == '__main__':
    unittest.main()
