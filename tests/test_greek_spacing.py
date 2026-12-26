import unittest

import numpy as np

from scripts.greek_spacing import ACCENTS, CAPS, LOWER, PAIRS, compare, ink_spans, profile, signature


class GreekSpacingTests(unittest.TestCase):
    def test_pair_coverage(self):
        pairs = set(PAIRS)
        self.assertEqual(len(pairs), 2360)
        for a in ACCENTS:
            for b in CAPS + LOWER + ACCENTS:
                self.assertIn(a+b, pairs)
                self.assertIn(b+a, pairs)

    def test_disconnected_marks(self):
        lines = [[0, 3, 3+4j, 4j], [6, 9, 9+4j, 6+4j]]
        L, R = profile(lines, np.array([1.5, 5.5]))
        self.assertEqual((L[0],R[0]), (0,9))
        self.assertTrue(np.isinf(L[1]))
        self.assertEqual(ink_spans(lines,1.5), [(0,3),(6,9)])

    def test_normalization_keeps_position(self):
        glyph = dict(g=8, cl=2, dx=0, dy=0, ax=100, ay=0)
        self.assertEqual(signature([glyph]), signature([dict(glyph,cl=3)]))
        self.assertNotEqual(signature([glyph]), signature([dict(glyph,dx=1)]))

    def test_regression(self):
        old = dict(contacts=['Γΐ'], mismatches=[], gaps={'Μά':[9,5]},
                   advances={'Μά':1000},upm=2048)
        new = dict(old, contacts=['Γΐ','δϊ'], gaps={'Μά':[10,60]})
        self.assertEqual(compare(old,new)['newContacts'],['δϊ'])
        self.assertEqual(compare(old,new)['wider'],['Μά'])
