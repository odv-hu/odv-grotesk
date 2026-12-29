import unittest

from ufoLib2.objects import Contour, Glyph, Point

from scripts import check_outlines  # noqa: F401  (puts scripts/ on the path)
import drawings


def square(size, name='x', extra=()):
    glyph = Glyph(name, width=size + 100)
    pts = [(0, 0), (size, 0), *extra, (size, size), (0, size)]
    glyph.contours.append(Contour([Point(x, y, 'line') for x, y in pts]))
    return glyph


class DrawingsTest(unittest.TestCase):
    def test_the_drawings_fit_together(self):
        self.assertEqual(list(drawings.problems()), [])

    def test_whole_units_and_handles_in_pairs(self):
        for style in ('Regular', 'Bold', 'Italic', 'BoldItalic', 'Medium', 'MediumItalic'):
            for glyph in drawings.drawings(style):
                for contour in glyph.contours:
                    self.assertTrue(all(p.x == int(p.x) and p.y == int(p.y) for p in contour.points), glyph.name)
                    types = [p.type for p in contour.points]
                    for i, t in enumerate(types):
                        if t == 'curve':
                            self.assertEqual([types[i-1], types[i-2]], [None, None], f'{style} {glyph.name}')

    def test_between(self):
        mid = drawings.between(square(100), square(200), .25)
        self.assertEqual(mid.width, 225)
        self.assertEqual([(p.x, p.y) for p in mid.contours[0].points], [(0, 0), (125, 0), (125, 125), (0, 125)])

    def test_a_jump_in_curvature_is_found(self):
        def arch(left):                                  # two quarters that meet at the top
            glyph = Glyph('arch', width=1100)
            glyph.contours.append(Contour([
                Point(0, 0, 'line'), Point(0, 280), Point(500 - left, 500), Point(500, 500, 'curve', smooth=True),
                Point(780, 500), Point(1000, 280), Point(1000, 0, 'curve')]))
            return glyph
        self.assertEqual(list(drawings.steps(arch(280))), [])
        self.assertEqual([at for at, _ in drawings.steps(arch(200))], [(500, 500)])

    def test_other_points_are_refused(self):
        with self.assertRaises(ValueError):
            drawings.between(square(100), square(200, extra=[(200, 100)]), .25)

    def test_outline_runs_clockwise_without_doubled_points(self):
        glyph = drawings.outline(square(100, extra=[(100, 0)]))
        points = list(glyph.coordinates)
        self.assertEqual(len(points), 4)
        area = sum(a[0]*b[1] - b[0]*a[1] for a, b in zip(points, points[1:] + points[:1]))
        self.assertLess(area, 0)


if __name__ == '__main__':
    unittest.main()
