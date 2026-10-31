"""Negative controls mutate the actual ARM64 queue/resume instructions."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
from elftools.elf.elffile import ELFFile
from elftools.elf.relocation import RelocationSection

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from verify_g17_devfreq_object import verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--control', type=Path, required=True)
    args = parser.parse_args()
    passed = verify(args.candidate)
    original = args.candidate.read_bytes()
    receipt = json.loads(original)
    relative = Path('module/drivers/gpu/arm/bifrost/bifrost_kbase.o')
    source = Path(receipt['output']) / relative
    raw = source.read_bytes()
    try:
        verify(args.control)
    except ValueError as error:
        assert 'explicit devfreq publication' in str(error)
    else:
        raise AssertionError('Parent candidate accepted as devfreq proof')
    failures = {}
    with tempfile.TemporaryDirectory(prefix='pen-devfreq-native-') as tmp:
        root = Path(tmp)
        target = root / relative
        target.parent.mkdir(parents=True)
        local = root / 'receipt.json'
        receipt['output'] = str(root)
        with source.open('rb') as handle:
            elf = ELFFile(handle)
            offsets = {name: elf.get_section(r['section'])['sh_offset'] + r['at']
                       for name, r in passed['regions'].items()}
        for name, region in passed['regions'].items():
            for index in range(len(region['words'])):
                changed = bytearray(raw)
                struct.pack_into('<I', changed, offsets[name] + index * 4, 0xd503201f)
                target.write_bytes(changed)
                receipt['object_sha256'] = hashlib.sha256(changed).hexdigest()
                local.write_text(json.dumps(receipt))
                try:
                    verify(local)
                except ValueError as error:
                    failures[name + ':' + str(index)] = str(error)
                else:
                    raise AssertionError('Native mutation accepted: ' + name + ':' + str(index))
        init = passed['regions']['kbase_devfreq_init']
        with source.open('rb') as handle:
            elf = ELFFile(handle)
            changes = []
            for rels in elf.iter_sections():
                if not isinstance(rels, RelocationSection) or rels['sh_info'] != init['section']:
                    continue
                for index, rel in enumerate(rels.iter_relocations()):
                    if rel['r_offset'] in (init['at'] + 7 * 4, init['at'] + 8 * 4):
                        changes.append((rels['sh_offset'] + index * rels['sh_entsize'] + 16, rel['r_addend']))
        assert len(changes) == 2
        for index, (at, addend) in enumerate(changes):
            changed = bytearray(raw)
            struct.pack_into('<q', changed, at, addend + 4)
            target.write_bytes(changed)
            receipt['object_sha256'] = hashlib.sha256(changed).hexdigest()
            local.write_text(json.dumps(receipt))
            try:
                verify(local)
            except ValueError as error:
                assert 'actual devfreq worker' in str(error)
                failures['wrong-worker-address:' + str(index)] = str(error)
            else:
                raise AssertionError('Wrong worker relocation accepted')
    if args.candidate.read_bytes() != original or source.read_bytes() != raw:
        raise RuntimeError('Native source evidence changed')
    print(json.dumps(dict(candidate=passed, failed_controls=failures,
        parent_candidate_refused=True, mutated_actual_arm64_instructions=True,
        full_control_flow_requires_source_tests=True, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
