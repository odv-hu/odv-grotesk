"""Compare two directories of final TrueType fonts. See issues #29 and #33."""
import math
import sys
from pathlib import Path

from fontTools.ttLib import TTFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import join_floor  # noqa: E402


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


# Schibsted's own, drawn that way: the waist of §, the lower bowl of the italic g, the ogonek's top
DRAWN_KINKS = {'section', 'g', 'uni0123', 'uni0328'}


def defects(contour):
    """Breaks that no glyph should have, new or old: a step (the edge moves sideways by
    up to a few units and goes on in its old direction), a sliver (a contour too small to
    be drawn), a kink, a bend left by rounding on a piece a few units long, and a contour
    of off-curve points only, which some CAD programs and PDF writers cannot read."""
    points = [p for p, _ in contour]
    if not any(on for _, on in contour):
        yield 'no on-curve point', points[0], 0
    area = sum((a.conjugate() * b).imag for a, b in zip([points[-1], *points], points)) / 2
    if abs(area) < 400:
        yield 'sliver', points[0], abs(area)
        return
    P = []
    for i, (p, on) in enumerate(contour):
        prev, prev_on = contour[i-1]
        if not on and not prev_on:
            P.append(((prev+p)/2, True))
        P.append((p, on))
    n = len(P)
    angle = lambda u, v: abs(math.degrees(math.atan2((u.conjugate()*v).imag, (u.conjugate()*v).real)))
    for i, (p, on) in enumerate(P):
        (a, line_in), (b, line_out), c = P[i-1], P[(i+1) % n], P[(i+2) % n][0]
        u, v, w = p-a, b-p, c-b
        if not on or not u or not v:
            continue
        if line_out and abs(v) <= 6 and w and min(abs(u), abs(w)) >= 8 and angle(u, w) < 20:
            aside = abs((u.conjugate()*v).imag)/abs(u)
            if aside >= 0.7:
                yield 'step', p, aside
        if line_in and line_out:
            continue
        turn, short = angle(u, v), min(abs(u), abs(v))
        if short >= 12 and 3 <= turn < 25 and short*math.sin(math.radians(turn)) >= 1.5:
            yield 'kink', p, turn
        elif short < 12 and 10 <= turn < 25:
            yield 'bend', p, turn


def check_defects(font):
    for name in font.getGlyphOrder():
        if font['glyf'][name].isComposite():
            continue
        for c in contours(font, name):
            for kind, p, value in defects(c):
                if kind != 'kink' or name not in DRAWN_KINKS:
                    yield f'{name} {kind} at {p} ({value:.1f})'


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
                if kind == 'turn-deg' and value < 1:      # as much as whole units make on a short piece
                    continue
                if kind == 'curvature-ratio' and value < 2.3:
                    continue        # as much as the simpler TrueType curves make of an even drawing;
                                    # the drawings themselves are checked in drawings.steps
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
            errors.extend(f'{style} {e}' for e in check_defects(new))
            errors.extend(f'{style} {e}' for e in join_floor.too_thin(new))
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
    print('Issue #29 junctions and contours, and steps, slivers, kinks and bends in every glyph: passed.')


if __name__ == '__main__':
    compare(Path(sys.argv[1]), Path(sys.argv[2]))
