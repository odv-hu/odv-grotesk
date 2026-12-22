"""Compare two directories of final TrueType fonts. See issues #29 and #33."""
import math
import sys
from pathlib import Path

from fontTools.ttLib import TTFont


def contours(font, name):
    glyf = font['glyf']
    coords, ends, flags = glyf[name].getCoordinates(glyf)
    start = 0
    for end in ends:
        yield tuple((complex(*coords[i]), bool(flags[i] & 1)) for i in range(start, end + 1))
        start = end + 1


def joins(contour):
    # Insert implicit TrueType midpoints before measuring tangents.
    points = []
    for i, (p, on) in enumerate(contour):
        prev, prev_on = contour[i-1]
        if not on and not prev_on:
            points.append(((prev+p)/2, True))
        points.append((p, on))
    n = len(points)
    for i, (p, on) in enumerate(points):
        if not on:
            continue
        a, line_in = points[i-1]
        b, line_out = points[(i+1) % n]
        u, v = p-a, b-p
        if not u or not v:
            yield 'duplicate', p, 1
            continue
        cross = (u.conjugate()*v).imag
        dot = (u.conjugate()*v).real
        if line_in and line_out:
            if cross == 0 and dot < 0:
                yield 'spur', p, 1
            continue
        angle = math.degrees(math.atan2(abs(cross), dot))
        if 0.5 < angle < 15:
            yield 'turn-deg', p, angle
        if angle < 15 and not line_in and not line_out:
            # Quadratic endpoint curvature, omitting the common factor 1/2.
            left = abs((u.conjugate()*(points[(i-2) % n][0]-a)).imag)/abs(u)**3
            right = abs((v.conjugate()*(points[(i+2) % n][0]-b)).imag)/abs(v)**3
            if min(left, right) and max(left, right)/min(left, right) > 1.8:
                yield 'curvature-ratio', p, max(left, right)/min(left, right)


def regressions(old, new):
    baseline = [j for c in old for j in joins(c)]
    for contour in new:
        for kind, point, value in joins(contour):
            if not any(k == kind and abs(p-point) <= 2 and v >= value
                       for k, p, v in baseline):
                yield kind, point, value


def check_29(font, style):
    if style == 'Bold':
        # Schibsted 1.100 proportional glyphs. Default figures are translated .tf copies.
        for name, point in [('eth', 793+946j), ('six', 378+783j), ('nine', 883+638j)]:
            if not any(on and abs(p-point) <= 1 and not c[i-1][1] and not c[(i+1)%len(c)][1]
                       for c in contours(font, name) for i, (p, on) in enumerate(c)):
                yield f'{style} {name} lost the curve junction at {point}'
    chars = {'Bold': '÷', 'MediumItalic': '÷', 'BoldItalic': 'gģ'}
    for ch in chars.get(style, ''):
        for c in contours(font, font.getBestCmap()[ord(ch)]):
            for kind, p, _ in joins(c):
                if kind in ('spur', 'duplicate'):
                    yield f'{style} {ch} {kind} at {p}'


def check_greek(font):
    for ch in 'σω':
        for c in contours(font, font.getBestCmap()[ord(ch)]):
            for kind, point, value in joins(c):
                yield f'{ch} {kind} at {point} ({value:.2f})'
            for i,(p,on) in enumerate(c):
                q,prev = c[i-1]
                if prev and on and p.real == q.real and 0 < abs(p-q) <= 2:
                    yield f'{ch} short vertical ledge at {p}'


def compare(before, after):
    errors = []
    for style in ('Regular', 'Medium', 'Bold', 'Italic', 'MediumItalic', 'BoldItalic'):
        filename = f'odvGrotesk-{style}.ttf'
        with TTFont(before / filename) as old, TTFont(after / filename) as new:
            errors.extend(check_29(new, style))
            errors.extend(f'{style} {e}' for e in check_greek(new))
            changed = 0
            for name in sorted(set(old.getGlyphOrder()) | set(new.getGlyphOrder())):
                a, b = [tuple(contours(f, name)) if name in f['glyf'] else None for f in (old, new)]
                w, z = [f['hmtx'].metrics.get(name, (None,))[0] for f in (old, new)]
                if a == b and w == z:
                    continue
                changed += 1
                print(style, name, 'outline' if a != b else '', f'{w} -> {z}' if w != z else '')
                for kind, p, value in regressions(a or (), b or ()):
                    print(f'  {kind} at {p}: {value:.3f}')
                    if kind in ('duplicate', 'spur'):
                        errors.append(f'{style} {name} {kind} at {p}')
            print(f'{style}: {changed} changed glyphs')
    if errors:
        raise SystemExit('\n'.join(errors))
    print('Issue #29 junction and contour checks passed.')


if __name__ == '__main__':
    compare(Path(sys.argv[1]), Path(sys.argv[2]))
