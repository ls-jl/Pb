# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
"""Run the production ARM64 admission parser under ASan/UBSan, without devices."""
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[2]
BASE = 0xffff800010000000


def module(imports=('export_000', 'data_export'), *, vermagic='5.10.160 SMP mod_unload aarch64', exports=(), scaffold=640):
    names = bytearray(b'\0')
    sections = [(0, 0, b'', 0, 0)]
    for name, kind, data, link, entry in (
        ('.shstrtab', 3, b'', 0, 0), ('.strtab', 3, b'\0'+b'\0'.join(x.encode() for x in
            (*imports, *('__ksymtab_'+x for x in exports)))+b'\0', 0, 0),
        ('.symtab', 2, b'', 2, 24), ('.modinfo', 1, b'vermagic='+vermagic.encode()+b'\0', 0, 0),
        ('.gnu.linkonce.this_module', 1, bytes(scaffold), 0, 0),
        ('__ksymtab_gpl', 1, bytes(len(exports)*12), 0, 0)):
        at = len(names)
        names += name.encode()+b'\0'
        sections.append((at, kind, data, link, entry))
    symbols = bytearray(24)
    offset = 1
    for name in imports:
        symbols += struct.pack('<IBBHQQ', offset, 0x10, 0, 0, 0, 0)
        offset += len(name)+1
    for index, name in enumerate(exports):
        symbols += struct.pack('<IBBHQQ', offset, 0, 0, 6, index*12, 12)
        offset += len('__ksymtab_'+name)+1
    sections[1] = (*sections[1][:2], bytes(names), 0, 0)
    sections[3] = (*sections[3][:2], bytes(symbols), 2, 24)
    data = bytearray(64)
    headers = bytearray()
    for name, kind, body, link, entry in sections:
        at = len(data)
        data += body
        headers += struct.pack('<IIQQQQIIQQ', name, kind, 0, 0, at, len(body), link, 0, 1, entry)
    section_offset = len(data)
    data += headers
    struct.pack_into('<16sHHIQQQIHHHHHH', data, 0, b'\x7fELF\x02\x01\x01'+bytes(9),
                     1, 183, 1, 0, 0, section_offset, 0, 64, 0, 0, 64, len(sections), 1)
    return bytes(data)


def image(legacy=False):
    body = bytearray(2*1024*1024)
    struct.pack_into('<QQ', body, 16, len(body)+4096, 0)
    struct.pack_into('<I', body, 56, 0x644d5241)
    if legacy:
        source = (PROJECT/'chromium/runtime/pen-kernel-419-features.inc').read_text()
    else:
        source = (PROJECT/'chromium/runtime/pen-kernel-features.h').read_text()
        source += (PROJECT/'chromium/runtime/pen-kernel-sync-features.inc').read_text()
    checks = re.findall(r'\{"([A-Za-z_0-9]+)",(0x[0-9a-f]+|[0-9]+),(0x[0-9a-f]+)\}', source)
    calls = re.findall(r'Call\("([A-Za-z_0-9]+)",([0-9]+),"([A-Za-z_0-9]+)"', source)
    functions = {row[0] for row in checks} | {x for row in calls for x in (row[0], row[2])}
    functions |= {f'export_{i:03d}' for i in range(80)}
    offsets = {name: 0x1000+index*2048 for index, name in enumerate(sorted(functions))}
    for name, relative, instruction in checks:
        struct.pack_into('<I', body, offsets[name]+int(relative, 0), int(instruction, 16))
    for name, relative, target in calls:
        at = offsets[name]+int(relative)
        struct.pack_into('<I', body, at, 0x94000000 | (((offsets[target]-at)//4) & 0x3ffffff))
    strings, records = 0x180000, {}
    for index, name in enumerate(sorted(functions | {'data_export'})):
        name_at = strings
        encoded = name.encode()+b'\0'
        body[strings:strings+len(encoded)] = encoded
        strings += len(encoded)
        stride = 8 if legacy else 12
        at = 0x100000+index*stride
        target = offsets.get(name, len(body)+128)  # Exported BSS data, absent from kallsyms.
        struct.pack_into('<ii', body, at, target-at, name_at-at-4)
        if not legacy:
            struct.pack_into('<i', body, at+8, 0x17ffff-at-8)
        records[name] = at
    notes = b'production-admission-synthetic-build-id\0'
    body[0x1c0000:0x1c0000+len(notes)] = notes
    symbols = ''.join(f'{BASE+at:016x} T {name}\n' for name, at in sorted(offsets.items()))
    return body, symbols, notes, offsets, records


def fit(payload):
    strings = b'type\0compression\0data-size\0data-position\0'
    tree = bytearray()
    def word(value): tree.extend(struct.pack('>I', value))
    def node(name):
        word(1)
        tree.extend(name.encode()+b'\0')
        tree.extend(bytes((-len(tree)) % 4))
    def prop(name, value):
        word(3); word(len(value)); word(strings.index(name.encode()+b'\0'))
        tree.extend(value); tree.extend(bytes((-len(tree)) % 4))
    node(''); node('images'); node('kernel')
    prop('type', b'kernel\0'); prop('compression', b'none\0')
    prop('data-size', struct.pack('>I', len(payload)))
    prop('data-position', struct.pack('>I', 2048))
    word(2); word(2); word(2); word(9)
    total = 56+len(tree)+len(strings)
    header = struct.pack('>10I', 0xd00dfeed, total, 56, 56+len(tree), 40, 17, 16, 0, len(strings), len(tree))
    return header+bytes(16)+tree+strings+bytes(2048-total)+payload


class KernelFeatures(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='pen-kernel-features-')
        cls.root = Path(cls.temp.name)
        cls.binary = cls.root/'fixture'
        subprocess.run(['c++', '-std=c++17', '-O1', '-Wall', '-Wextra', '-Werror',
                        '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                        str(PROJECT/'chromium/tests/kernel_features_fixture.cc'), '-o', str(cls.binary)],
                       check=True, timeout=90)

    @classmethod
    def tearDownClass(cls): cls.temp.cleanup()

    def run_fixture(self, body, symbols, notes, *, role='allocator', payload=None, error=None, providers=()):
        for name, data in (('image', body), ('symbols', symbols.encode()), ('notes', notes),
                           ('module', module() if payload is None else payload)):
            (self.root/name).write_bytes(data)
        provider_paths = []
        for index, provider in enumerate(providers):
            path = self.root/f'provider-{index}'
            path.write_bytes(provider)
            provider_paths.append(str(path))
        result = subprocess.run([str(self.binary), str(self.root/'image'), str(self.root/'symbols'),
                                 role, str(self.root/'module'), str(self.root/'notes'), *provider_paths],
                                capture_output=True, text=True, timeout=10,
                                env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                                         UBSAN_OPTIONS='halt_on_error=1'))
        if error:
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertIn(error, result.stderr)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('matched exports=', result.stdout)

    def test_live_mapping_and_data_exports_without_whole_image_pin(self):
        body, symbols, notes, _, _ = image()
        for role in ('allocator', 'owned'):
            self.run_fixture(body, symbols, notes, role=role)
            self.run_fixture(fit(body), symbols, notes, role=role)
        body[-7] = 42
        self.run_fixture(body, symbols, notes)
        # Ambiguous non-exported local names cannot make the entire table fail.
        symbols += f'{BASE+256:016x} t duplicate_local\n{BASE+512:016x} t duplicate_local\n'
        self.run_fixture(body, symbols, notes)

    def test_required_fragments_and_call_destinations(self):
        body, symbols, notes, offsets, _ = image()
        body[offsets['dma_buf_mmap']+0x1c] ^= 1
        self.run_fixture(body, symbols, notes, error='kernel-fragment:dma_buf_mmap')
        body, symbols, notes, offsets, _ = image()
        body[offsets['dev_pm_qos_add_request']+72] ^= 1
        self.run_fixture(body, symbols, notes, role='owned', error='kernel-call:')

    def test_import_namespace_and_module_abi(self):
        body, symbols, notes, _, records = image()
        self.run_fixture(body, symbols, notes, payload=module(('unexported_function',)), error='kernel-missing-export:')
        at=records['data_export']
        name=at+4+struct.unpack_from('<i',body,at+4)[0]
        struct.pack_into('<i', body, at+8, name-at-8)
        self.run_fixture(body, symbols, notes, error='kernel-export-namespace:')
        body, symbols, notes, _, _ = image()
        self.run_fixture(body, symbols, notes, payload=module(vermagic='5.10.160 SMP preempt aarch64'), error='module-abi')
        self.run_fixture(body, symbols, notes, payload=module()[:63], error='module-elf')

    def test_owned_bundle_dependencies_are_checked_in_load_order(self):
        body, symbols, notes, _, _ = image()
        target = module(('owned_helper',))
        self.run_fixture(body, symbols, notes, payload=target, error='kernel-missing-export:')
        self.run_fixture(body, symbols, notes, payload=target,
                         providers=(module(exports=('owned_helper',)),))
        self.run_fixture(body, symbols, notes, payload=target,
                         providers=(module(('unexported_dependency',), exports=('owned_helper',)),),
                         error='kernel-missing-export:unexported_dependency')

    def test_stale_mapping_truncated_or_malformed_evidence(self):
        body, symbols, notes, _, records = image()
        self.run_fixture(body, symbols.replace('ffff8000', 'ffff8100'), notes+b'unknown', error='kernel-note-mismatch')
        self.run_fixture(body, symbols.replace('ffff8000', '00000000'), notes, error='kernel-live-anchor-mismatch')
        self.run_fixture(body[:60], symbols, notes, error='kernel-container')
        struct.pack_into('<i', body, records['export_000']+4, 0x7fffffff)
        self.run_fixture(body, symbols, notes, error='kernel-export-anchor')
        broken = bytearray(fit(image()[0]))
        struct.pack_into('>I', broken, 4, len(broken)+1)
        self.run_fixture(broken, symbols, notes, error='kernel-fit-bounds')

    def test_legacy_allocator_is_separate_from_owned_gpu_and_newer_abi(self):
        body, symbols, notes, offsets, _ = image(legacy=True)
        legacy = module(vermagic='4.19.161 SMP mod_unload aarch64', scaffold=896)
        self.run_fixture(body, symbols, notes, role='allocator419', payload=legacy)
        self.run_fixture(fit(body), symbols, notes, role='allocator419', payload=legacy)
        self.run_fixture(body, symbols, notes, role='owned419', payload=legacy,
                         error='kernel-owned-gpu-abi-unsupported')
        self.run_fixture(body, symbols, notes, role='allocator419', payload=module(), error='module-abi')
        self.run_fixture(body, symbols, b'', role='allocator419', payload=legacy, error='kernel-note-missing')
        body[offsets['arch_setup_dma_ops']+0x24] ^= 1
        self.run_fixture(body, symbols, notes, role='allocator419', payload=legacy,
                         error='kernel-fragment:arch_setup_dma_ops')


if __name__ == '__main__': unittest.main()
