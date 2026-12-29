import math
import unittest

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

from scripts import check_outlines  # noqa: F401  (puts scripts/ on the path)
import join_floor


def font(top=1000):
    """An n whose arch leaves the stem at (300, top)."""
    pen = TTGlyphPen(None)
    pen.moveTo((100, 0))
    pen.lineTo((100, 1080))
    pen.lineTo((300, 1080))
    pen.lineTo((300, top - 90))
    pen.qCurveTo((380, 1100), (620, 1100))
    pen.qCurveTo((900, 1100), (900, 700))
    pen.lineTo((900, 0))
    pen.lineTo((700, 0))
    pen.lineTo((700, 680))
    pen.qCurveTo((700, 930), (560, 930))
    pen.qCurveTo((300, 930), (300, 600))
    pen.lineTo((300, 0))
    pen.closePath()
    fb = FontBuilder(2048)
    fb.setupGlyphOrder(['.notdef', 'n'])
    fb.setupCharacterMap({ord('n'): 'n'})
    fb.setupGlyf({'.notdef': TTGlyphPen(None).glyph(), 'n': pen.glyph()})
    fb.setupHorizontalMetrics({'.notdef': (500, 0), 'n': (1000, 100)})
    fb.setupHorizontalHeader()
    fb.setupOS2(sxHeight=1080, usWeightClass=400)
    fb.setupPost()
    return fb.font


class JoinFloorTest(unittest.TestCase):
    def join(self, tt):
        return join_floor.raise_joins(tt, 0.0, 'n')['n'][0]['was']

    def test_thin_join_reaches_the_floor(self):
        tt = font()
        before = self.join(tt)
        floor = before + 0.12
        width, top = tt['hmtx']['n'][0], tt['glyf']['n'].yMax
        self.assertTrue(join_floor.raise_joins(tt, floor, 'n')['n'][0]['moved'])
        self.assertTrue(math.isclose(self.join(tt), floor, abs_tol=join_floor.SLACK))
        self.assertEqual(tt['hmtx']['n'][0], width)
        self.assertLessEqual(abs(tt['glyf']['n'].yMax - top), 2)

    def test_thick_join_is_left_alone(self):
        tt = font()
        before = list(tt['glyf']['n'].coordinates)
        join_floor.raise_joins(tt, self.join(tt) - 0.05, 'n')
        self.assertEqual(list(tt['glyf']['n'].coordinates), before)


if __name__ == '__main__':
    unittest.main()
