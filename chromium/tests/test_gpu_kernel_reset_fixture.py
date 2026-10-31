"""Execute the actual browser fixture with explicit WebGL/DOM host boundaries."""
from html.parser import HTMLParser
from pathlib import Path
import subprocess
import tempfile
import unittest


HERE = Path(__file__).parent


class Script(HTMLParser):
    def __init__(self):
        super().__init__()
        self.inside = False
        self.scripts = []

    def handle_starttag(self, tag, attributes):
        if tag == 'script':
            assert not self.inside and not attributes
            self.inside = True
            self.scripts.append('')

    def handle_endtag(self, tag):
        if tag == 'script':
            self.inside = False

    def handle_data(self, data):
        if self.inside:
            self.scripts[-1] += data


class KernelFixtureTests(unittest.TestCase):
    def test_actual_fixture_javascript(self):
        parser = Script()
        parser.feed((HERE / 'fixtures/gpu-kernel-reset.html').read_text())
        self.assertEqual(len(parser.scripts), 1)
        self.assertFalse(parser.inside)
        with tempfile.TemporaryDirectory(prefix='gpu-kernel-fixture-') as directory:
            source = Path(directory) / 'fixture.js'
            source.write_text(parser.scripts[0])
            subprocess.run(['node', str(HERE / 'gpu_kernel_reset_fixture_test.mjs'), str(source)],
                           check=True, timeout=10)


if __name__ == '__main__':
    unittest.main()
