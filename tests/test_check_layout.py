import tempfile
import unittest
from pathlib import Path

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

from scripts import check_layout


def font(path, family='odv Grotesk Technical', a=1200, kern=-80, ascent=2000, extra=''):
    chars = {ord(c): f'g{ord(c)}' for c in dict.fromkeys(check_layout.TEXT + ''.join(check_layout.NOTES) + extra)}
    order = ['.notdef', *chars.values()]
    fb = FontBuilder(2048)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap(chars)
    fb.setupGlyf({n: TTGlyphPen(None).glyph() for n in order})
    fb.setupHorizontalMetrics({n: (a if n == 'g97' else 1100, 0) for n in order})
    fb.setupHorizontalHeader(ascent=ascent, descent=-528)
    fb.setupOS2(sTypoAscender=ascent, sTypoDescender=-528, usWinAscent=ascent, usWinDescent=528)
    fb.setupNameTable({'familyName': family, 'styleName': 'Regular', 'psName': 'x-Regular'})
    fb.setupPost()
    addOpenTypeFeaturesFromString(fb.font, f'feature kern {{ pos g65 g86 {kern}; }} kern;')
    fb.save(path)


class LayoutTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.old, self.new = Path(folder.name) / 'old', Path(folder.name) / 'new'
        for d in (self.old, self.new):
            d.mkdir()
        font(self.old / 'odvGroteskTechnical-Regular.ttf')

    def kinds(self, **changes):
        font(self.new / 'odvGroteskTechnical-Regular.ttf', **changes)
        found = check_layout.compare(*(check_layout.Face(d / 'odvGroteskTechnical-Regular.ttf') for d in (self.old, self.new)))
        return {k for k, v in found.items() if v}

    def test_same_font(self):
        self.assertEqual(self.kinds(), set())

    def test_new_characters_are_fine(self):
        self.assertEqual(self.kinds(extra='□₂'), set())

    def test_one_width(self):
        # too little to push a word over in this font, whose other widths are all equal
        self.assertEqual(self.kinds(a=1201), {'widths'})

    def test_a_width_that_moves_lines(self):
        self.assertEqual(self.kinds(a=1700), {'widths', 'line breaks'})

    def test_kerning_alone(self):
        self.assertEqual(self.kinds(kern=-60), {'kerning'})

    def test_line_height(self):
        self.assertEqual(self.kinds(ascent=2010), {'line height'})

    def test_family_name(self):
        self.assertEqual(self.kinds(family='odv Grotesk Tech'), {'names'})

    def test_only_a_held_family_fails(self):
        font(self.new / 'odvGroteskTechnical-Regular.ttf', a=1210)
        self.assertEqual(check_layout.report(self.old, self.new)[1], [])
        self.assertEqual(check_layout.report(self.old, self.new, ['odvGrotesk'])[1], [])
        text, broken = check_layout.report(self.old, self.new, ['odvGroteskTechnical'])
        self.assertEqual(broken, ['odv Grotesk Technical'])
        self.assertIn('text can move', text)

    def test_a_style_that_goes_fails_when_held(self):
        text, broken = check_layout.report(self.old, self.new, ['odvGroteskTechnical'])
        self.assertIn('Styles gone: Regular', text)
        self.assertTrue(broken)


if __name__ == '__main__':
    unittest.main()
