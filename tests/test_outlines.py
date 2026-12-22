import unittest
from scripts.check_outlines import regressions


class OutlineTest(unittest.TestCase):
    def test_existing_turn_and_regression(self):
        def shape(y):
            return [((0, True), (100, False), (200, True), (300+y*1j, False), (400+100j, True))]
        self.assertFalse(list(regressions(shape(2), shape(2))))
        self.assertIn('turn-deg', [k for k, p, v in regressions(shape(2), shape(5)) if p == 200])

    def test_spur(self):
        self.assertIn(('spur', 100, 1), list(regressions([], [((0, True), (100, True),
                      (50, True), (50j, True))])))

    def test_curvature(self):
        shape = [((10j, True), (100, False), (200, True), (300, False), (400+40j, True))]
        self.assertIn(('curvature-ratio', 200, 4), list(regressions([], shape)))
