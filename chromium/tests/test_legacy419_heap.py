"""Exercise common attachment ownership with both exporters' real SG callbacks."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from test_pen_heap_ownership import HEAP, definition, exporter, structure

class LegacyMapping(unittest.TestCase):
    def test_dma_mapping_references_and_legacy_page_mapping(self):
        for legacy in (False, True):
            with self.subTest(legacy419=legacy):
                self.check_mapping(legacy)

    def check_mapping(self, legacy):
        source = exporter(legacy)
        buffer = (HEAP / 'pen_heap_buffer.h').read_text()
        callbacks = ['static struct sg_table *pen_map(', 'static void pen_unmap(', 'static void pen_detach(']
        if legacy:
            callbacks += ['static void *pen_kmap(', 'static void pen_kunmap(']
        actual = '\n'.join([structure(buffer, 'pen_heap_buffer'),
                            structure(source, 'pen_heap_attachment'),
                            definition(buffer, 'static int pen_attach('),
                            *(definition(source, name) for name in callbacks)])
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
                    if legacy:
                        command += ['-DPEN_LEGACY_HEAP419']
                    command += [str(Path(__file__).with_name('legacy419_heap_mapping_test.c')), '-o', str(binary)]
                    subprocess.run(command, check=True, timeout=30)
                    subprocess.run([str(binary)], check=True, timeout=10,
                                   env={**os.environ, 'ASAN_OPTIONS': 'abort_on_error=1:detect_leaks=1',
                                        'UBSAN_OPTIONS': 'halt_on_error=1'})

if __name__ == '__main__':
    unittest.main()
