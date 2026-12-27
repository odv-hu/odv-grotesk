import unittest

import numpy as np

from tests.test_technical import font
import characters


class CharactersTest(unittest.TestCase):
    def setUp(self):
        self.tt = font()
        self.lean = characters._Slant(self.tt)

    def test_subscripts_hang_below_the_baseline(self):
        characters.subscripts(self.tt, self.lean)
        two = self.tt['glyf'][self.tt.getBestCmap()[0x2082]]
        self.assertEqual(two.yMin, -characters.DROP)

    def test_hyphens_and_spaces(self):
        characters.hyphens_and_spaces(self.tt)
        cmap, hmtx = self.tt.getBestCmap(), self.tt['hmtx']
        self.assertEqual({cmap[0x2010], cmap[0x2011]}, {cmap[ord('-')]})
        self.assertEqual(hmtx[cmap[0x2007]][0], hmtx['zero'][0])
        self.assertEqual(hmtx[cmap[0x202F]], hmtx[cmap[0x2009]])

    def test_tick_is_as_tall_as_asked_and_starts_at_the_left(self):
        points = characters._tick(1000, 150)
        self.assertAlmostEqual(min(y for _, y in points), 0)
        self.assertAlmostEqual(max(y for _, y in points), 1000)
        self.assertAlmostEqual(min(x for x, _ in points), 0)

    def test_gap_is_the_smallest_level_distance(self):
        box = lambda x0, x1: [np.array([x0, x0 + 100j, x1 + 100j, x1, x0])]
        self.assertAlmostEqual(characters._gap(box(0, 50), box(80, 120)), 30)


if __name__ == '__main__':
    unittest.main()
