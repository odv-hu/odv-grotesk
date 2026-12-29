import unittest
from scripts.check_outlines import defects, regressions


class OutlineTest(unittest.TestCase):
    def test_existing_turn_and_regression(self):
        def shape(y):
            return [((0, True), (100, False), (200, True), (300+y*1j, False), (400+100j, True))]
        self.assertFalse(list(regressions(shape(2), shape(2))))
        self.assertIn('turn-deg', [k for k, p, v in regressions(shape(2), shape(5)) if p == 200])

    def kinds(self, *points):
        return [k for k, _, _ in defects(list(points))]

    def test_step_in_a_straight_edge(self):
        self.assertEqual(self.kinds((0, True), (200, True), (200+300j, True), (203+300j, True),
                                    (203+600j, True), (600j, True)), ['step'])

    def test_corners_are_not_defects(self):
        self.assertEqual(self.kinds((0, True), (200, True), (200+600j, True), (600j, True)), [])

    def test_sliver(self):
        self.assertEqual(self.kinds((0, True), (12, True), (12+2j, True), (2j, True)), ['sliver'])

    def test_contour_without_on_curve_points(self):
        self.assertIn('no on-curve point', self.kinds((0, False), (200, False), (200+200j, False), (200j, False)))

    def test_anchor_keeps_the_shape(self):
        from scripts.polish import _anchored
        self.assertEqual(_anchored([(0, 0), (201, 0), (200, 200), (0, 200)]),
                         [(100, 200, True), (0, 200, False), (0, 0, False), (201, 0, False), (200, 200, False)])

    def test_bend_on_a_short_piece(self):
        self.assertIn('bend', self.kinds((0, True), (400, True), (400+300j, True), (401+304j, False),
                                         (380+400j, True), (400j, True)))

    def test_spur(self):
        self.assertIn(('spur', 100, 1), list(regressions([], [((0, True), (100, True),
                      (50, True), (50j, True))])))

    def test_curvature(self):
        shape = [((10j, True), (100, False), (200, True), (300, False), (400+40j, True))]
        self.assertIn(('curvature-ratio', 200, 4), list(regressions([], shape)))
