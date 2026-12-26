"""Verify desktop and web fonts before creating a release."""
import sys
from pathlib import Path
from fontTools.ttLib import TTFont
import technical
from build import PS_FAMILY, STYLES
fonts = Path('fonts')
files = [fonts / 'ttf' / f'{family}-{style}.ttf' for family in (PS_FAMILY, technical.PS_FAMILY) for style in STYLES]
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
            if path.name.startswith(technical.PS_FAMILY):
                assert font['name'].getDebugName(6) == path.stem
                assert font['name'].getDebugName(1).startswith(technical.FAMILY)
                assert all(ord(c) in font.getBestCmap() for c in '₀₂₉□\u2009\u202f\u2011')
                with TTFont(fonts / 'ttf' / path.name.replace(technical.PS_FAMILY, PS_FAMILY)) as text:
                    assert not list(technical.compare(text, font))
        else:
            assert 'MATH' in font
        print(path, font['name'].getDebugName(5))
