"""Build odv Grotesk from Schibsted Grotesk: reshaped I, a, e plus the added glyphs,
Greek accents (scripts/accents.py), the Greek letters kerned like their Latin
models, rounds no longer kerned apart and en dashes spaced from figures
(scripts/kern.py), sidebearings taken over from Schibsted's kerning
(scripts/space.py), and equal-width figures by default (scripts/figures.py). The
outlines are then drawn again from drawings/*.ufo (scripts/drawings.py), and subscripts,
fractions and signs are made from them (scripts/characters.py). Then odv Grotesk Technical from the finished Regular, Bold and their italics
(scripts/technical.py).

    python3 scripts/build.py            # draw the added glyphs, then build all styles
    python3 scripts/build.py --no-draw  # build from sources/*.ufo as they are
    python3 scripts/build.py --hint     # also hint the .ttf files with ttfautohint (#20)

Downloads the pinned Schibsted Grotesk release into upstream/ on first run,
writes fonts/ttf/*.ttf (desktop, LuaLaTeX) and fonts/webfonts/*.woff2 (web).
"""
import argparse
import sys
import time
import urllib.request
from pathlib import Path

import ufoLib2
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables.ttProgram import Program

sys.path.insert(0, str(Path(__file__).resolve().parent))
import accents  # noqa: E402
import characters  # noqa: E402
import draw  # noqa: E402
import drawings  # noqa: E402
import figures  # noqa: E402
import greek_finish  # noqa: E402
import hint  # noqa: E402
import join_floor  # noqa: E402
import kern  # noqa: E402
import modify  # noqa: E402
import polish  # noqa: E402
import space  # noqa: E402
import technical  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
VERSION = '0.6.1'
FAMILY = 'odv Grotesk'
PS_FAMILY = 'odvGrotesk'
UPSTREAM_COMMIT = 'd485f61f105e1b3935f4d21dfb4d371359798603'  # Schibsted Grotesk 1.100
UPSTREAM_URL = ('https://raw.githubusercontent.com/schibsted/schibsted-grotesk/'
                f'{UPSTREAM_COMMIT}/fonts/ttf/SchibstedGrotesk-{{style}}.ttf')
STYLES = ['Regular', 'Medium', 'Bold', 'Italic', 'MediumItalic', 'BoldItalic']
COPYRIGHT_ADDITION = ('Greek and mathematical additions and modifications copyright 2026 '
                      'Balázs Fürtön (https://github.com/odv-hu/odv-grotesk).')
MANUFACTURER = 'o d v'
MANUFACTURER_URL = 'https://odv.hu'
DESIGNER = 'Bakken & Baeck AS, Henrik Kongsvoll (Schibsted Grotesk); Balázs Fürtön (odv Grotesk)'
VENDOR_ID = 'NONE'  # not registered with Microsoft; Schibsted's 'BBT' belongs to Bakken & Baeck


def font_revision(version):
    """head.fontRevision for MAJOR.MINOR.PATCH: 0.3.2 -> 0.302. Needs MINOR < 10 and PATCH < 100."""
    major, minor, patch = (int(n) for n in version.split('.'))
    assert minor < 10 and patch < 100, version
    return float(f'{major}.{minor}{patch:02d}')


def upstream(style):
    path = ROOT / 'upstream' / f'SchibstedGrotesk-{style}.ttf'
    if not path.exists():
        path.parent.mkdir(exist_ok=True)
        print(f'downloading {path.name}')
        part = path.with_suffix('.part')
        for wait in (5, 15, 45, None):               # GitHub sometimes answers 503 for a moment
            try:
                urllib.request.urlretrieve(UPSTREAM_URL.format(style=style), part)
                break
            except OSError as e:
                if wait is None:
                    raise
                print(f'  {e}; trying again in {wait} s')
                time.sleep(wait)
        part.replace(path)                           # never a half-written font under its real name
    return path


def merge(tt, ufo):
    glyf, hmtx = tt['glyf'], tt['hmtx']
    order = tt.getGlyphOrder()
    added = []
    for name in sorted(ufo.keys()):
        if name in order:
            continue
        g = ufo[name]
        if g.components and not g.contours and len(g.components) == 1:
            # an alias such as Ι -> I: take the advance of the base as it is now
            g.width = hmtx[g.components[0].baseGlyph][0]
        pen = TTGlyphPen(tt.getGlyphSet())
        g.draw(Cu2QuPen(pen, max_err=1.0, reverse_direction=True))
        if g.components and not g.contours:
            tg = pen.glyph()
        else:
            tg = pen.glyph(round=float)
            modify.round_smooth(tg)     # smooth nodes rounded to stay smooth
        glyf[name] = tg  # also appends the name to the glyph order
        added.append((name, g))
    tt.setGlyphOrder(glyf.glyphOrder)
    for name, g in added:
        tg = glyf[name]
        tg.recalcBounds(glyf)
        hmtx[name] = (round(g.width), getattr(tg, 'xMin', 0))
        for u in g.unicodes:
            for table in tt['cmap'].tables:
                if table.isUnicode():
                    table.cmap[u] = name
    if 'GDEF' in tt and tt['GDEF'].table.GlyphClassDef:
        for name, _ in added:
            tt['GDEF'].table.GlyphClassDef.classDefs[name] = 1
    for tag in ('hdmx', 'LTSH', 'VDMX'):
        if tag in tt:
            del tt[tag]
    return [n for n, _ in added]


def rename(tt):
    name = tt['name']
    for rec in name.names:
        s = rec.toUnicode()
        if rec.nameID == 0:
            s = s.rstrip() + ' ' + COPYRIGHT_ADDITION
        elif rec.nameID == 5:
            s = f'Version {VERSION}; based on Schibsted Grotesk 1.100'
        elif rec.nameID == 8:
            s = MANUFACTURER
        elif rec.nameID == 9:
            s = DESIGNER
        elif rec.nameID == 11:
            s = MANUFACTURER_URL
        elif rec.nameID in (1, 3, 4, 6, 16, 18, 21):
            s = s.replace('Schibsted Grotesk', FAMILY).replace('SchibstedGrotesk', PS_FAMILY)
            if rec.nameID == 3:
                s = f'{VERSION};ODV;' + s.split(';')[-1]
        else:
            continue
        rec.string = s
    tt['head'].fontRevision = font_revision(VERSION)
    os2 = tt['OS/2']
    os2.achVendID = VENDOR_ID
    os2.ulUnicodeRange1 |= 1 << 7            # Greek and Coptic
    os2.ulUnicodeRange2 |= 1 << (38 - 32)    # Mathematical Operators
    os2.ulUnicodeRange2 |= sum(1 << (bit - 32) for bit in (33, 35, 45, 46, 47))   # sub- and
    # superscripts, fractions, geometric shapes, ☐ ☑ and ✓
    os2.ulCodePageRange1 |= 1 << 3           # 1253 Greek


def flatten(tt):
    """Glyphs put together from others that are put together themselves (ϊ, ₂) refer to the
    outlines directly: some programs do not follow a reference to a reference."""
    glyf = tt['glyf']

    def parts(name, dx=0, dy=0):
        for c in glyf[name].components:
            assert not hasattr(c, 'transform') and not hasattr(c, 'firstPt'), name
            if glyf[c.glyphName].isComposite():
                yield from parts(c.glyphName, dx + c.x, dy + c.y)
            else:
                yield c.glyphName, dx + c.x, dy + c.y
    for name in tt.getGlyphOrder():
        glyph = glyf[name]
        if glyph.isComposite() and any(glyf[c.glyphName].isComposite() for c in glyph.components):
            pen = TTGlyphPen(tt.getGlyphSet())
            for base, x, y in list(parts(name)):
                pen.addComponent(base, (1, 0, 0, 1, x, y))
            glyf[name] = pen.glyph()
            glyf[name].recalcBounds(glyf)


def even_dropout(tt):
    """Tell Windows to keep thin strokes whole at small sizes (#20). Without this short
    program, which every font without hints should have, a stroke that falls between two
    pixels can be left out. ttfautohint writes its own in its place (scripts/hint.py)."""
    prep = newTable('prep')
    prep.program = Program()
    prep.program.fromAssembly(['PUSHW[ ]', '511', 'SCANCTRL[ ]', 'PUSHB[ ]', '4', 'SCANTYPE[ ]'])
    tt['prep'] = prep
    tt['maxp'].maxStackElements = max(tt['maxp'].maxStackElements, 1)


def write(tt, family, style, hinted):
    out = ROOT / 'fonts' / 'ttf' / f'{family}-{style}.ttf'
    out.parent.mkdir(parents=True, exist_ok=True)
    # hints on the .ttf only, the webfonts stay unhinted (scripts/hint.py)
    (hint.hint(tt) if hinted else tt).save(out)
    web = ROOT / 'fonts' / 'webfonts' / f'{family}-{style}.woff2'
    web.parent.mkdir(parents=True, exist_ok=True)
    tt.flavor = 'woff2'
    tt.save(web)
    return out


def build(style, redraw, hinted=False):
    src = upstream(style)
    ufo_path = ROOT / 'sources' / f'{style}.ufo'
    if redraw or not ufo_path.exists():
        draw.draw(src, ufo_path)
    tt = TTFont(src)
    base = draw.Font(src)
    modify.modify(tt, base, src)
    added = merge(tt, ufoLib2.Font.open(ufo_path))
    modify.thin_added(tt, base, added)
    accented = accents.accents(tt)
    kerned = kern.kern(tt, accented)
    spaced = space.space(tt)
    kern.even_rounds(tt)
    dashed = kern.dashes(tt)
    hand = ROOT / 'sources' / 'hand-edited.txt'
    skip = {ln.strip() for ln in hand.read_text().splitlines()
            if ln.strip() and not ln.startswith('#')} if hand.exists() else set()
    eased = modify.ease_corners(tt, skip)
    faired = modify.fair_outlines(tt, skip)
    figured = figures.figures(tt, style)
    cleaned = modify.clean_outlines(tt)
    greek_finish.refine(tt)
    cmap = tt.getBestCmap()                       # σ ω: refine has just fitted them
    polished = polish.polish(tt, skip | {cmap[ord(c)] for c in 'σω'})
    joins = join_floor.raise_joins(tt)
    greek_finish.protect_accents(tt)
    polish.anchor(tt)
    drawn = drawings.apply(tt, style)
    made = characters.add(tt)
    flatten(tt)
    even_dropout(tt)
    rename(tt)
    if style in technical.STYLES:
        write(technical.technical(tt), technical.PS_FAMILY, style, hinted)
    out = write(tt, PS_FAMILY, style, hinted)
    print(f'{out.name}: {len(added)} glyphs added, {kerned} Greek letters kerned, '
          f'{len(eased)} corners eased, {len(faired)} outlines smoothed; moved {spaced}, dashes opened {dashed}; '
          f'figures {figured}; {len(cleaned)} outlines cleaned, '
          f'{sum(polished.values())} curves in {len(polished)} glyphs fitted again, '
          f'{sum("moved" in j for js in joins.values() for j in js)} joins thickened; {drawn} outlines from drawings/, '
          f'{made} characters made from them'
          + ('; hinted with ttfautohint' if hinted else ''))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--no-draw', action='store_true', help='use sources/*.ufo as they are')
    ap.add_argument('--hint', action='store_true', help='hint the .ttf files with ttfautohint (#20)')
    ap.add_argument('styles', nargs='*', default=STYLES)
    a = ap.parse_args()
    for st in a.styles:
        build(st, not a.no_draw, a.hint)
