"""Execute actual allocator/ioctl functions with kernel effects fault-injected.

This covers transaction ownership, not DMA hardware, mmap or unload acceptance.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

HEAP = Path(__file__).resolve().parents[1] / 'kernel-experiments/dma-heap'


def exporter(legacy):
    name = 'legacy419/pen_system_heap419.c' if legacy else 'pen_system_heap.c'
    return (HEAP / name).read_text()


def structure(source, name):
    start = source.index('struct ' + name + ' {')
    return source[start:source.index('\n};', start) + 3]


def definition(source, name):
    start=source.index('\n'+name)+1
    end=source.index('\n}\n',start)+3
    return source[start:end]


class Ownership(unittest.TestCase):
    def test_actual_kernel_allocation_and_fd_transaction(self):
        for legacy in (False, True):
            with self.subTest(legacy419=legacy):
                self.check_source(legacy)

    def check_source(self, legacy):
        source = exporter(legacy)
        buffer = (HEAP / 'pen_heap_buffer.h').read_text()
        actual='\n'.join([source[:source.index('#include')], structure(buffer, 'pen_heap_buffer'),
            buffer[buffer.index('static atomic_long_t charged_bytes'):buffer.index('\nstatic int recovery_show')],
            *[definition(buffer, name) for name in (
                'static bool charge(', 'static void free_pages_owned(', 'static void free_buffer(', 'static void pen_release(')],
            *[definition(source, name) for name in (
                'static int pen_mmap(', 'static void *pen_vmap(', 'static void pen_vunmap(',
                'static int pen_begin_partial(', 'static int pen_end_partial(')]])
        with tempfile.TemporaryDirectory(prefix='pen-heap-ownership-') as work:
            root=Path(work);(root/'pen_heap_actual.inc').write_text(actual)
            for sanitized in (False,True):
                with self.subTest(sanitized=sanitized):
                    binary=root/('sanitized' if sanitized else 'normal')
                    command=['cc','-std=c11','-Wall','-Wextra','-Werror','-Wno-unused-parameter',
                             '-O1','-fno-pie','-no-pie','-I'+str(root)]
                    if sanitized:command+=['-fsanitize=address,undefined','-fno-omit-frame-pointer']
                    if legacy:command+=['-DPEN_LEGACY_HEAP419']
                    command += [str(Path(__file__).with_name('pen_heap_ownership_test.c')),'-pthread','-o',str(binary)]
                    subprocess.run(command,check=True,timeout=30)
                    subprocess.run([str(binary)],check=True,timeout=10,env={**os.environ,
                        'ASAN_OPTIONS':'abort_on_error=1:detect_leaks=1','UBSAN_OPTIONS':'halt_on_error=1'})


if __name__=='__main__':unittest.main()
