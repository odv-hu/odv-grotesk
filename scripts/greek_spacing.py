"""Greek proof diagnostics on final, kerned TrueType pairs. Requires hb-shape and numpy."""
import json
import string
import subprocess
import unicodedata as ud
from functools import lru_cache

import numpy as np
from fontTools.pens.areaPen import AreaPen

LOWER = 'αβγδεζηθικλμνξοπρσςτυφχψω'
CAPS = 'ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ'
ACCENTS = 'άέήίόύώϊϋΐΰΆΈΉΊΌΎΏΪΫ'
PROSE = ('Η θερμότητα ρέει από τον θερμό προς τον ψυχρό χώρο. '
         'Η θερμομόνωση του κτιρίου μειώνει τις απώλειες ενέργειας. '
         'Στις 15 Μαΐου μετρήσαμε τη θερμοκρασία στην εξωτερική επιφάνεια του τοίχου.')
WORDS = 'Μαΐου πρωτεΐνη ευφυΐα αϋπνία προϋπόθεση προΰπαρξη ύψος Άνοιγμα Ίδιος Ύψος Όψη Ώρα'
FORMULAS = ['Ψ = 0,035 W/(m·K)', 'λ χ ΔT σ μ', 'θ = 20 °C']
PAIRS = sorted({a+b for a in ACCENTS for b in LOWER+CAPS+ACCENTS} |
               {b+a for a in ACCENTS for b in LOWER+CAPS+ACCENTS})
BASE = {c: ud.normalize('NFD', c)[0] for c in ACCENTS}
CONTROLS = [''.join(BASE.get(c,c) for c in pair) for pair in PAIRS]
EXAMPLES = list(ACCENTS) + WORDS.split() + [PROSE]
NFD = [ud.normalize('NFD', word) for word in EXAMPLES]


def shape(path, strings, kerning=True):
    out = subprocess.run(['hb-shape', str(path), '--no-glyph-names', '-O', 'json',
                          '--language=el', '--features=kern='+str(int(kerning))], text=True, input='\n'.join(strings)+'\n',
                         capture_output=True, check=True)
    return {s: json.loads(line) for s, line in zip(strings, out.stdout.splitlines(), strict=True)}


def signature(run):
    # Decomposition changes source indices, even when output glyphs are identical.
    return [(g['g'], g['dx'], g['dy'], g['ax'], g['ay']) for g in run]


def profile(lines, ys):
    """Leftmost and rightmost ink intersections on horizontal scanlines."""
    left, right = np.full(len(ys), np.inf), np.full(len(ys), -np.inf)
    for line in lines:
        for a,b in zip(line,line[1:]+line[:1]):
            if a.imag == b.imag:
                continue
            lo,hi = sorted([a.imag,b.imag])
            start,end = np.searchsorted(ys,[lo,hi])
            if start == end:
                continue
            x = a.real+(ys[start:end]-a.imag)*(b.real-a.real)/(b.imag-a.imag)
            left[start:end] = np.minimum(x, left[start:end])
            right[start:end] = np.maximum(x, right[start:end])
    return left,right


def ink_spans(lines, y):
    """Even-odd fill intervals for the non-overlapping contours of these glyphs."""
    cuts = []
    for line in lines:
        for a,b in zip(line,line[1:]+line[:1]):
            if min(a.imag,b.imag) <= y < max(a.imag,b.imag):
                cuts.append(a.real+(y-a.imag)*(b.real-a.real)/(b.imag-a.imag))
    cuts.sort()
    return list(zip(cuts[::2],cuts[1::2],strict=True))


def inspect_font(font, path, paths):
    strings = sorted(set(PAIRS+CONTROLS+EXAMPLES+NFD+FORMULAS))
    runs = shape(path, strings)
    plain = shape(path, PAIRS, kerning=False)
    if any(g['g']==0 for run in runs.values() for g in run):
        raise ValueError(f'Missing glyph in Greek samples for {path}')
    upm = font['head'].unitsPerEm
    xh = font['OS/2'].sxHeight
    ys = np.arange(font['head'].yMin, font['head'].yMax, dtype=float)+0.5
    body = (ys >= .2*xh) & (ys <= .8*xh)

    @lru_cache(None)
    def outlines(gid):
        name = font.getGlyphName(gid)
        return [line for line,_ in paths(font,name,unslant=False)]

    @lru_cache(None)
    def edges(gid):
        return profile(outlines(gid),ys)

    @lru_cache(None)
    def spans(gid, row):
        return ink_spans(outlines(gid),ys[row])

    @lru_cache(None)
    def gap(pair, kerning=True):
        a,b = (runs if kerning else plain)[pair]
        if a['dy'] or b['dy'] or a['ay']:
            raise ValueError(f'Unexpected vertical positioning for {pair}')
        distance = edges(b['g'])[0]-edges(a['g'])[1]+a['ax']+b['dx']-a['dx']
        # Bounding edges can cross without filled areas touching. Confirm
        # contact at a scanline through ink on both glyphs.
        offset = a['ax']+b['dx']-a['dx']
        contact = False
        for row in np.flatnonzero(distance <= 0):
            if any(max(l,x+offset) <= min(r,z+offset)
                   for l,r in spans(a['g'],row) for x,z in spans(b['g'],row)):
                contact = True
                break
        band = distance[body]
        return float(distance.min()), float(np.median(band[np.isfinite(band)])), contact

    gs = font.getGlyphSet()
    def ink(chars):
        pen = AreaPen(gs)
        names = [font.getBestCmap()[ord(c)] for c in chars]
        for n in names:
            gs[n].draw(pen)
        return round(100*abs(pen.value)/(sum(gs[n].width for n in names)*xh),2)

    gaps, contacts = {}, []
    for pair, control in zip(PAIRS,CONTROLS):
        clearance, mid, contact = gap(pair)
        if contact:
            contacts.append(pair)
        extra = mid-gap(control)[1]
        gaps[pair] = [round(clearance,2),round(extra,2)]
    plain_gaps = {p:gap(p,False) for p in PAIRS}
    closest = min(gaps,key=lambda p:gaps[p][0])
    widest = max(gaps,key=lambda p:gaps[p][1])
    return dict(pairs=len(gaps), closest=closest, widest=widest, upm=upm,
                minGap=gaps[closest][0], maxExtra=gaps[widest][1],
                contacts=contacts,
                plainContacts=[p for p,v in plain_gaps.items() if v[2]],
                plainMinGap=round(min(v[0] for v in plain_gaps.values()),2),
                sampleContacts=[p for p in contacts if p in PROSE or p in WORDS],
                loose=[p for p,v in gaps.items() if v[1] > .1*upm],
                normalized=len(EXAMPLES),
                mismatches=[s for s,n in zip(EXAMPLES,NFD) if signature(runs[s])!=signature(runs[n])],
                greek=ink(LOWER), latin=ink(string.ascii_lowercase),
                advances={s:sum(g['ax'] for g in runs[s]) for s in FORMULAS+WORDS.split()},
                gaps=gaps)


def compare(old, new):
    return dict(newContacts=sorted(set(new['contacts'])-set(old['contacts'])),
                newMismatches=sorted(set(new['mismatches'])-set(old['mismatches'])),
                wider=[p for p,v in new['gaps'].items()
                       if v[1]-old['gaps'][p][1] > .025*new['upm']],
                advanceChanges={s:n-old['advances'][s] for s,n in new['advances'].items()
                                if n!=old['advances'][s]})
