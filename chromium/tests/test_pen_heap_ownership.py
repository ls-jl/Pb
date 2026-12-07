"""Execute actual allocator/ioctl functions with kernel effects fault-injected.

This covers transaction ownership, not DMA hardware, mmap or unload acceptance.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

PROJECT=Path(__file__).resolve().parents[2]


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
        name = 'legacy419/pen_system_heap419.c' if legacy else 'pen_system_heap.c'
        source=(PROJECT/'chromium/kernel-experiments/dma-heap'/name).read_text()
        struct=source[source.index('struct pen_heap_buffer {'):source.index('\n};')+3]
        actual='\n'.join([source[:source.index('#include')],struct,
            source[source.index('static atomic_long_t charged_bytes'):source.index('\nstatic int recovery_show')],
            *[definition(source, name) for name in (
                'static bool charge(', 'static void free_pages_owned(', 'static void free_buffer(', 'static void pen_release(',
                'static int allocate_pages(',
                'static struct dma_buf *allocate(', 'static long pen_ioctl(',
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
