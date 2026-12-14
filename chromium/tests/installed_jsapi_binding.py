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
"""Verify the measured installer SONAME/RUNPATH rewrite without ignoring code."""
import hashlib
import io

from elftools.elf.elffile import ELFFile


def verify_installed_jsapi(original, installed, name, directory):
    source, target = ELFFile(io.BytesIO(original)), ELFFile(io.BytesIO(installed))
    assert source.elfclass == target.elfclass == 64 and source.little_endian == target.little_endian
    for key in ('e_machine', 'e_type', 'e_entry', 'e_flags'):
        assert source.header[key] == target.header[key]
    left = {section.name: section for section in source.iter_sections()}
    right = {section.name: section for section in target.iter_sections()}
    assert len(left) == source.num_sections() and len(right) == target.num_sections()
    assert left.keys() == right.keys(), 'Installer added or removed ELF sections'
    assert right['.dynstr'].data() == left['.dynstr'].data() + (directory + '/\0' + name + '\0').encode()

    def symbols(elf, section):
        result = []
        for symbol in section.iter_symbols():
            entry = dict(symbol.entry)
            index = entry['st_shndx']
            if isinstance(index, int) and index:
                owner = elf.get_section(index)
                entry['st_shndx'] = owner.name
                if entry['st_info']['type'] == 'STT_SECTION':
                    entry['st_value'] -= owner['sh_addr']
            result.append((symbol.name, entry))
        return result

    def dynamic(elf, sections, renamed):
        result = []
        runpaths = []
        for tag in sections['.dynamic'].iter_tags():
            kind = tag.entry.d_tag
            if kind == 'DT_RUNPATH':
                runpaths.append(tag.runpath)
                continue
            value = tag.entry.d_val
            if kind == 'DT_SONAME':
                assert tag.soname == (name if renamed else 'libjsapi_browser.so')
                value = 'installer-soname'
            elif kind in ('DT_HASH', 'DT_STRTAB'):
                section = '.hash' if kind == 'DT_HASH' else '.dynstr'
                assert value == sections[section]['sh_addr']
                value = section
            elif kind == 'DT_STRSZ':
                assert value == sections['.dynstr']['sh_size']
                value = 'installer-string-size'
            result.append((kind, value))
        assert runpaths == ([directory + '/'] if renamed else [])
        return result

    assert dynamic(source, left, False) == dynamic(target, right, True), 'Unexpected dynamic-loader change'
    for name, section in left.items():
        other = right[name]
        for key in ('sh_type', 'sh_flags', 'sh_addralign', 'sh_entsize'):
            if name == '.dynstr' and key == 'sh_addralign':
                assert (section[key], other[key]) == (1, 8)
            else:
                assert section[key] == other[key], (name, key)
        if name not in ('.hash', '.dynstr', '.dynamic'):
            assert section['sh_addr'] == other['sh_addr'], name
        if name in ('.dynsym', '.symtab'):
            assert symbols(source, section) == symbols(target, other), name
        elif name not in ('.dynstr', '.dynamic'):
            assert section.data() == other.data(), name
    return dict(kind='measured-installer-soname-runpath-v1', code_data_and_symbols_unchanged=True,
        original_sha256=hashlib.sha256(original).hexdigest(), installed_sha256=hashlib.sha256(installed).hexdigest())
