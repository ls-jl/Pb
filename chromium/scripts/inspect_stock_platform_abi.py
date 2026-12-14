#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Decode selected platform/device fields from two audited stock ARM64 Images.

This is not whole-kernel ABI approval. No device or module is modified.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct

KNOWN_IMAGES = {
    'ec6bb49633f8041467bebd949231ccd1f7c50d3682b862a1437e2fea94841459',
    'c3901a36375d603a2cfac9cda840a33cbe9904580b7d4e6242bc63b9da0a9e1b',
}


def analyze_layout(image, offsets, *, allowed_images=KNOWN_IMAGES):
    digest = hashlib.sha256(image).hexdigest()
    if digest not in allowed_images:
        raise ValueError('Unreviewed stock Image; do not adjust layouts by guesswork')
    evidence = []

    def word(name, relative):
        at = offsets[name] + relative
        if at < 0 or at + 4 > len(image): raise ValueError('Instruction outside Image')
        value = struct.unpack_from('<I', image, at)[0]
        evidence.append(dict(function=name, relative=relative, image_offset=at, word=f'{value:08x}'))
        return value

    def load(name, relative, rt, rn, byte=False):
        value = word(name, relative)
        opcode = 0x39400000 if byte else 0xf9400000
        if value & 0xffc00000 != opcode or value & 31 != rt or (value >> 5) & 31 != rn:
            raise ValueError('Unexpected load/register dataflow: ' + name)
        return ((value >> 10) & 0xfff) * (1 if byte else 8)

    def immediate(name, relative, rd, rn, subtract=False):
        value = word(name, relative)
        opcode = 0xd1000000 if subtract else 0x91000000
        if value & 0xffc00000 != opcode or value & 31 != rd or (value >> 5) & 31 != rn:
            raise ValueError('Unexpected immediate/register dataflow: ' + name)
        return (value >> 10) & 0xfff

    dev = immediate('platform_match', 12, 23, 0, True)
    platform_size = immediate('platform_device_alloc', 28, 0, 0) - 1
    alloc_dev = immediate('platform_device_alloc', 68, 0, 19)
    if alloc_dev != dev: raise ValueError('Platform container offsets disagree')
    stride = word('platform_get_resource', 36)
    if stride & 0xffe00000 != 0x8b000000 or (stride & 31, (stride >> 5) & 31, (stride >> 16) & 31) != (0, 3, 4):
        raise ValueError('Unexpected resource stride operation')
    layout = {
        'device.sizeof': immediate('platform_device_alloc', 136, 0, 19) - dev,
        'platform_device.sizeof': platform_size,
        'platform_device.dev': dev,
        'platform_device.driver_override': load('platform_match', 32, 0, 23),
        'device.bus': load('dev_bus_name', 0, 1, 0),
        'device.driver': load('dev_driver_string', 0, 1, 0),
        'device.mutex': immediate('__device_driver_lock', 40, 0, 19),
        'device.of_node': load('device_match_of_node', 0, 0, 0),
        'device.dma_mask': load('platform_device_alloc', 120, 0, 19) - dev,
        'device.coherent_dma_mask': load('platform_device_alloc', 104, 0, 19) - dev,
        'kobject.sizeof': load('device_driver_attach', 24, 1, 1),
        'kobject.kref': immediate('kobject_get', 20, 0, 0),
        'resource.sizeof': 1 << ((stride >> 10) & 63),
        # Native stride/flags corroborate this fixed ARM64 resource prefix.
        'resource.start': 0, 'resource.end': 8,
        'resource.flags': load('platform_get_resource', 40, 3, 0),
    }
    flags = load('kobject_uevent_env', 1432, 0, 20, True)
    branch = word('kobject_uevent_env', 1436)
    bit = ((branch >> 19) & 31) | ((branch >> 26) & 32)
    if branch & 0x7f000000 != 0x37000000 or branch & 31 or bit != 4:
        raise ValueError('Unexpected uevent suppression test')
    if flags != layout['kobject.kref'] + 4 or flags + 4 != layout['kobject.sizeof']:
        raise ValueError('Unsupported kobject debug/release layout')
    return dict(kind='stock-platform-abi-witness-v1', image_sha256=digest,
                critical_layout=layout, uevent=dict(byte_offset=flags, mask=1 << bit),
                code_checks=evidence, full_kernel_abi_accepted=False,
                analyzer_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())


def validate_platform_abi(module, witness, exports):
    if (witness.get('kind') != 'stock-platform-abi-witness-v1' or
            witness.get('image_sha256') not in KNOWN_IMAGES or
            witness['image_sha256'] != exports.get('image_sha256') or
            witness.get('critical_layout') != module.get('platform_layout') or
            witness.get('analyzer_sha256') != hashlib.sha256(Path(__file__).read_bytes()).hexdigest() or
            witness.get('uevent') != {'byte_offset': 60, 'mask': 16} or
            not isinstance(witness.get('code_checks'), list) or len(witness['code_checks']) < 16 or
            not re.fullmatch(r'[0-9a-f]{64}', witness.get('stock_boot_sha256', '')) or
            not witness.get('kernel_version', '').startswith('Linux version 5.10.160 ')):
        raise ValueError('Missing, stale or incompatible selected-field stock ABI witness')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('image', 'kallsyms', 'kernel-exports', 'stock-boot', 'identity', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    args = parser.parse_args()
    from inspect_stock_kernel_exports import parse_kallsyms
    symbols = parse_kallsyms(args.kallsyms.read_text())
    exports = json.loads(args.kernel_exports.read_text())
    bases = {symbols[name] - record['value_offset'] for name, record in exports['exports'].items() if name in symbols}
    if len(bases) != 1 or sum(name in symbols for name in exports['exports']) < 16:
        raise ValueError('Stock export/live function mapping is inconsistent')
    base = bases.pop()
    image = args.image.read_bytes()
    if hashlib.sha256(image).hexdigest() != exports['image_sha256']:
        raise ValueError('Image does not match stock export extraction')
    report = analyze_layout(image, {name: address-base for name, address in symbols.items()})
    identity = args.identity.read_text().splitlines()
    if len(identity) < 3 or identity[:2] != ['aarch64', '5.10.160']:
        raise ValueError('Invalid stock identity record')
    report.update(stock_boot_sha256=hashlib.sha256(args.stock_boot.read_bytes()).hexdigest(),
                  kernel_version=identity[2], kallsyms_sha256=hashlib.sha256(args.kallsyms.read_bytes()).hexdigest())
    with args.output.open('x') as stream:
        args.output.chmod(0o600)
        json.dump(report, stream, indent=2)
    print(json.dumps(dict(output=str(args.output), image_sha256=report['image_sha256'],
                         critical_layout=report['critical_layout'], full_kernel_abi_accepted=False), indent=2))


if __name__ == '__main__':
    main()
