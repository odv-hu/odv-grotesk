"""Verify desktop and web fonts before creating a release."""
import sys
from pathlib import Path
from fontTools.ttLib import TTFont
from build import STYLES
fonts = Path('fonts')
files = [fonts / 'ttf' / f'odvGrotesk-{style}.ttf' for style in STYLES]
files.append(fonts / 'otf/odvMath-Regular.otf')
for path in files:
    with TTFont(path, checkChecksums=2) as font, TTFont(fonts / 'webfonts' / path.with_suffix('.woff2').name) as web:
        font.ensureDecompiled()
        web.ensureDecompiled()
        assert font['name'].getDebugName(5).startswith('Version ' + sys.argv[1] + ';')
        assert font.getBestCmap() == web.getBestCmap()
        assert font['hmtx'].metrics == web['hmtx'].metrics
        if path.suffix == '.ttf':
            assert all(ord(c) in font.getBestCmap() for c in 'ŐőŰű⌀±−')
        else:
            assert 'MATH' in font
        print(path, font['name'].getDebugName(5))
