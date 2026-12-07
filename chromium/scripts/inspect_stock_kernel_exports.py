#!/usr/bin/env python3
"""Inspect PREL32 export records in a local ARM64 Image; never load a module.

The Image must be independently extracted/hashed from the selected boot slot.
Matching live function addresses anchor the relative records. Function presence
in kallsyms alone is deliberately not treated as a module export or ABI proof.
"""
import argparse
from array import array
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import sys

IDENTIFIER = re.compile(rb'[A-Za-z_][A-Za-z_0-9]*\Z')


def parse_kallsyms(text):
    symbols = {}
    ambiguous = set()
    for line in text.splitlines():
        fields = line.split()
        if len(fields) != 3 or fields[1] not in ('T', 't'):
            continue
        if not re.fullmatch(r'[0-9a-fA-F]{16}', fields[0]):
            raise ValueError('Invalid ARM64 kallsyms address')
        address = int(fields[0], 16)
        if not address:
            continue
        if fields[2] in symbols and symbols[fields[2]] != address:
            ambiguous.add(fields[2])
        symbols[fields[2]] = address
    return {name: address for name, address in symbols.items() if name not in ambiguous}


def parse_imports(text):
    imports = set()
    for line in text.splitlines():
        fields = line.split()
        if len(fields) >= 8 and fields[0].endswith(':') and fields[4] == 'GLOBAL' and fields[6] == 'UND':
            imports.add(fields[7])
    if not imports:
        raise ValueError('No strong module imports found')
    return imports


def inspect_image(image, live_functions, *, min_anchors=16, min_records=64, record_size=12):
    if len(image) < 64 or image[56:60] != b'ARM\x64':
        raise ValueError('Requires an uncompressed little-endian ARM64 Image')
    image_size, flags = struct.unpack_from('<QQ', image, 16)
    if flags & 1:
        raise ValueError('Big-endian Image is not supported')
    if not len(image) <= image_size <= 512 * 1024**2:
        raise ValueError('Invalid Image size (file may be truncated or padded)')
    if min_anchors < 3 or min_records < min_anchors:
        raise ValueError('Insufficient independent export evidence requested')
    if record_size not in (8, 12):
        raise ValueError('Only PREL32 records with or without namespaces are supported')

    def string_at(offset, allow_empty=False):
        if not 0 <= offset < len(image):
            return None
        end = image.find(b'\0', offset, min(offset + 256, len(image)))
        if end < 0:
            return None
        value = image[offset:end]
        if not value and allow_empty:
            return ''
        return value.decode('ascii') if IDENTIFIER.fullmatch(value) else None

    def record_at(offset):
        if offset < 64 or offset % 4 or offset + record_size > len(image):
            return None
        value, name = struct.unpack_from('<ii', image, offset)
        target = offset + value
        if not 64 <= target < image_size:
            return None
        name = string_at(offset + 4 + name)
        namespace = ''
        if record_size == 12:
            relative, = struct.unpack_from('<i', image, offset + 8)
            namespace = string_at(offset + 8 + relative, allow_empty=True)
        if name is None or namespace is None:
            return None
        return dict(name=name, namespace=namespace, value_offset=target)

    # Search only live function names, then require a real relative export
    # record, common page-aligned load base and ordered adjacent records.
    locations = {}
    for match in re.finditer(rb'(?<=\0)[A-Za-z_][A-Za-z_0-9]{0,254}\0', image):
        name = match[0][:-1].decode('ascii')
        if name in live_functions:
            locations[match.start()] = name
    if not locations:
        raise ValueError('Image has no candidate live export names')
    words = array('i')
    words.frombytes(image[:len(image) // 4 * 4])
    if sys.byteorder != 'little':
        words.byteswap()
    anchors = {}
    for index, relative in enumerate(words):
        name = locations.get(index * 4 + relative)
        if name is None:
            continue
        offset = index * 4 - 4
        record = record_at(offset)
        if not record or record['name'] != name:
            continue
        base = live_functions[name] - record['value_offset']
        if base < 0xffff000000000000 or base % 4096:
            continue
        anchors.setdefault(base, {})[offset] = record
    qualified = [(base, records) for base, records in anchors.items()
                 if len({r['name'] for r in records.values()}) >= min_anchors]
    if len(qualified) != 1:
        raise ValueError('No unique Image/live-kernel export mapping')
    base, records = qualified[0]
    exports, tables = {}, []
    seen = set()
    for anchor in sorted(records):
        if anchor in seen:
            continue
        first, previous = anchor, records[anchor]
        while True:
            candidate = record_at(first - record_size)
            if not candidate or candidate['name'] >= previous['name']:
                break
            first, previous = first - record_size, candidate
        offset, previous, rows = first, None, []
        while True:
            record = record_at(offset)
            if not record or (previous and record['name'] <= previous):
                break
            if record['name'] in live_functions and live_functions[record['name']] != base + record['value_offset']:
                raise ValueError('Export record disagrees with live function address')
            rows.append((offset, record))
            previous, offset = record['name'], offset + record_size
        if len(rows) < min_records:
            continue
        tables.append(dict(offset=first, records=len(rows)))
        for offset, record in rows:
            if record['name'] in exports:
                raise ValueError('Duplicate export across validated tables')
            exports[record['name']] = record
            seen.add(offset)
    if not exports or not set(records) <= seen:
        raise ValueError('Anchors are not contained in complete ordered export tables')
    return dict(image_sha256=hashlib.sha256(image).hexdigest(),
                image_bytes=len(image), memory_image_bytes=image_size,
                anchor_count=len({r['name'] for r in records.values()}),
                record_size=record_size,
                tables=tables, exports=exports,
                export_license_classes_verified=False,
                stock_module_abi_accepted=False, hardware_accepted=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--image', type=Path, required=True)
    parser.add_argument('--kallsyms', type=Path, required=True)
    parser.add_argument('--module', type=Path)
    parser.add_argument('--readelf', default='readelf')
    parser.add_argument('--record-size', type=int, choices=(8, 12), default=12,
                        help='Explicit PREL32 layout: 8 for pre-namespace kernels, 12 otherwise')
    parser.add_argument('--output', type=Path, help='New private JSON receipt; never overwritten')
    args = parser.parse_args()
    image, symbols = args.image.read_bytes(), args.kallsyms.read_bytes()
    result = inspect_image(image, parse_kallsyms(symbols.decode('ascii')),
                           record_size=args.record_size)
    result['kallsyms_sha256'] = hashlib.sha256(symbols).hexdigest()
    result['reader_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if args.module:
        original = args.module.read_bytes()
        imports = parse_imports(subprocess.check_output(
            [args.readelf, '-Ws', str(args.module)], text=True, timeout=30))
        if original != args.module.read_bytes():
            raise ValueError('Module changed during inspection')
        result['module'] = dict(sha256=hashlib.sha256(original).hexdigest(),
                              imports=sorted(imports),
                              missing_exports=sorted(imports - result['exports'].keys()))
    if args.output:
        descriptor = os.open(args.output, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, 'w') as stream:
            stream.write(json.dumps(result, indent=2, sort_keys=True) + '\n')
    summary = {key: value for key, value in result.items() if key != 'exports'}
    summary['export_count'] = len(result['exports'])
    if 'module' in summary:
        summary['module'] = {key: value for key, value in result['module'].items() if key != 'imports'}
        summary['module']['import_count'] = len(result['module']['imports'])
    print(json.dumps(summary, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
