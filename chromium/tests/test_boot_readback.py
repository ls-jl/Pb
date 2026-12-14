# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exercise the production bounded FIT reader without opening block devices."""
from pathlib import Path
import os
import struct
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]


def fit(part_size=0x20000, position=0x2000, duplicate=False, arch=b'arm64\0'):
    strings, struct_block = bytearray(), bytearray()

    def word(i):
        return struct.pack('>I', i)

    def padded(data):
        return data + b'\0' * (-len(data) % 4)

    def node(name):
        struct_block.extend(word(1) + padded(name + b'\0'))

    def prop(key, value):
        start = len(strings)
        strings.extend(key + b'\0')
        struct_block.extend(word(3) + word(len(value)) + word(start) + padded(value))

    def end():
        struct_block.extend(word(2))

    node(b'')
    node(b'images')
    node(b'kernel')
    prop(b'arch', arch)
    prop(b'type', b'kernel\0')
    prop(b'compression', b'none\0')
    prop(b'data-position', word(position))
    if duplicate:
        prop(b'data-position', word(position + 0x1000))
    prop(b'data-size', word(part_size))
    node(b'hash')
    prop(b'algo', b'sha256\0')
    prop(b'value', b'\x7f' * 32)
    end()
    end()
    end()
    node(b'configurations')
    prop(b'default', b'conf\0')
    node(b'conf')
    prop(b'kernel', b'kernel\0')
    end()
    end()
    end()
    struct_block.extend(word(9))
    strings_pos = 56 + len(struct_block)
    return (struct.pack('>10I', 0xd00dfeed, strings_pos + len(strings),
                        56, strings_pos, 40, 17, 16, 0, len(strings), len(struct_block))
            + b'\0' * 16 + struct_block + strings)


class BootDirectoryTests(unittest.TestCase):
    def test_exact_kernel_and_bounds(self):
        with tempfile.TemporaryDirectory() as work:
            binary = Path(work) / 'read-fit'
            subprocess.run(
                ['c++', '-std=c++17', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                 '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                 '-I' + str(ROOT / 'chromium/runtime'), '-x', 'c++', '-', '-o', str(binary)],
                check=True, text=True,
                input='#include "pen-boot-readback.h"\n#include <iostream>\n'
                      '#include <cassert>\n'
                      'int main(){std::string b(std::istreambuf_iterator<char>(std::cin),{});'
                      'uint32_t e=0,v=0;'
                      'pen_boot::observeSymbol("0123456789abcdef T dma_buf_export",e,v);'
                      'pen_boot::observeSymbol("0123456789abcdef r __ksymtab_dma_buf_export [other]",e,v);'
                      'assert(!e && !v);'
                      'pen_boot::observeSymbol("0123456789abcdef r __ksymtab_dma_buf_export",e,v);'
                      'pen_boot::observeSymbol("0000000000000000 r __crc_dma_buf_export",e,v);'
                      'assert(e==1 && v==1);'
                      'auto r=pen_boot::fitKernel(b,33554432);'
                      'std::cout<<r.position<<" "<<r.size<<" "<<r.declared_sha256;}')

            def check(data):
                return subprocess.check_output([binary], input=data, timeout=3).decode().split()

            artifact = fit()
            self.assertEqual(check(artifact), ['8192', '131072', '7f' * 32])
            for bad in (artifact[:30], artifact[:-1], fit(position=64), fit(part_size=0x4000000),
                        fit(duplicate=True), fit(arch=b'arm\0'), b'unknown',
                        artifact[:8] + b'\xff' * 4 + artifact[12:]):
                self.assertEqual(check(bad), ['0', '0'])
            # An optional local reference is never copied into the project or Git.
            if 'PEN_FIT_FIXTURE' in os.environ:
                with Path(os.environ['PEN_FIT_FIXTURE']).open('rb') as stock:
                    self.assertEqual(check(stock.read(65536))[:2], ['198656', '10643464'])


if __name__ == '__main__':
    unittest.main()
