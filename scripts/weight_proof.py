"""Measure built fonts in unslanted coordinates and emit an offline comparison."""
import base64
import json
import math
import string
import sys
from pathlib import Path

from fontTools.pens.areaPen import AreaPen
from fontTools.ttLib import TTFont

STYLES = ['Regular', 'Medium', 'Bold', 'Italic', 'MediumItalic', 'BoldItalic']
JOINS = 'nmhurbdpqa'


def paths(font, name, unslant=True):
    """Sample quadratic segments and retain their actual on-curve junctions."""
    skew = math.tan(math.radians(-font['post'].italicAngle)) if unslant else 0
    coords, ends, flags = font['glyf'][name].getCoordinates(font['glyf'])
    start = 0
    for end in ends:
        raw = [(complex(x-y*skew, y), flags[i] & 1)
               for i, (x, y) in enumerate(coords[start:end+1], start)]
        nodes = []
        for i, (p, on) in enumerate(raw):
            a, prev = raw[i-1]
            if not (on or prev):
                nodes.append(((a+p)/2, True))
            nodes.append((p, on))
        line, corners = [], []
        for i, (p, on) in enumerate(nodes):
            if not on:
                continue
            q, straight = nodes[(i+1) % len(nodes)]
            a, b = p-nodes[i-1][0], q-p
            if a and b and math.atan2((b/a).imag, (b/a).real) > math.radians(40):
                corners.append(len(line))
            line.append(p)
            if not straight:
                r = nodes[(i+2) % len(nodes)][0]
                for j in range(1, 24):
                    t = j/24
                    line.append((1-t)**2*p + 2*t*(1-t)*q + t*t*r)
        yield line, corners
        start = end+1


def thickness(font, name, level, vertical=False):
    cuts = []
    for line, _ in paths(font, name):
        if vertical:
            line = [complex(p.imag, p.real) for p in line]
        for a, b in zip(line, line[1:]+line[:1]):
            if min(a.imag,b.imag) <= level < max(a.imag,b.imag):
                cuts.append(a.real+(b.real-a.real)*(level-a.imag)/(b.imag-a.imag))
    cuts.sort()
    return cuts[1]-cuts[0]


def neck(font, name, stem):
    # Shortest distance from a concave notch to the opposite outline.
    # Skip its own two sides for 1.5 stems of contour length in each direction.
    routes = []
    for line, corners in paths(font, name):
        lengths = [0]
        for a, b in zip(line, line[1:]+line[:1]):
            lengths.append(lengths[-1]+abs(b-a))
        routes.append((line, corners, lengths))
    best = math.inf
    for line, corners, lengths in routes:
        for i in corners:
            p = line[i]
            if name == 'a' and not font['post'].italicAngle and p.imag > 350:
                continue
            for other, _, distances in routes:
                for j, (a,b) in enumerate(zip(other, other[1:]+other[:1])):
                    if other is line:
                        delta = abs(lengths[i]-distances[j])
                        delta2 = abs(lengths[i]-distances[j+1])
                        if min(delta, lengths[-1]-delta, delta2, lengths[-1]-delta2) < 1.5*stem:
                            continue
                    if a == b:
                        continue
                    t = max(0, min(1, ((p-a)/(b-a)).real))
                    best = min(best, abs(p-(a+t*(b-a))))
    if not math.isfinite(best):
        raise ValueError(f'No notch found in {name}')
    return round(100*best/stem, 1)


def measure(font):
    gs = font.getGlyphSet()
    pen = AreaPen(gs)
    for name in string.ascii_lowercase:
        gs[name].draw(pen)
    xh = font['OS/2'].sxHeight
    ink = abs(pen.value)/sum(gs[n].width for n in string.ascii_lowercase)/xh
    stem = thickness(font, 'n', xh*.45)
    lo, hi = [fn(p.real for line,_ in paths(font,'o') for p in line) for fn in (min,max)]
    thin = thickness(font,'o',(lo+hi)/2,True)
    return dict(ink=round(100*ink,2), stem=round(stem,1), contrast=round(thin/stem,3),
                joins={name:neck(font,name,stem) for name in JOINS})


def build(before, after, out):
    import greek_spacing as greek
    css, stats, versions, report = [], [], [], {}
    for group, folder in enumerate([before, after]):
        results = []
        for i, style in enumerate(STYLES):
            path = folder / f'odvGrotesk-{style}.ttf'
            with TTFont(path) as font:
                version = font['name'].getDebugName(5).split(';')[0]
                results.append(measure(font))
                metrics = greek.inspect_font(font, path, paths)
                report.setdefault(style, {})['candidate' if group else 'base'] = metrics
                summary = {k:v for k,v in metrics.items() if k not in ('gaps','loose')}
                if group:
                    changes = greek.compare(report[style]['base'], metrics)
                    report[style]['changes'] = changes
                    summary.update(changes)
                    print(style, 'Greek spacing', changes)
                results[-1]['el'] = summary
            data = base64.b64encode(path.read_bytes()).decode()
            css.append(f'@font-face{{font-family:proof{group};font-weight:{[400,500,700][i%3]};'
                       f'font-style:{"italic" if i>=3 else "normal"};src:url(data:font/ttf;base64,{data})}}')
        stats.append(results)
        versions.append(version.split()[-1])
    out.with_suffix('.greek.json').write_text(json.dumps(report, ensure_ascii=False))
    root = Path(__file__).resolve().parents[1]
    html = (root/'preview/weights.html').read_text()
    samples = [['Paragraph',greek.PROSE,21],
               ['Curves','σ ω ώ\nόσω  σώμα',84],
               ['Clearance','δϊ  ζΰ  Γΰ  Τΰ\nίΥ  Υΰ  Γΐ  ζΐ',55],
               ['Words',greek.WORDS,31],
               ['Accents','Ά Έ Ή Ί Ό Ύ Ώ Ϊ Ϋ\nά έ ή ί ό ύ ώ ϊ ϋ ΐ ΰ',40],
               ['NFC / NFD','Μαΐου  προΰπαρξη\n'+greek.ud.normalize('NFD','Μαΐου  προΰπαρξη'),31],
               ['Equations','\n'.join(greek.FORMULAS),32]]
    out.write_text(html.replace('/*GREEK*/',json.dumps(samples)).replace('/*FONTS*/','\n'.join(css)).replace('/*STATS*/',json.dumps(stats))
                   .replace('/*VERSIONS*/',json.dumps(versions))
                   .replace('<!--LICENSE-->',(root/'OFL.txt').read_text()))


if __name__ == '__main__':
    build(*map(Path,sys.argv[1:]))
