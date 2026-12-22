import hashlib
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

from scripts import odvmath as math


class Response(BytesIO):
    def geturl(self):
        return 'https://mirror.example/source'


class DownloadTest(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.enterContext(patch.object(math, 'ROOT', Path(cache.name)))
        self.enterContext(patch.object(math, 'NEWCM_SHA256', hashlib.sha256(b'font').hexdigest()))
        self.open = self.enterContext(patch('urllib.request.urlopen'))

    def test_bad_cache_offline_and_wrong_hash(self):
        path = math.ROOT / 'upstream/NewCMMath-Book.otf'
        path.parent.mkdir()
        path.write_bytes(b'old')
        self.open.side_effect = [URLError('offline'), TimeoutError(), Response(b'bad'), Response(b'font')]
        self.assertEqual(math.source().read_bytes(), b'font')
        self.assertEqual(math.source(), path)
        self.assertEqual(self.open.call_count, 4)
        self.assertIn('illinois.edu', self.open.call_args.args[0])

    def test_no_partial_cache(self):
        self.open.side_effect = lambda *a, **kw: Response(b'wrong')
        with self.assertRaises(RuntimeError):
            math.source()
        self.assertEqual(list((math.ROOT / 'upstream').iterdir()), [])

    def test_licences(self):
        for url, text in [(math.GFL_URL, b'GUST Font License'),
                          (math.NEWCM_LICENSE_URL, b'NewComputerModern License')]:
            self.open.side_effect = [Response(b'<html>error'), TimeoutError(), TimeoutError(), Response(text)]
            self.assertEqual(math.fetch(url, text.decode()).read_bytes(), text)
            self.assertNotEqual(self.open.call_args.args[0], url)
