"""Before/after images of every redrawn glyph, and a summary for the pull request (#33).

    python3 scripts/glyph_images.py BASE_DIR HEAD_DIR OUT_DIR

BASE_DIR and HEAD_DIR hold odvGrotesk-*.ttf (the base branch's build and the pull
request's). OUT_DIR gets summary.md and images/: per redrawn glyph, base and pull request
side by side, filled and as outlines with points, a close-up where the outline moved
most, and a text line per style. Accented letters follow their base glyph, so they are
counted but not drawn.

It only shows: whether the outlines are sound is decided by check_outlines.py.
Needs freetype-py, uharfbuzz and Pillow on top of requirements.txt (requirements-check.txt).
"""
import math
import sys
from pathlib import Path

from fontTools.ttLib import TTFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_outlines  # noqa: E402
import polish  # noqa: E402

STYLES = ('Regular', 'Medium', 'Bold', 'Italic', 'MediumItalic', 'BoldItalic')
SAMPLE = 'Hamburgefonstiv Árvíztűrő tükörfúrógép 0123456789 nunhum ΑΒΓ αβγδ ςυψ ∇∈∀⇒'


def contours(glyf, name):
    """The glyph's contours as lists of (x, y, on_curve), components resolved."""
    coords, ends, flags = glyf[name].getCoordinates(glyf)
    out, start = [], 0
    for end in ends:
        out.append([(coords[i][0], coords[i][1], bool(flags[i] & 1)) for i in range(start, end + 1)])
        start = end + 1
    return out


def expand(contour):
    """Insert the implied on-curve points between two off-curve points, so every
    quadratic piece is (on, off, on) or a line (on, on)."""
    pts, n = [], len(contour)
    if not any(on for *_, on in contour):          # all off-curve: TrueType's special case
        for i in range(n):
            (x0, y0, _), (x1, y1, _) = contour[i], contour[(i + 1) % n]
            pts += [((x0 + x1) / 2, (y0 + y1) / 2, True, True), (x1, y1, False, False)]
        return pts
    k = next(i for i, (*_, on) in enumerate(contour) if on)
    seq = contour[k:] + contour[:k]
    for i, (x, y, on) in enumerate(seq):
        nx, ny, non = seq[(i + 1) % n]
        pts.append((x, y, on, False))
        if not on and not non:
            pts.append(((x + nx) / 2, (y + ny) / 2, True, True))   # implied point
    return pts


def render_glyph(path, name, size):
    """Unhinted FreeType bitmap of one glyph, as a Pillow image, plus its metrics."""
    import freetype
    from PIL import Image
    face = freetype.Face(str(path))
    face.set_pixel_sizes(0, size)
    face.load_glyph(face.get_name_index(name.encode()), freetype.FT_LOAD_NO_HINTING | freetype.FT_LOAD_RENDER)
    bm = face.glyph.bitmap
    img = Image.frombytes('L', (bm.width, bm.rows), bytes(bm.buffer)) if bm.width else Image.new('L', (1, 1))
    return img, face.glyph.bitmap_left, face.glyph.bitmap_top


def glyph_panel(font_path, font, name, label, size=360):
    """Filled glyph and, next to it, the outline with on-curve (filled) and off-curve
    (open) points, on a common baseline."""
    from PIL import Image, ImageDraw
    upm = font['head'].unitsPerEm
    scale = size / upm
    asc, desc = font['hhea'].ascent, font['hhea'].descent
    adv = font['hmtx'][name][0]
    w, h = int(max(adv, upm * .6) * scale) + 40, int((asc - desc) * scale) + 60
    panel = Image.new('RGB', (2 * w, h), 'white')
    draw = ImageDraw.Draw(panel)
    base_y = 30 + asc * scale
    for ox in (0, w):
        draw.line([(ox + 20, base_y), (ox + 20 + adv * scale, base_y)], fill='#c9c9c9')
        draw.line([(ox + 20, base_y), (ox + 20, base_y - asc * scale)], fill='#e4e4e4')
        draw.line([(ox + 20 + adv * scale, base_y), (ox + 20 + adv * scale, base_y - asc * scale)], fill='#e4e4e4')
    img, left, top = render_glyph(font_path, name, size)
    ink = Image.new('RGB', img.size, '#111111')
    panel.paste(ink, (int(20 + left), int(base_y - top)), img)
    for c in contours(font['glyf'], name):
        flat = []
        for p in expand(c):
            flat.append(p)
        _draw_outline(draw, flat, w + 20, base_y, scale)
    draw.text((6, 4), label, fill='#555555')
    return panel


def zoom_panel(font, name, x, y, label, half=60, scale=4):
    """The outline around one point, 2*half units square at scale px per unit, so a
    kink of a few units can be seen."""
    from PIL import Image, ImageDraw
    size = 2 * half * scale
    panel = Image.new('RGB', (size, size + 18), 'white')
    draw = ImageDraw.Draw(panel)
    for c in contours(font['glyf'], name):
        _draw_outline(draw, expand(c), size / 2 - x * scale, 18 + size / 2 + y * scale, scale, steps=48)
    draw.text((4, 2), label, fill='#555555')
    draw.rectangle([0, 18, size - 1, size + 17], outline='#c9c9c9')
    return panel


def _draw_outline(draw, pts, ox, oy, scale, steps=12):
    tx = lambda x, y: (ox + x * scale, oy - y * scale)
    n = len(pts)
    line = []
    for i, (x, y, on, _) in enumerate(pts):
        if on:
            line.append(tx(x, y))
            continue
        (x0, y0, *_), (x2, y2, *_) = pts[i - 1], pts[(i + 1) % n]
        for k in range(1, steps):
            t = k / steps
            bx = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * x + t * t * x2
            by = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * y + t * t * y2
            line.append(tx(bx, by))
    if line:
        draw.line(line + [line[0]], fill='#1f56c4', width=2)
    for x, y, on, implied in pts:
        px, py = tx(x, y)
        r = 4
        if implied:
            continue
        if on:
            draw.rectangle([px - r, py - r, px + r, py + r], fill='#1f56c4')
        else:
            draw.ellipse([px - r, py - r, px + r, py + r], outline='#1f56c4', width=2)


def text_line(path, text, size=48):
    """A line of text at reading size, shaped by HarfBuzz, drawn with FreeType unhinted."""
    import freetype
    import uharfbuzz as hb
    from PIL import Image
    blob = hb.Blob.from_file_path(str(path))
    font = hb.Font(hb.Face(blob))
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(font, buf, {})
    face = freetype.Face(str(path))
    face.set_pixel_sizes(0, size)
    upm = face.units_per_EM
    scale = size / upm
    width = int(sum(p.x_advance for p in buf.glyph_positions) * scale) + 40
    img = Image.new('L', (width, int(size * 1.6)), 255)
    x, base = 20.0, size * 1.15
    for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
        face.load_glyph(info.codepoint, freetype.FT_LOAD_NO_HINTING | freetype.FT_LOAD_RENDER)
        bm = face.glyph.bitmap
        if bm.width:
            g = Image.frombytes('L', (bm.width, bm.rows), bytes(bm.buffer))
            ox = int(round(x + pos.x_offset * scale + face.glyph.bitmap_left))
            oy = int(round(base - pos.y_offset * scale - face.glyph.bitmap_top))
            img.paste(0, (ox, oy), g)
        x += pos.x_advance * scale
    return img.convert('RGB')


def side_by_side(a, b, gap=24):
    from PIL import Image
    out = Image.new('RGB', (a.width + gap + b.width, max(a.height, b.height)), 'white')
    out.paste(a, (0, 0))
    out.paste(b, (a.width + gap, 0))
    return out


def stacked(images, gap=8):
    from PIL import Image
    out = Image.new('RGB', (max(i.width for i in images), sum(i.height for i in images) + gap * (len(images) - 1)), 'white')
    y = 0
    for i in images:
        out.paste(i, (0, y))
        y += i.height + gap
    return out


def safe(name):
    return ''.join(c if c.isalnum() or c in '._-' else '_' for c in name)


def largest_move(base, head):
    """(units, (x, y)): how far the outline moved at most, and where. Each contour is
    compared with the nearest one of the other build, both ways."""
    def lines(cs, step):
        return [polish._sample(polish._segments([(complex(x, y), on) for x, y, on in c]), step)
                for c in cs if len(c) > 2]
    best = (0.0, None)
    for a, b in ((base, head), (head, base)):
        others = lines(b, 6)
        for q in lines(a, 12):
            off = min((polish._off(q, o) for o in others), key=lambda d: d.max(), default=None)
            if off is None:                         # a glyph that was empty
                return math.inf, (q[0].real, q[0].imag)
            if off.max() > best[0]:
                z = q[int(off.argmax())]
                best = float(off.max()), (z.real, z.imag)
    return best


def compare(base_dir, head_dir, out_dir):
    images = out_dir / 'images'
    images.mkdir(parents=True, exist_ok=True)
    rows, widths = [], []
    for style in STYLES:
        paths = [d / f'odvGrotesk-{style}.ttf' for d in (base_dir, head_dir)]
        base, head = (TTFont(p) for p in paths)
        old, new = set(base.getGlyphOrder()), set(head.getGlyphOrder())
        redrawn, follow, most = [], 0, (0.0, '')
        for g in head.getGlyphOrder():
            if g not in old:
                continue
            a, b = contours(base['glyf'], g), contours(head['glyf'], g)
            w, z = base['hmtx'][g][0], head['hmtx'][g][0]
            if w != z:
                widths.append((style, g, w, z))
            if a == b and w == z:
                continue
            if a == b or head['glyf'][g].isComposite():
                follow += 1
                continue
            units, at = largest_move(a, b)
            most = max(most, (units, g))
            redrawn.append(g)
            panels = [side_by_side(glyph_panel(paths[0], base, g, f'{style} {g}: base'),
                                   glyph_panel(paths[1], head, g, f'{style} {g}: pull request, moved {units:.1f} units'))]
            if at:
                panels.append(side_by_side(zoom_panel(base, g, *at, f'base ({at[0]:.0f}, {at[1]:.0f})'),
                                           zoom_panel(head, g, *at, 'pull request')))
            stacked(panels).save(images / f'{style}-{safe(g)}.png')
        if redrawn or follow or old != new:
            stacked([text_line(p, SAMPLE) for p in paths]).save(images / f'{style}-text.png')
        faults = [sum(1 for _ in check_outlines.check_defects(f)) for f in (base, head)]
        rows.append((style, redrawn, follow, most, sorted(new - old), sorted(old - new), faults))
    (out_dir / 'summary.md').write_text(summary(rows, widths))


def listed(names, most=40):
    shown = ', '.join(f'`{g}`' for g in names[:most])
    return shown + (f' and {len(names) - most} more' if len(names) > most else '')


def summary(rows, widths):
    out = ['## Glyph changes', '']
    if not any(r[1] or r[2] or r[4] or r[5] for r in rows):
        return '\n'.join(out + ['No glyph outlines or advance widths changed.', ''])
    out += ['| Style | Redrawn | Follow a redrawn glyph or change width | Moved most | Breaks, base → this |',
            '|---|---|---|---|---|']
    for style, redrawn, follow, (units, g), _, _, (a, b) in rows:
        moved = f'{units:.1f} units, `{g}`' if g else 'nothing'
        out.append(f'| {style} | {len(redrawn)} | {follow} | {moved} | {a} → {b} |')
    out.append('')
    out.append('**Advance widths:** ' + (f'{len(widths)} changed: ' + ', '.join(
        f'{s} `{g}` {w} → {z}' for s, g, w, z in widths[:20]) + (' …' if len(widths) > 20 else '')
        if widths else 'none changed.'))
    for word, i in (('Added', 4), ('Removed', 5)):
        names = sorted({g for r in rows for g in r[i]})
        if names:
            out += ['', f'**{word}:** {listed(names)}']
    out += ['', '<details><summary>Redrawn glyphs</summary>', '']
    out += [f'**{r[0]}:** {listed(r[1], 200)}\n' for r in rows if r[1]]
    return '\n'.join(out + ['</details>', ''])


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    compare(*map(Path, sys.argv[1:]))
    print((Path(sys.argv[3]) / 'summary.md').read_text())
