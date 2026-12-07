"""Run the actual legacy exporter's SG mapping callbacks with injected DMA effects."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from test_pen_heap_ownership import definition

PROJECT = Path(__file__).resolve().parents[2]

class LegacyMapping(unittest.TestCase):
    def test_dma_mapping_references_and_legacy_page_mapping(self):
        source = (PROJECT / 'chromium/kernel-experiments/dma-heap/legacy419/pen_system_heap419.c').read_text()
        actual = '\n'.join(definition(source, name) for name in (
            'static struct sg_table *pen_map(', 'static void pen_unmap(',
            'static void *pen_kmap(', 'static void pen_kunmap('))
        with tempfile.TemporaryDirectory(prefix='pb-legacy-heap-mapping-') as work:
            root = Path(work)
            (root / 'pen_heap_mapping_actual.inc').write_text(actual)
            for sanitized in (False, True):
                with self.subTest(sanitized=sanitized):
                    binary = root / ('sanitized' if sanitized else 'normal')
                    command = ['cc', '-std=c11', '-Wall', '-Wextra', '-Werror',
                               '-Wno-unused-parameter', '-O1', '-fno-pie', '-no-pie', '-I' + str(root)]
                    if sanitized:
                        command += ['-fsanitize=address,undefined', '-fno-omit-frame-pointer']
                    command += [str(Path(__file__).with_name('legacy419_heap_mapping_test.c')), '-o', str(binary)]
                    subprocess.run(command, check=True, timeout=30)
                    subprocess.run([str(binary)], check=True, timeout=10,
                                   env={**os.environ, 'ASAN_OPTIONS': 'abort_on_error=1:detect_leaks=1',
                                        'UBSAN_OPTIONS': 'halt_on_error=1'})

if __name__ == '__main__':
    unittest.main()
