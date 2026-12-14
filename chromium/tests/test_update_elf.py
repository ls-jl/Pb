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
"""Actual native ELF rewrite checker with ASan/UBSan and adversarial fixtures.

Optional --original/--installed inputs qualify the exact measured firmware
transform without committing binary payloads. Synthetic fixtures are not loader
or firmware acceptance.
"""
import argparse
from pathlib import Path
import struct
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
NAME = 'libjsapi_browser_12345_99.so'
DIRECTORY = '/userdisk/secondary/miniapp/data/mini_app/pkg/8001237796221269/a/libs'


def fixture(installed):
    names = ['', '.shstrtab', '.hash', '.dynstr', '.dynamic', '.text', '.dynsym', '.symtab', '.strtab', '.bss']
    strings = b'\0'+b''.join(name.encode()+b'\0' for name in names[1:])
    dynstr = b'\0libjsapi_browser.so\0probe\0'
    original_length = len(dynstr)
    if installed:
        dynstr += (DIRECTORY+'/\0'+NAME+'\0').encode()
    address = 0x3000 if installed else 0
    tags = [(4, address+0x300), (5, address+0x400), (10, len(dynstr)),
            (14, original_length+len(DIRECTORY)+2 if installed else 1)]
    if installed:
        tags.append((29, original_length))
    tags.append((0, 0))
    values = [b'', strings, struct.pack('<IIIII', 1, 2, 0, 0, 0), dynstr,
              b''.join(struct.pack('<QQ', *tag) for tag in tags), b'\x00\x00\x80\xd2',
              struct.pack('<IBBHQQ', 21, 0x12, 0, 5, 0x1000, 4),
              struct.pack('<IBBHQQ', 0, 3, 0, 5, 0x1000, 0), b'\0', b'']
    types = [0, 3, 5, 3, 6, 1, 11, 2, 3, 8]
    addresses = [0, 0, address+0x300, address+0x400, address+0x500, 0x1000, 0x700, 0, 0, 0x2000]
    data = bytearray(64)
    headers = []
    for i, value in enumerate(values):
        while len(data) % 8:
            data.append(0)
        offset = len(data)
        data.extend(value)
        headers.append(struct.pack('<IIQQQQIIQQ', strings.find(names[i].encode()+b'\0'), types[i],
            0, addresses[i], offset, 8 if types[i] == 8 else len(value),
            3 if i == 6 else 8 if i == 7 else 0, 0,
            8 if installed and i == 3 else 1,
            16 if i == 4 else 24 if i in (6, 7) else 0))
    while len(data) % 8:
        data.append(0)
    table = len(data)
    data.extend(b''.join(headers))
    struct.pack_into('<16sHHIQQQIHHHHHH', data, 0, b'\x7fELF\x02\x01\x01', 3, 183, 1,
                     0, 0, table, 0, 64, 56, 0, 64, len(names), 1)
    return data, table


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--original', type=Path)
    parser.add_argument('--installed', type=Path)
    parser.add_argument('--name', default=NAME)
    parser.add_argument('--directory', default=DIRECTORY)
    args = parser.parse_args()
    assert bool(args.original) == bool(args.installed)
    with tempfile.TemporaryDirectory(prefix='pen-update-elf-') as scratch:
        directory = Path(scratch)
        source = directory/'test.cc'
        source.write_text('''#include "pen-update-elf.h"
#include <fstream>
#include <iterator>
std::string read(const char* path){std::ifstream f(path,std::ios::binary);return {std::istreambuf_iterator<char>(f),{}};}
int main(int n,char**v){if(n!=5)return 2;return pen_update_bridge::InstalledJsapiMatches(read(v[1]),read(v[2]),v[3],v[4])?0:1;}
''')
        binary = directory/'check'
        subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                        '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                        '-I'+str(ROOT/'chromium/shared'), str(source), '-o', str(binary)],
                       check=True, timeout=90)
        original, _ = fixture(False)
        installed, table = fixture(True)
        left, right = directory/'original', directory/'installed'
        left.write_bytes(original)

        def check(value, expected, name=NAME, location=DIRECTORY):
            right.write_bytes(value)
            result = subprocess.run([str(binary), str(left), str(right), name, location], timeout=20)
            assert result.returncode == expected, (expected, result.returncode)

        check(installed, 0)
        check(installed, 1, location=DIRECTORY+'-foreign')
        check(installed, 1, name='libjsapi_foreign.so')
        for section, field in [(5, 0), (5, 4), (5, 16), (5, 32), (6, 40), (3, 48)]:
            bad = bytearray(installed)
            bad[table+section*64+field] ^= 1
            check(bad, 1)
        for section in (2, 4, 5, 6, 7):
            bad = bytearray(installed)
            offset = struct.unpack_from('<Q', bad, table+section*64+24)[0]
            bad[offset] ^= 1
            check(bad, 1)
        for length in (0, 63, 128, len(installed)-1):
            check(installed[:length], 1)
        if args.original:
            result = subprocess.run([str(binary), str(args.original), str(args.installed),
                                     args.name, args.directory], timeout=20)
            assert result.returncode == 0, 'Measured firmware rewrite was rejected'
            print('Measured installed JSAPI ELF rewrite matches native code/data/symbol checker')
        print('Native ELF checker: exact transform, code/data/symbol/header/loader changes and bounds passed')


if __name__ == '__main__':
    main()
