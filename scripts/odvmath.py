"""Build odv Math: New Computer Modern Math Book at 112 %, renamed.

    python3 scripts/odvmath.py                     # download the pinned NewCM, build odv Math
    python3 scripts/odvmath.py path/to/Source.otf  # build from a local file (testing)

odv Grotesk's maths is Computer Modern: odv-latex's odv.sty sets New Computer Modern
Math Book at mathscale=1.12, the size at which it sits with the grotesk. Keynote can't
scale a font and the web only roughly (size-adjust), so odv Math is that font made
112 % larger once, here, and every app uses it at its nominal size.

The scaling touches no outline: unitsPerEm (and the CFF FontMatrix with it) is set to
1/1.12 of the original, so outlines, advances, kerning, the MATH table and the
vertical metrics all grow together. The font is renamed, as the GUST Font License
asks of modified versions, and keeps that licence; GUST-FONT-LICENSE.txt and
README-odvMath.txt go with it.

Writes fonts/otf/odvMath-Regular.otf and fonts/webfonts/odvMath-Regular.woff2.
"""
import hashlib
import sys
import tempfile
from http.client import HTTPException
import urllib.request
from pathlib import Path

from fontTools.ttLib import TTFont

ROOT = Path(__file__).resolve().parent.parent
SCALE = 1.12                      # = odv.sty's default mathscale
FAMILY, PS_NAME = 'odv Math', 'odvMath-Regular'
NEWCM_VERSION = '8.1.1'           # CTAN keeps only the latest: a new upstream fails the hash
NEWCM_URL = 'https://mirrors.ctan.org/fonts/newcomputermodern/otf/NewCMMath-Book.otf'
NEWCM_SHA256 = '2ea09ebc9167b1e1a66f31390dc917f2d4004ecfca72d51b28010e4ad6becd95'  # 8.1.1, licence checked: GFL
NEWCM_LICENSE_URL = 'https://mirrors.ctan.org/fonts/newcomputermodern/License.txt'
GFL_URL = 'https://tug.org/fonts/licenses/GUST-FONT-LICENSE.txt'
SOURCE = ('New Computer Modern Math Book {v} by Antonis Tsolomitis '
          '(https://ctan.org/pkg/newcomputermodern), after Computer Modern by Donald E. Knuth')
CHANGE = 'scaled to 112 % (unitsPerEm {a} -> {b}) and renamed odv Math'


def sources(url):
    # The CTAN redirector can choose a different mirror on each request.
    yield from [url] * 3
    if url == GFL_URL:
        yield 'https://www.gust.org.pl/fonts/licenses/GUST-FONT-LICENSE.txt'
    else:
        suffix = url.removeprefix('https://mirrors.ctan.org/')
        for mirror in ('https://ctan.math.illinois.edu/', 'https://ftp.fau.de/ctan/'):
            yield mirror + suffix


def check(url, data):
    if url == NEWCM_URL:
        digest = hashlib.sha256(data).hexdigest()
        if digest != NEWCM_SHA256:
            raise ValueError(f'Unexpected SHA256 {digest}. Check the upstream version and '
                             'licence before updating NEWCM_VERSION and NEWCM_SHA256.')
    else:
        marker = b'GUST Font License' if url == GFL_URL else b'NewComputerModern License'
        if marker not in data[:512] or b'<html' in data[:512].lower():
            raise ValueError('Unexpected licence text')


def fetch(url, name):
    path = ROOT / 'upstream' / name
    path.parent.mkdir(exist_ok=True)
    if path.exists():
        try:
            check(url, path.read_bytes())
            return path
        except ValueError as exc:
            print(f'Ignoring invalid cache for {name}: {exc}')
    for candidate in sources(url):
        try:
            with urllib.request.urlopen(candidate, timeout=30) as response:
                origin = response.geturl()
                data = response.read()
            check(url, data)
        except (OSError, HTTPException, ValueError) as exc:
            print(f'{name} from {candidate} failed: {exc}')
            continue
        with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
            staged = Path(tmp) / name
            staged.write_bytes(data)
            staged.replace(path)
        print(f'{name} downloaded from {origin}')
        return path
    raise RuntimeError(f'All sources failed for {name}. See the download log above.')


def source():
    return fetch(NEWCM_URL, 'NewCMMath-Book.otf')


README = '''odv Math
========

{note}.

The maths font for odv Grotesk: Computer Modern at the size at which it sits with
the grotesk (odv-latex sets it at mathscale=1.12). Only unitsPerEm changed; the
outlines, metrics and MATH table are New Computer Modern's, unmodified.

Licence: GUST Font License, see GUST-FONT-LICENSE.txt (an instance of the LaTeX
Project Public License 1.3c). The font is renamed, as that licence asks of
modified versions. New Computer Modern's own licence notes are in
NewCM-License.txt. odv Grotesk, in the same release, is under the SIL Open Font
License (OFL.txt).

Files to be renamed in derived works (GFL clause 1): odvMath-*.otf, odvMath-*.woff2.
'''


def licence_files(note):
    """GUST-FONT-LICENSE.txt, New Computer Modern's License.txt and a readme next to
    the font, so they travel with it in the release zip."""
    out = ROOT / 'fonts' / 'otf'
    out.mkdir(parents=True, exist_ok=True)
    (out / 'GUST-FONT-LICENSE.txt').write_bytes(fetch(GFL_URL, 'GUST-FONT-LICENSE.txt').read_bytes())
    (out / 'NewCM-License.txt').write_bytes(fetch(NEWCM_LICENSE_URL, 'NewCM-License.txt').read_bytes())
    (out / 'README-odvMath.txt').write_text(README.format(note=note))


def build(src, version, source_note=None):
    tt = TTFont(src)
    old = tt['head'].unitsPerEm
    new = round(old / SCALE)
    tt['head'].unitsPerEm = new
    if 'CFF ' in tt:
        cff = tt['CFF '].cff
        top = cff.topDictIndex[0]
        top.FontMatrix = [1 / new, 0, 0, 1 / new, 0, 0]
        cff.fontNames = [PS_NAME]
        top.FullName, top.FamilyName = FAMILY, FAMILY
        if hasattr(top, 'Weight'):
            top.Weight = 'Regular'
    elif 'glyf' in tt:
        raise SystemExit('odv Math expects a CFF (.otf) source')

    note = (source_note or SOURCE.format(v=NEWCM_VERSION)) + '; ' + CHANGE.format(a=old, b=new)
    name = tt['name']
    copyright_ = name.getDebugName(0) or ''
    for rec in list(name.names):
        if rec.nameID in (16, 17, 18, 21, 22, 25):
            name.removeNames(nameID=rec.nameID)
    for nid, s in {
        0: f'{copyright_} odv Math: {note}.'.strip(),
        1: FAMILY, 2: 'Regular', 3: f'{version};ODV;{PS_NAME}', 4: FAMILY,
        5: f'Version {version}; {note}', 6: PS_NAME,
        8: 'o d v', 11: 'https://odv.hu',
        13: 'GUST Font License (an instance of the LaTeX Project Public License 1.3c); '
            'see GUST-FONT-LICENSE.txt.',
        14: 'https://tug.org/fonts/licenses/GUST-FONT-LICENSE.txt',
    }.items():
        name.setName(s, nid, 3, 1, 0x409)
        if name.getName(nid, 1, 0, 0):
            name.setName(s, nid, 1, 0, 0)
    tt['OS/2'].achVendID = 'NONE'
    from build import font_revision          # same scheme as odv Grotesk
    tt['head'].fontRevision = font_revision(version)

    otf = ROOT / 'fonts' / 'otf' / f'{PS_NAME}.otf'
    otf.parent.mkdir(parents=True, exist_ok=True)
    tt.save(otf)
    web = ROOT / 'fonts' / 'webfonts' / f'{PS_NAME}.woff2'
    web.parent.mkdir(parents=True, exist_ok=True)
    tt.flavor = 'woff2'
    tt.save(web)
    print(f'{otf.name}: {Path(src).name} at {SCALE:.0%} (unitsPerEm {old} -> {new})')
    return otf


if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from build import VERSION
    if len(sys.argv) > 1:
        build(sys.argv[1], VERSION, f'{Path(sys.argv[1]).name} (local test build)')
    else:
        src = source()
        build(src, VERSION)
        old = TTFont(src)['head'].unitsPerEm
        licence_files(SOURCE.format(v=NEWCM_VERSION) + '; ' + CHANGE.format(a=old, b=round(old / SCALE)))
