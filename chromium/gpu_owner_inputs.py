"""Bind native ownership payloads; stock modules remain measured development inputs."""
import hashlib
import json
from pathlib import Path
import re
import stat
import sys

PROJECT = Path(__file__).resolve().parents[1]
PROTOCOL = 'native-v1'
STOCK_POLICY = 'stock-owned-development-v1'
DIAGNOSTIC_POLICY = 'stock-owned-diagnostic-fault-v1'
SOURCES = ('chromium/runtime/pen-gpu-owner.cc', 'chromium/runtime/pen-gpu-owner-state.h',
           'chromium/runtime/pen-gpu-stock-profile.h', 'chromium/runtime/pen-system-heap-profile.h')
SOURCE_MANIFEST = 'share/licenses/pen-gpu-kernel/SOURCE-MANIFEST.json'
OWNER_BUILD = 'share/licenses/pen-gpu-kernel/OWNER-BUILD.json'
# One sealed qualification artifact, not a generic diagnostic-owner allowlist.
DIAGNOSTIC_OWNER_MANIFEST_SHA = '953790d3876e46b84cf4483f515f6a8908d0acc2ac4fe8e3017374357e99b97a'
DIAGNOSTIC_OWNER_BINARY_SHA = '3879820347f18f40b752fa4d1e7088cde6bf4a4780863aed60adbf9c65c0ccb0'
DIAGNOSTIC_BUILD_GLUE_SHA = '6b56393eb2f76e78648ba3cc6336a32d10cb41e044a72876952f6b5a2e914504'


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def profile_source(diagnostic=False):
    assert type(diagnostic) is bool, 'Explicit boolean profile selection required'
    return PROJECT/('chromium/runtime/pen-gpu-diagnostic-profile.h' if diagnostic else SOURCES[2])


def pins(*, diagnostic=False):
    source = profile_source(diagnostic).read_text()
    rows = re.findall(r'\{"(pen_gpu_power|pen_gpu_platform|bifrost_kbase)","([0-9a-f]{64})",\s*"([0-9a-f]{64})"\}', source)
    assert len(rows) == 3 and len({row[0] for row in rows}) == 3, 'Invalid native GPU module pins'
    return {name+'.ko': {'sha256': digest, 'note_sha256': note} for name, digest, note in rows}


def source_pins(*, diagnostic=False):
    source = profile_source(diagnostic).read_text()
    def field(name):
        rows = re.findall(r'kSource'+name+r'Sha\[\] = "([0-9a-f]{64})";',source)
        assert len(rows)==1, 'Invalid native GPU source pin'
        return rows[0]
    return dict(manifest_sha256=field('Manifest'),archive_sha256=field('Archive'))


def verify_source_binding(root, metadata):
    _verify_source_binding(root, metadata, diagnostic=False)


def _regular_file(path, *, private_build_receipt=False, source_input=False):
    path = Path(path)
    assert path.resolve(strict=True) == path.absolute(), 'Linked GPU payload: '+str(path)
    info = path.lstat()
    assert stat.S_ISREG(info.st_mode), 'Non-regular GPU payload: '+str(path)
    unsafe = info.st_mode & 0o022
    if private_build_receipt and unsafe == 0o020:
        # The sealed builder emitted 0664 inside its private 0700 directory.
        # This exception never applies to a packaged receipt or executable.
        parent = path.parent.lstat()
        unsafe = not (stat.S_ISDIR(parent.st_mode) and not parent.st_mode & 0o077 and parent.st_uid == info.st_uid)
    # Editable repository inputs are hash-bound below, not packaged payloads.
    assert source_input or not unsafe, 'Writable GPU payload: '+str(path)
    return info


def _verify_source_binding(root, metadata, *, diagnostic):
    assert metadata == dict(source_pins(diagnostic=diagnostic),path=SOURCE_MANIFEST), 'Stock GPU source metadata mismatch'
    path = Path(root)/SOURCE_MANIFEST
    _regular_file(path)
    data = path.read_bytes()
    assert hashlib.sha256(data).hexdigest()==metadata['manifest_sha256'], 'Stock GPU source manifest mismatch'
    manifest = json.loads(data)
    assert manifest.get('target')==('g17-reset-fault' if diagnostic else 'g17-reset-refs') and manifest.get('module_hashes') == {
        name:row['sha256'] for name,row in pins(diagnostic=diagnostic).items()}, 'Stock GPU source cohort mismatch'
    assert manifest.get('diagnostic_only') is diagnostic, 'Stock GPU source diagnostic scope mismatch'
    if diagnostic:
        assert manifest.get('kind')=='stock-gpu-diagnostic-source-kit-v3' and manifest.get('runtime_module_binding')=='unpackaged-modules', 'Immutable diagnostic source designation changed'


def _diagnostic_stock(stock):
    assert type(stock) is dict and stock.get('kind') == DIAGNOSTIC_POLICY, 'Invalid diagnostic GPU ownership policy'
    expected = pins(diagnostic=True)
    assert type(stock.get('modules')) is dict and set(stock['modules']) == set(expected), 'Diagnostic GPU module inventory mismatch'
    for name, pin in expected.items():
        assert type(stock['modules'][name]) is dict and all(stock['modules'][name].get(key) == value for key, value in pin.items()), 'Diagnostic GPU metadata pin mismatch'
    assert stock.get('source_delivery') == dict(source_pins(diagnostic=True),path=SOURCE_MANIFEST), 'Diagnostic GPU source metadata mismatch'
    assert stock.get('hardware_fault_paths_accepted') is False and stock.get('public_release_accepted') is False, 'Diagnostic GPU qualification gates misrepresented'
    return expected


def _sealed_diagnostic_owner(worker, receipt, stock_inputs, *, private_build_receipt=False):
    """Qualify old build provenance and current compiled inputs, not a rebuild.

    OWNER-BUILD.json remains the byte-exact historical receipt. Its Python glue
    hash is sealed provenance, not a claim that this assembly verifier is old.
    The parent assembly manifest separately binds the CURRENT verifier source.
    This narrowly permits glue evolution, never changed compiled C/headers or
    builder/compiler provenance. A future owner needs explicit requalification.
    """
    _diagnostic_stock(stock_inputs)
    assert _regular_file(worker).st_mode & 0o111, 'Diagnostic owner is not executable'
    binary = Path(worker).read_bytes()
    assert hashlib.sha256(binary).hexdigest() == DIAGNOSTIC_OWNER_BINARY_SHA, 'Unsealed diagnostic owner binary'
    assert binary[:6] == b'\x7fELF\x02\x01' and int.from_bytes(binary[16:18], 'little') == 3 and int.from_bytes(binary[18:20], 'little') == 183, 'Invalid diagnostic owner ELF'
    _regular_file(receipt, private_build_receipt=private_build_receipt)
    data = Path(receipt).read_bytes()
    assert hashlib.sha256(data).hexdigest() == DIAGNOSTIC_OWNER_MANIFEST_SHA, 'Unsealed diagnostic owner build receipt'
    record = json.loads(data)
    assert record['kind'] == 'native-gpu-owner-build-v1' and record['outcome'] == 'built' and record['sources_unchanged'] is True, 'Incomplete diagnostic owner build'
    assert record['profile'] == DIAGNOSTIC_POLICY and record['outputs'] == {'pen-gpu-owner':DIAGNOSTIC_OWNER_BINARY_SHA}, 'Wrong diagnostic owner build profile'
    _diagnostic_stock(record['stock_inputs'])
    assert all(record[key] is False for key in ('hardware_accepted','supervisor_integration_accepted','public_release_accepted')), 'Sealed diagnostic owner is not acceptance'
    command, compiler = record['command'], record['compiler']
    assert command.count('-DPEN_GPU_DIAGNOSTIC_OWNER=1') == 1 and command[0] == compiler['path'] and command[-2:] == ['-o',record['output']+'/pen-gpu-owner'], 'Diagnostic owner compiler provenance mismatch'
    _regular_file(Path(compiler['path']))
    assert sha(compiler['path']) == compiler['sha256'] and compiler['version'], 'Diagnostic owner compiler changed'
    assert record['sources']['chromium/gpu_owner_inputs.py'] == DIAGNOSTIC_BUILD_GLUE_SHA, 'Unknown historical build glue'
    for name, digest in record['sources'].items():
        if name == 'chromium/gpu_owner_inputs.py':
            continue
        path = PROJECT/name
        _regular_file(path,source_input=True)
        assert sha(path) == digest, 'Diagnostic owner compiled source/build provenance changed: '+name
    return dict(path=OWNER_BUILD, manifest_sha256=DIAGNOSTIC_OWNER_MANIFEST_SHA,binary_sha256=DIAGNOSTIC_OWNER_BINARY_SHA)


def diagnostic_owner_candidate(directory, stock_inputs):
    """Return only the descriptor for the original sealed receipt and owner ELF.

    Assembly must copy build-manifest.json verbatim to OWNER_BUILD (mode 0644)
    and pen-gpu-owner to libexec/pen-gpu-owner (mode 0755). Build input paths in
    the sealed receipt remain historical; assembly may use other independently
    verified artifact paths for exactly the same diagnostic cohort/source pins.
    """
    directory = Path(directory).absolute()
    assert directory.resolve(strict=True) == directory, 'Linked diagnostic owner directory'
    info = directory.lstat()
    assert stat.S_ISDIR(info.st_mode) and not info.st_mode & 0o022, 'Unsafe diagnostic owner directory'
    return _sealed_diagnostic_owner(directory/'pen-gpu-owner',directory/'build-manifest.json',stock_inputs,private_build_receipt=True)


def verify_diagnostic_runtime(root, manifest):
    """Explicit diagnostic admission only; never called by normal admission."""
    root = Path(root)
    from system_heap_inputs import verify_runtime as verify_heap
    verify_heap(root,manifest)
    assert manifest.get('engine') == 'pen_browser' and manifest.get('distribution_variant') == 'gpu-private' and manifest.get('gpu_owner_protocol') == PROTOCOL, 'Invalid diagnostic native GPU owner protocol'
    assert manifest.get('gpu_kernel_policy') == DIAGNOSTIC_POLICY, 'Invalid diagnostic GPU kernel policy'
    for name, expected in (('gpu-owner-protocol',PROTOCOL),('gpu-kernel-policy',DIAGNOSTIC_POLICY)):
        path = root/name
        _regular_file(path)
        assert path.read_text() == expected+'\n', 'Diagnostic native GPU marker mismatch'
    for name in ('runtime/gpu-session.sh','runtime/gpu-runtime.sh'):
        assert not (root/name).exists() and not (root/name).is_symlink(), 'Shell GPU owner in diagnostic runtime'
    stock = manifest.get('stock_gpu_inputs')
    expected = _diagnostic_stock(stock)
    for name, pin in expected.items():
        path = root/'gpu/modules/5.10.160'/name
        _regular_file(path)
        assert sha(path) == pin['sha256'], 'Diagnostic GPU runtime module mismatch'
    actual = {path.relative_to(root).as_posix() for path in root.rglob('*.ko')}
    assert actual == {'gpu/modules/5.10.160/'+name for name in expected}, 'Unexpected diagnostic GPU module'
    _verify_source_binding(root,stock.get('source_delivery'),diagnostic=True)
    descriptor = dict(path=OWNER_BUILD,manifest_sha256=DIAGNOSTIC_OWNER_MANIFEST_SHA,binary_sha256=DIAGNOSTIC_OWNER_BINARY_SHA)
    assert manifest.get('diagnostic_gpu_owner') == descriptor, 'Diagnostic GPU owner descriptor mismatch'
    assert _sealed_diagnostic_owner(root/'libexec/pen-gpu-owner',root/OWNER_BUILD,stock) == descriptor


def candidate(link, helper, source=None, *, diagnostic=False):
    """Validate exact built inputs, not an ABI/publication claim from filenames."""
    profile_source(diagnostic)
    assert source is not None, 'Stock GPU needs a matching source kit'
    source = Path(source).resolve(strict=True)
    link, helper = Path(link).resolve(strict=True), Path(helper).resolve(strict=True)
    linked = json.loads((link/'receipt.json').read_text())
    helpers = json.loads((helper/'receipt.json').read_text())
    assert linked['kind'] == 'stock-target-reference-linked-mali' and linked['outcome'] == 'linked-stock-target-candidate', 'Incomplete stock Mali link'
    target='g17-reset-fault' if diagnostic else 'g17-reset-refs'
    assert linked.get('native_target')==target and helpers['inputs'].get('devfreq_helper') is True, 'Wrong reset-retired GPU cohort'
    assert linked.get('diagnostic_only',False) is diagnostic, 'Diagnostic ownership scope mismatch'
    assert linked['inputs_sha256'].get(str(helper/'receipt.json')) == sha(helper/'receipt.json'), 'Unpaired stock GPU helpers'
    for name, digest in linked['inputs_sha256'].items():
        assert sha(name) == digest, 'Changed stock GPU link input: '+name
    from elftools.elf.elffile import ELFFile
    modules = {}
    for name, pin in pins(diagnostic=diagnostic).items():
        path = link/'module'/name if name == 'bifrost_kbase.ko' else helper/'module/pen-gpu-supply'/name
        assert not path.is_symlink() and path.is_file() and sha(path) == pin['sha256'], 'Unpinned stock module: '+name
        if name != 'bifrost_kbase.ko':
            assert helpers['modules'][name]['sha256'] == pin['sha256'], 'Changed helper receipt'
        with path.open('rb') as stream:
            elf = ELFFile(stream)
            assert elf['e_machine'] == 'EM_AARCH64' and elf['e_type'] == 'ET_REL', 'Invalid GPU module architecture'
            note = elf.get_section_by_name('.note.gnu.build-id')
            assert note and hashlib.sha256(note.data()).hexdigest() == pin['note_sha256'], 'Changed module identity note'
            metadata = elf.get_section_by_name('.modinfo').data().split(b'\0')
            assert any(value in metadata for value in (b'license=GPL', b'license=GPL v2')) and b'vermagic=5.10.160 SMP mod_unload aarch64' in metadata, 'Invalid stock module metadata'
        modules[name] = dict(path=str(path), **pin)
    expected = source_pins(diagnostic=diagnostic)
    assert sha(source/'SOURCE-MANIFEST.json')==expected['manifest_sha256'], 'Unpinned matching source manifest'
    archive = source.parent/'stock-gpu-source.tar.gz'
    assert not archive.is_symlink() and sha(archive)==expected['archive_sha256'], 'Unpinned matching source archive'
    # Validate preferred source bytes and the fixed upstream snapshot, not just a receipt flag.
    scripts = str(PROJECT/'chromium/scripts')
    if scripts not in sys.path:sys.path.insert(0,scripts)
    from export_g17_stock_source import verify
    verified = verify(source)
    manifest = json.loads((source/'SOURCE-MANIFEST.json').read_text())
    assert manifest.get('target')==target and manifest.get('diagnostic_only',False) is diagnostic, 'Wrong source scope'
    assert verified['module_hashes']=={name:row['sha256'] for name,row in modules.items()}, 'Sources describe another GPU cohort'
    assert manifest['original_receipts']['link']==sha(link/'receipt.json') and manifest['original_receipts']['helper']==sha(helper/'receipt.json'), 'Unpaired source build receipts'
    return dict(kind=DIAGNOSTIC_POLICY if diagnostic else STOCK_POLICY, modules=modules,
                source_delivery=dict(expected,path=SOURCE_MANIFEST),source_root=str(source),
                receipts={str(link/'receipt.json'): sha(link/'receipt.json'),
                          str(helper/'receipt.json'): sha(helper/'receipt.json')},
                hardware_fault_paths_accepted=False, public_release_accepted=False)


def verify_runtime(root, manifest):
    root = Path(root)
    from system_heap_inputs import verify_runtime as verify_heap
    extra_modules=verify_heap(root,manifest)
    assert 'diagnostic_gpu_owner' not in manifest and manifest.get('gpu_kernel_policy') != DIAGNOSTIC_POLICY and not (root/OWNER_BUILD).exists() and not (root/OWNER_BUILD).is_symlink(), 'Diagnostic GPU owner cannot enter normal admission'
    protocol = manifest.get('gpu_owner_protocol')
    marker, worker = root/'gpu-owner-protocol', root/'libexec/pen-gpu-owner'
    if protocol is None:
        assert not marker.exists() and not marker.is_symlink() and not worker.exists() and not worker.is_symlink(), 'Unmarked native GPU owner'
        assert manifest.get('stock_gpu_inputs') is None and not (root/'gpu-kernel-policy').exists() and not (root/'gpu-kernel-policy').is_symlink(), 'Unmarked stock GPU admission'
        return
    assert protocol == PROTOCOL and manifest.get('engine') == 'pen_browser' and manifest.get('distribution_variant') == 'gpu-private', 'Invalid native GPU owner protocol'
    for path in (marker, worker):
        info = path.lstat()
        assert path.resolve(strict=True) == path.absolute() and stat.S_ISREG(info.st_mode) and not info.st_mode & 0o022, 'Unsafe native GPU owner payload'
    assert sha(worker) != DIAGNOSTIC_OWNER_BINARY_SHA and DIAGNOSTIC_POLICY.encode() not in worker.read_bytes(), 'Diagnostic GPU owner binary cannot enter normal admission'
    assert marker.read_text() == PROTOCOL+'\n', 'Native GPU owner marker mismatch'
    assert not (root/'runtime/gpu-session.sh').exists() and not (root/'runtime/gpu-runtime.sh').exists(), 'Shell GPU owner in native runtime'
    policy = manifest.get('gpu_kernel_policy')
    kernel_marker = root/'gpu-kernel-policy'
    stock = manifest.get('stock_gpu_inputs')
    if policy == 'existing-device-only':
        assert stock is None and not kernel_marker.exists() and not kernel_marker.is_symlink(), 'Unexpected stock GPU admission marker'
        return
    assert policy == STOCK_POLICY and type(stock) is dict and stock.get('kind') == STOCK_POLICY, 'Invalid stock GPU ownership policy'
    assert not kernel_marker.is_symlink() and kernel_marker.read_text() == STOCK_POLICY+'\n' and not kernel_marker.stat().st_mode & 0o022, 'Invalid stock GPU admission marker'
    expected = pins()
    assert set(stock['modules']) == set(expected), 'Stock GPU module inventory mismatch'
    assert stock.get('hardware_fault_paths_accepted') is False and stock.get('public_release_accepted') is False, 'Development stock GPU gate misrepresented'
    for name, pin in expected.items():
        assert all(stock['modules'][name].get(key) == value for key, value in pin.items()), 'Stock GPU metadata pin mismatch'
        path = root/'gpu/modules/5.10.160'/name
        info = path.lstat()
        assert stat.S_ISREG(info.st_mode) and not info.st_mode & 0o022 and sha(path) == pin['sha256'], 'Stock GPU runtime module mismatch'
    actual = {path.relative_to(root).as_posix() for path in root.rglob('*.ko')}
    assert actual == {'gpu/modules/5.10.160/'+name for name in expected} | extra_modules, 'Unexpected stock GPU module'
    verify_source_binding(root,stock.get('source_delivery'))
