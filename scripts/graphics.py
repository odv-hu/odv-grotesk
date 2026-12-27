"""The pictures in the README: preview/cover, outlines, curvature, details, weights and use.

    python3 scripts/build.py && python3 scripts/graphics.py

Text comes from the built fonts, points and handles from drawings/. Everything is an
outline, so no font is needed to view the files. Needs uharfbuzz (requirements-check.txt).
"""
import cmath
import math

from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen

import drawings
from specimen import ROOT, Face

OUT = ROOT / 'preview'
W = 1600
# odv's colours, as on odv.hu and in odv.sty: ink on white, warm greys and pale tints, no accent
WHITE, INK, MUTED, TILE = '#ffffff', '#161514', '#6b655e', '#e7e5e1'
BLUE, GREEN, YELLOW, PEACH, ROSE = '#d7e1ec', '#dde6d3', '#f3e8c7', '#f2ddcb', '#f4dcd6'
COMB = 26000          # units a comb tooth is long for a curvature of 1
TEETH = 11            # units between two teeth


def outline(style, char, faces):
    """The drawing of a letter: closed contours of lines (2 points) and curves (4)."""
    face, glyf = faces[style], faces[style].tt['glyf']
    pen = RecordingPen()

    def draw(name, dx=0, dy=0):
        if glyf[name].isComposite():                 # i is ı and a dot
            for part in glyf[name].components:
                draw(part.glyphName, dx + part.x, dy + part.y)
        else:
            drawings.drawings(style)[name].draw(TransformPen(pen, (1, 0, 0, 1, dx, dy)))
    draw(face.cmap[ord(char)])
    out, at = [], None
    for op, args in pen.value:
        pts = [complex(*p) for p in args]
        if op == 'moveTo':
            out.append([])
            at = first = pts[0]
        elif op == 'lineTo':
            out[-1].append((at, pts[0]))
            at = pts[0]
        elif op == 'curveTo':
            out[-1].append((at, *pts))
            at = pts[-1]
        elif at != first:
            out[-1].append((at, first))
    return [[s for s in c if s[0] != s[-1]] for c in out]


def num(v):
    return f'{v:.1f}'.rstrip('0').rstrip('.')


class Place:
    """Letter units to picture units: the baseline origin at (x, y), scaled by k."""

    def __init__(self, x, y, k):
        self.x, self.y, self.k = x, y, k

    def __call__(self, p):
        return f'{num(self.x + p.real * self.k)} {num(self.y - p.imag * self.k)}'

    def path(self, contours):
        return ''.join('M' + self(c[0][0]) + ''.join(
            ('L' if len(s) == 2 else 'C') + ' '.join(map(self, s[1:])) for s in c) + 'Z' for c in contours)

    def points(self, contours, colour, ground, size=1.0):
        """Handles with rings, points as dots: round where the outline runs on, square at corners."""
        rods, rings, dots = '', '', ''
        for c in contours:
            for i, s in enumerate(c):
                if len(s) == 4:
                    for a, b in ((s[0], s[1]), (s[3], s[2])):
                        rods += f'M{self(a)}L{self(b)}'
                        x, y = self(b).split()
                        rings += f'<circle cx="{x}" cy="{y}" r="{num(3.6 * size)}"/>'
                into, out = s[0] - c[i - 1][-2], s[1] - s[0]
                x, y = (float(v) for v in self(s[0]).split())
                r = 5 * size
                if into and out and abs(cmath.phase(out / into)) < math.radians(3):
                    dots += f'<circle cx="{num(x)}" cy="{num(y)}" r="{num(r)}"/>'
                else:
                    dots += f'<rect x="{num(x - r)}" y="{num(y - r)}" width="{num(2 * r)}" height="{num(2 * r)}"/>'
        return (f'<path d="{rods}" stroke="{colour}" stroke-width="{num(1.5 * size)}" fill="none"/>'
                f'<g fill="{ground}" stroke="{colour}" stroke-width="{num(1.5 * size)}">{rings}</g>'
                f'<g fill="{colour}">{dots}</g>')

    def comb(self, contours, colour, length=COMB, width=1.0):
        """Curvature along the curves, as teeth standing on the outline, and the line of their tips."""
        teeth, line = '', ''
        for c in contours:
            on = False
            for s in c:
                if len(s) == 2:
                    on = False
                    continue
                n = max(8, round(abs(s[3] - s[0]) / TEETH))
                for i in range(n + 1):
                    t = i / n
                    p = (1-t)**3*s[0] + 3*t*(1-t)**2*s[1] + 3*t*t*(1-t)*s[2] + t**3*s[3]
                    v = 3*((1-t)**2*(s[1]-s[0]) + 2*t*(1-t)*(s[2]-s[1]) + t*t*(s[3]-s[2]))
                    a = 6*((1-t)*(s[2]-2*s[1]+s[0]) + t*(s[3]-2*s[2]+s[1]))
                    tip = p - 1j * v / abs(v) * (v.conjugate() * a).imag / abs(v) ** 3 * length
                    if i or not on:
                        teeth += f'M{self(p)}L{self(tip)}'
                    line += ('L' if on else 'M') + self(tip)
                    on = True
        return (f'<path d="{teeth}" stroke="{colour}" stroke-width="{num(.9 * width)}" opacity=".5" fill="none"/>'
                f'<path d="{line}" stroke="{colour}" stroke-width="{num(2.4 * width)}" fill="none" stroke-linejoin="round"/>')


class Picture:
    def __init__(self, faces, height, ground, title):
        self.faces, self.h, self.title = faces, height, title
        self.used, self.body = set(), [f'<rect width="{W}" height="{height}" fill="{ground}"/>']

    def add(self, svg):
        self.body.append(svg)

    def block(self, x, y, w, h, colour):
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{colour}"/>')

    def text(self, s, x, y, size, colour, style='Regular', align=0):
        """A kerned line; align 0 from x on, 1 up to x. Returns its width."""
        face = self.faces[style]
        svg, w = face.text(s, x, y, size, 'x')
        if align:
            svg, w = face.text(s, x - w, y, size, 'x')
        self.used.add(style)
        self.add(f'<g fill="{colour}">' + svg.replace(' class="x"', '') + '</g>')
        return w

    def save(self, name):
        body = ''.join(self.body)
        defs = ''.join(f'<path id="{k}" d="{d}"/>' for f in self.faces.values() for k, d in f.defs.items()
                       if f'"#{k}"' in body)
        path = OUT / f'{name}.svg'
        path.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {self.h}" width="{W}" '
                        f'height="{self.h}" role="img" aria-label="{self.title}"><title>{self.title}</title>'
                        f'<defs>{defs}</defs>{body}</svg>\n', encoding='utf-8')
        print(f'preview/{name}.svg: {path.stat().st_size // 1024} kB')


def cover(faces):
    p = Picture(faces, 800, WHITE, 'odv Grotesk')
    size = 100 * 1440 / faces['Bold'].text('odv Grotesk', 0, 0, 100, 'x')[1]
    p.text('odv Grotesk', 72, 640, size, INK, 'Bold')
    x = 80
    for style, name in (('Regular', 'Regular'), ('Italic', 'Italic'), ('Medium', 'Medium'), ('MediumItalic', 'Medium Italic'),
                        ('Bold', 'Bold'), ('BoldItalic', 'Bold Italic')):
        x += p.text(name, x, 110, 34, INK, style) + 36
    p.text('Árvíztűrő tükörfúrógép  λ = 0,035 W/(m·K)  θερμομόνωση  ⌀12  CO₂', 80, 740, 34, MUTED)
    p.save('cover')


def row(p, faces, style, chars, x, y, k, gap=0):
    """Letters side by side: [(Place, contours)]."""
    out = []
    for ch in chars:
        c = outline(style, ch, faces)
        left = min(q.real for part in c for s in part for q in s)
        right = max(q.real for part in c for s in part for q in s)
        out.append((Place(x - left * k, y, k), c))
        x += (right - left) * k + gap
    return out, x - gap


def outlines(faces):
    p = Picture(faces, 900, WHITE, 'The outlines of a, g and S with their points and handles')
    k = 0.42
    _, end = row(p, faces, 'Regular', 'agS', 0, 0, k, 90)
    letters, _ = row(p, faces, 'Regular', 'agS', (W - end) / 2, 678, k, 90)
    for place, c in letters:
        p.add(f'<path d="{place.path(c)}" fill="{TILE}" stroke="{INK}" stroke-width="1.6"/>')
        p.add(place.points(c, INK, WHITE, 1.25))
    p.save('outlines')


def curvature(faces):
    p = Picture(faces, 900, BLUE, 'The curvature of e, 3 and S, drawn as teeth on the outline: it changes without steps')
    k = 0.355
    _, end = row(p, faces, 'Bold', 'e3S', 0, 0, k, 140)
    letters, _ = row(p, faces, 'Bold', 'e3S', (W - end) / 2, 712, k, 140)
    for place, c in letters:
        p.add(f'<path d="{place.path(c)}" fill="{WHITE}"/>')
    for place, c in letters:
        p.add(place.comb(c, INK, 30000, 1.3))
    p.save('curvature')


# letter, style, the place in it that is shown, where that goes in the panel, the note and its side
DETAILS = [('a', 'Regular', (250, 560), (.60, .52), 'Eased corners', 0),
           ('s', 'Regular', (800, 800), (.44, .50), 'Terminals cut level', 1),
           ('i', 'Regular', (262, 1290), (.62, .42), 'Square dots', 0),
           ('n', 'Bold', (420, 900), (.70, .50), 'Joins meet in a point', 0)]


def details(faces):
    p = Picture(faces, 1000, WHITE, 'Four details of the letters, enlarged')
    w, h, k = W // 2, 500, 0.85
    for i, (ch, style, (cx, cy), (px, py), note, side) in enumerate(DETAILS):
        x, y = i % 2 * w, i // 2 * h
        ground = (GREEN, ROSE, YELLOW, BLUE)[i]
        p.block(x, y, w, h, ground)
        c = outline(style, ch, faces)
        place = Place(x + w * px - cx * k, y + h * py + cy * k, k)
        p.add(f'<clipPath id="c{i}"><rect x="{x}" y="{y}" width="{w}" height="{h}"/></clipPath><g clip-path="url(#c{i})">'
              f'<path d="{place.path(c)}" fill="{WHITE}" stroke="{INK}" stroke-width="2.5"/>' + place.points(c, INK, WHITE, 1.5) + '</g>')
        p.text(note, *((x + w - 40, y + h - 40) if side else (x + 40, y + 64)), 30, INK, 'Regular', side)
    p.save('details')


def weights(faces):
    p = Picture(faces, 900, WHITE, 'R, e and 5 in Regular and Bold: the same points, joined by lines')
    k = 0.40
    _, end = row(p, faces, 'Bold', 'Re5', 0, 0, k, 90)
    x = (W - end) / 2
    for ch in 'Re5':
        heavy, light = (outline(s, ch, faces) for s in ('Bold', 'Regular'))
        mid = lambda c: (min(q.real for a in c for s in a for q in s) + max(q.real for a in c for s in a for q in s)) / 2
        half = mid(heavy) - min(q.real for a in heavy for s in a for q in s)
        at = Place(x + (half - mid(heavy)) * k, 738, k)
        in_ = Place(x + (half - mid(light)) * k, 738, k)
        p.add(f'<path d="{at.path(heavy)}" fill="{PEACH}"/><path d="{in_.path(light)}" fill="{INK}"/>')
        rods = ''.join(f'M{at(s[0])}L{in_(t[0])}' for a, b in zip(heavy, light) for s, t in zip(a, b))
        p.add(f'<path d="{rods}" stroke="{INK}" stroke-width="2.2" fill="none"/>')
        for place, c in ((at, heavy), (in_, light)):
            p.add(f'<g fill="{WHITE}" stroke="{INK}" stroke-width="2.2">' + ''.join('<circle cx="{}" cy="{}" r="5.5"/>'.format(*place(s[0]).split())
                                              for a in c for s in a) + '</g>')
        x += 2 * half * k + 90
    p.save('weights')


def use(faces):
    p = Picture(faces, 900, WHITE, 'odv Grotesk in technical text: sizes, units, formulas and a schedule')
    p.block(0, 0, 640, 900, YELLOW)
    for i, (s, style) in enumerate((('±0,00', 'Bold'), ('⌀12/150', 'Regular'), ('38×140', 'Italic'), ('CO₂ m⁻¹', 'Medium'),
                                    ('ΔT ≤ 3 K', 'Regular'), ('Ψ λ ϑ', 'Bold'))):
        p.text(s, 60, 165 + i * 132, 118, INK, style)
    x = 720
    p.text('Rétegrend, külső fal', x, 110, 46, INK, 'Bold')
    rows = [('Nemesvakolat', '1,5 cm', '0,800', '✓'), ('Kőzetgyapot', '16 cm', '0,035', '✓'),
            ('Vázkerámia', '30 cm', '0,170', '✓'), ('Belső vakolat', '1,5 cm', '0,800', '☐')]
    y = 190
    for s, at, align in (('vastagság', 1190, 1), ('λ, W/(m·K)', 1390, 1)):
        p.text(s, at, y, 24, MUTED, 'Italic', align)
    for name, d, l, done in rows:
        y += 66
        p.text(name, x, y, 36, INK)
        p.text(d, 1190, y, 36, INK, 'Regular', 1)
        p.text(l, 1390, y, 36, INK, 'Regular', 1)
        p.text(done, 1520, y, 36, INK, 'Medium', 1)
    p.text('U = 0,15 W/(m²·K)', x, y + 105, 62, INK, 'Bold')
    for i, line in enumerate(('A hőszigetelést hézagmentesen, két', 'rétegben, eltolt illesztésekkel kell', 'rögzíteni, ⌀8 mm-es dűbelekkel,',
                              'legalább 6 db/m² sűrűséggel.')):
        p.text(line, x, y + 190 + i * 52, 36, INK)
    p.save('use')


if __name__ == '__main__':
    FACES = {s: Face(s) for s in ('Regular', 'Medium', 'Bold', 'Italic', 'MediumItalic', 'BoldItalic')}
    for draw in (cover, outlines, curvature, details, weights, use):
        draw(FACES)
