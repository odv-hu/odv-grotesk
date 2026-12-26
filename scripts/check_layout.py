"""Would text set in the last release still sit where it does? (issue #52)

    python3 scripts/check_layout.py OLD NEW [--report layout.md] [--hold odvGroteskTechnical]

OLD and NEW are folders of .ttf files: the last release and the build. For every style it
compares what a layout rests on:

  - the family, style and PostScript names, and the bold and italic flags, by which a
    drawing finds its font again;
  - the line height: the hhea, typo and win values, whichever a program reads;
  - the width of every character, for programs that do not kern;
  - the kerning of every pair of the characters in TEXT;
  - the notes in NOTES, shaped and broken into lines at several column widths.

New characters and new styles are fine. Redrawn outlines are check_outlines.py's business.
It only reports, unless --hold names a family: then a change in that family fails. That is
for odv Grotesk Technical from its 1.0 on.

Needs uharfbuzz (requirements-check.txt).
"""
import argparse
import sys
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont

FAMILIES = {'odvGrotesk': 'odv Grotesk', 'odvGroteskTechnical': 'odv Grotesk Technical'}
ORDER = ['Regular', 'Medium', 'Bold', 'Italic', 'MediumItalic', 'BoldItalic']
TEXT = ('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyzÁÉÍÓÖŐÚÜŰáéíóöőúüűÄßäçèñ'
        '0123456789 .,:;!?…-–—()[]/+±−×=<>≤≥%‰°²³⌀Ø§&@„”“’»«\'"ΔΣΩαβγδελμπρστφψω')
NOTES = (
    'Teherhordó falak 30 cm vastag vázkerámia téglából, 16 cm kőzetgyapot hőszigeteléssel '
    '(λ = 0,035 W/mK), külső oldalon 1,5 cm nemesvakolattal.',
    'Fa ablakok háromrétegű üvegezéssel, U ≤ 0,90 W/m²K, külső árnyékolóval. A méreteket '
    'gyártás előtt a helyszínen ellenőrizni kell!',
    'A burkolat 20×20 cm greslap, R10 csúszásmentes felülettel; a lejtés 1,5 % az összefolyó '
    'felé. Padlóvonal ±0,00 = 104,35 mBf.',
    'ÁRVÍZTŰRŐ TÜKÖRFÚRÓGÉP – AZ ÁTTÖRÉSEKET A GÉPÉSZETI TERV SZERINT KELL KIALAKÍTANI, '
    'TŰZGÁTLÓ TÖMÍTÉSSEL (EI 90).',
    'Reinforced concrete slab, 20 cm thick, on a load-bearing wall; all openings to be '
    'checked on site before the order is placed, tolerance ±5 mm.',
    'Vízvezeték ⌀25, szennyvíz ⌀110, légcsatorna ⌀160 mm; AV. T. Y. 1.17, 4.71, 7,41 m².',
)
COLUMNS = (10, 14, 18, 24, 32, 44)       # em
SHOWN = 12                              # examples listed for each kind of change


class Face:
    def __init__(self, path):
        self.tt = TTFont(path)
        self.em = self.tt['head'].unitsPerEm
        self.cmap = self.tt.getBestCmap()
        self.font = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))

    def width(self, text):
        """Advance of a shaped string, in thousandths of the em."""
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.font, buf)
        return sum(p.x_advance for p in buf.glyph_positions) * 1000 / self.em

    def advance(self, code):
        return self.tt['hmtx'][self.cmap[code]][0] * 1000 / self.em

    def names(self):
        name, os2 = self.tt['name'], self.tt['OS/2']
        found = {label: name.getDebugName(i) for label, i in
                 (('family', 1), ('style', 2), ('full name', 4), ('PostScript name', 6),
                  ('typographic family', 16), ('typographic style', 17))}
        return found | {'weight': os2.usWeightClass, 'italic, bold and regular flags': os2.fsSelection & 0b1100001,
                        'macStyle': self.tt['head'].macStyle & 3}

    def height(self):
        os2, hhea = self.tt['OS/2'], self.tt['hhea']
        found = {'hhea ascent': hhea.ascent, 'hhea descent': hhea.descent, 'hhea line gap': hhea.lineGap,
                 'typo ascender': os2.sTypoAscender, 'typo descender': os2.sTypoDescender,
                 'typo line gap': os2.sTypoLineGap, 'win ascent': os2.usWinAscent, 'win descent': os2.usWinDescent}
        found = {k: round(v * 1000 / self.em, 2) for k, v in found.items()}
        return found | {'typo values preferred': bool(os2.fsSelection & 1 << 7)}

    def lines(self, text, column):
        """The text broken into lines of at most `column` em, as a program without hyphenation would."""
        out, line = [], ''
        for word in text.split(' '):
            longer = f'{line} {word}' if line else word
            if line and self.width(longer) > column * 1000:
                out.append(line)
                line = word
            else:
                line = longer
        return out + [line]


def changed(a, b):
    return [f'{k}: {a[k]} → {b[k]}' for k in a if a[k] != b[k]]


def compare(old, new):
    """What differs, as {kind: [descriptions]}; an empty list where nothing does."""
    shared = sorted(set(old.cmap) & set(new.cmap))
    out = {'names': changed(old.names(), new.names()), 'line height': changed(old.height(), new.height())}
    out['characters gone'] = [f'{chr(c)} U+{c:04X}' for c in sorted(set(old.cmap) - set(new.cmap))]
    out['widths'] = [f'{chr(c)} {old.advance(c):.1f} → {new.advance(c):.1f}' for c in shared
                     if abs(old.advance(c) - new.advance(c)) > .01]
    chars = [c for c in dict.fromkeys(TEXT) if ord(c) in old.cmap and ord(c) in new.cmap]
    alone = {f: {c: f.width(c) for c in chars} for f in (old, new)}
    out['kerning'] = []
    for a in chars:
        for b in chars:
            was, now = (f.width(a + b) - alone[f][a] - alone[f][b] for f in (old, new))
            if abs(was - now) > .01:
                out['kerning'].append(f'{a}{b} {was:.1f} → {now:.1f}')
    out['line breaks'] = []
    for column in COLUMNS:
        for note in NOTES:
            was, now = old.lines(note, column), new.lines(note, column)
            if was != now:
                at = next(i for i, (x, y) in enumerate(zip(was + [''], now + [''])) if x != y)
                out['line breaks'].append(f'at {column} em, line {at + 1}: “{was[at]}” → “{now[at] if at < len(now) else ""}”')
    return out


KINDS = ('names', 'line height', 'characters gone', 'widths', 'kerning', 'line breaks')


def report(old_dir, new_dir, hold=()):
    """(markdown, the held families that changed)"""
    out, broken = ['### Layout against the last release', ''], []
    for ps, family in FAMILIES.items():
        was, now = ({s: Path(d) / f'{ps}-{s}.ttf' for s in ORDER if (Path(d) / f'{ps}-{s}.ttf').exists()}
                    for d in (old_dir, new_dir))
        if not was:
            out += [f'**{family}**: not in the last release.', '']
            continue
        gone = [s for s in was if s not in now]
        results = {s: compare(Face(was[s]), Face(now[s])) for s in was if s in now}
        moved = {s: r for s, r in results.items() if any(r.values())}
        if gone or moved:
            if ps in hold:
                broken.append(family)
            out += [f'**{family}**: text can move' + (' (held: this fails)' if ps in hold else '') + '.', '']
            if gone:
                out += [f'Styles gone: {", ".join(gone)}.', '']
        else:
            out += [f'**{family}**: text stays where it is, in all {len(results)} styles.', '']
        if moved:
            out += ['| Style | ' + ' | '.join(k.capitalize() for k in KINDS) + ' |', '|---' * (len(KINDS) + 1) + '|']
            out += [f'| {s} | ' + ' | '.join(str(len(r[k]) or '–') for k in KINDS) + ' |' for s, r in moved.items()]
            out += ['', '<details><summary>Examples</summary>', '']
            for s, r in moved.items():
                for k in KINDS:
                    if r[k]:
                        more = f' … and {len(r[k]) - SHOWN} more' if len(r[k]) > SHOWN else ''
                        out.append(f'- {s}, {k}: `' + '`, `'.join(r[k][:SHOWN]) + f'`{more}')
            out += ['', '</details>', '']
    return '\n'.join(out), broken


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('old')
    ap.add_argument('new')
    ap.add_argument('--report', help='write the report to this file as well')
    ap.add_argument('--hold', action='append', default=[], choices=list(FAMILIES),
                    help='fail if the layout of this family changed')
    a = ap.parse_args()
    if not any(Path(a.new).glob('*.ttf')):
        sys.exit(f'no .ttf files in {a.new}')
    text, broken = report(a.old, a.new, a.hold)
    print(text)
    if a.report:
        Path(a.report).write_text(text + '\n', encoding='utf-8')
    if broken:
        sys.exit(f'The layout of {" and ".join(broken)} has to stay as released.')
