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
"""Bind native ownership payloads; stock modules remain measured development inputs.

The sealed normal cohort maps exactly 84 receipt keys to verified kit files and
hash-identical current project sources. Its pinned project hash identifies
provenance, not a directory to access or a configurable build root.
All other receipt inputs remain live, at their original paths.

New builds use the checkout-local chromium/scripts controllers. Exporting their
new receipts creates a new source manifest/archive even if KO bytes reproduce.
Admission needs reviewed source/module/receipt pins; hardware qualification is
separate. Never rebase old receipts. Historical diagnostic mapping is deliberately
unsupported. The independent-root cohort reproduced all existing module hashes.
"""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import sys

PROJECT = Path(__file__).resolve().parents[1]
PROTOCOL = 'native-v1'
STOCK_POLICY = 'stock-owned-development-v1'
DIAGNOSTIC_POLICY = 'stock-owned-diagnostic-fault-v1'
SOURCES = ('chromium/runtime/pen-gpu-owner.cc', 'chromium/runtime/pen-gpu-owner-state.h',
           'chromium/runtime/pen-gpu-stock-profile.h', 'chromium/runtime/pen-system-heap-profile.h',
           'chromium/runtime/pen-system-heap419-profile.h', 'chromium/runtime/pen-kernel-419-features.inc',
           'chromium/runtime/pen-mali-profile.h', 'chromium/shared/pen-drm-device.h',
           'chromium/runtime/pen-firmware-mali.h', 'chromium/runtime/pen-kernel-admission.h',
           'chromium/runtime/pen-kernel-features.h', 'chromium/runtime/pen-kernel-sync-features.inc',
           'chromium/shared/pen-gpu-diagnostics.h')
SOURCE_MANIFEST = 'share/licenses/pen-gpu-kernel/SOURCE-MANIFEST.json'
OWNER_BUILD = 'share/licenses/pen-gpu-kernel/OWNER-BUILD.json'
# One sealed qualification artifact, not a generic diagnostic-owner allowlist.
DIAGNOSTIC_OWNER_MANIFEST_SHA = '953790d3876e46b84cf4483f515f6a8908d0acc2ac4fe8e3017374357e99b97a'
DIAGNOSTIC_OWNER_BINARY_SHA = '3879820347f18f40b752fa4d1e7088cde6bf4a4780863aed60adbf9c65c0ccb0'
DIAGNOSTIC_BUILD_GLUE_SHA = '6b56393eb2f76e78648ba3cc6336a32d10cb41e044a72876952f6b5a2e914504'

# Exact project inputs in the normal source kit's sealed Pb-root link receipt
# (130e076282297d08c91e67c36acbba57d18c8da3a03fcd96f9d3c982f84d04a5).
# These are dictionary keys, never a prefix-replacement rule or a relocation API.
# Keep the retired project identifier in receipt data, not as a source dependency.
STOCK_SOURCE_PROJECT_SHA = '284eb74a9e789fb867e056a1daf8da65c7ff43e5f9bca394888617d4fa26cf89'
STOCK_SOURCE_FILES = (
    'chromium/driver-module/Kbuild',
    'chromium/driver-overlays/pen_mali_context.c',
    'chromium/driver-overlays/pen_mali_context.h',
    'chromium/driver-overlays/pen_mali_context_drain.c',
    'chromium/driver-overlays/pen_mali_context_drain.h',
    'chromium/driver-overlays/pen_mali_counter.c',
    'chromium/driver-overlays/pen_mali_counter.h',
    'chromium/driver-overlays/pen_mali_fence.c',
    'chromium/driver-overlays/pen_mali_fence.h',
    'chromium/driver-overlays/pen_mali_fence_release.S',
    'chromium/driver-overlays/pen_mali_instrumentation.c',
    'chromium/driver-overlays/pen_mali_instrumentation.h',
    'chromium/driver-overlays/pen_mali_pm.c',
    'chromium/driver-overlays/pen_mali_pm.h',
    'chromium/driver-overlays/pen_mali_pm_drain.c',
    'chromium/driver-overlays/pen_mali_pm_drain.h',
    'chromium/driver-overlays/pen_mali_privileged.c',
    'chromium/driver-overlays/pen_mali_privileged.h',
    'chromium/driver-overlays/pen_mali_resources.c',
    'chromium/driver-overlays/pen_mali_resources.h',
    'chromium/driver-patches/0001-g17-balance-opp-helper-reference.patch',
    'chromium/driver-patches/0002-g17-unwind-platform-power-on-failures.patch',
    'chromium/driver-patches/0003-g17-own-opp-regulator-enables.patch',
    'chromium/driver-patches/0004-g17-unwind-prepared-clock-references.patch',
    'chromium/driver-patches/0005-g17-drain-platform-power-before-detach.patch',
    'chromium/driver-patches/0006-g17-track-runtime-pm-and-drain-suspend-work.patch',
    'chromium/driver-patches/0007-g17-drain-and-unregister-per-device-monitor.patch',
    'chromium/driver-patches/0008-g17-account-platform-regulator-enables.patch',
    'chromium/driver-patches/0009-g17-retain-failed-platform-regulator-returns.patch',
    'chromium/driver-patches/0010-g17-retain-opp-rollback-outside-kbdev.patch',
    'chromium/driver-patches/0012-g17-guard-stock-platform-handoff.patch',
    'chromium/driver-patches/0013-g17-prepare-owned-power-before-platform-register.patch',
    'chromium/driver-patches/0014-g17-hold-nonce-binding-through-owned-teardown.patch',
    'chromium/driver-patches/0015-g17-route-runtime-pm-through-owned-domain.patch',
    'chromium/driver-patches/0016-g17-borrow-only-observer-clock-references.patch',
    'chromium/driver-patches/0017-g17-use-owned-thermal-subscription.patch',
    'chromium/driver-patches/0018-g17-guard-register-access-after-power-failure.patch',
    'chromium/driver-patches/0019-g17-check-job-pm-reference-acquisition.patch',
    'chromium/driver-patches/0020-g17-retire-jobs-only-after-successful-reset.patch',
    'chromium/driver-patches/0021-g17-separate-reset-result-from-retirement-wait.patch',
    'chromium/driver-patches/0022-g17-quiesce-failed-runtime-before-draining.patch',
    'chromium/driver-patches/0023-g17-retire-quiesced-rings-and-wait-for-context-drain.patch',
    'chromium/driver-patches/0024-g17-cancel-live-contexts-and-gate-failed-submission.patch',
    'chromium/driver-patches/0025-g17-balance-context-close-after-fatal-quiescence.patch',
    'chromium/driver-patches/0026-g17-bound-reset-counter-disable-and-drain-after-off.patch',
    'chromium/driver-patches/0027-g17-retain-counter-dma-until-disable-ack.patch',
    'chromium/driver-patches/0028-g17-return-failed-counter-disable-without-restarting.patch',
    'chromium/driver-patches/0029-g17-pin-exported-fences-through-rcu-release.patch',
    'chromium/driver-patches/0030-g17-track-contexts-through-job-and-close-retirement.patch',
    'chromium/driver-patches/0031-g17-own-privileged-context-retirement.patch',
    'chromium/driver-patches/0032-g17-stop-sampling-adaptors-after-fatal-counter-drain.patch',
    'chromium/driver-patches/0033-g17-propagate-fatal-pm-errors-and-join-workers.patch',
    'chromium/driver-patches/0034-g17-publish-initialized-devfreq-work-and-honor-resume-errors.patch',
    'chromium/driver-patches/0035-g17-detach-devfreq-through-independent-profile-owner.patch',
    'chromium/driver-patches/0036-g17-seal-devfreq-work-and-return-owned-suspend.patch',
    'chromium/driver-patches/0037-g17-serialize-devfreq-init-term-and-fatal-drain.patch',
    'chromium/driver-patches/0038-g17-return-reset-references-after-complete-fatal-drain.patch',
    'chromium/kernel-compat/Makefile',
    'chromium/kernel-compat/pen_gpu_bootstrap.c',
    'chromium/kernel-compat/pen_gpu_devfreq.c',
    'chromium/kernel-compat/pen_gpu_devfreq.h',
    'chromium/kernel-compat/pen_gpu_devfreq_release.S',
    'chromium/kernel-compat/pen_gpu_domain.c',
    'chromium/kernel-compat/pen_gpu_domain.h',
    'chromium/kernel-compat/pen_gpu_opps.c',
    'chromium/kernel-compat/pen_gpu_opps.h',
    'chromium/kernel-compat/pen_gpu_platform.c',
    'chromium/kernel-compat/pen_gpu_platform.h',
    'chromium/kernel-compat/pen_gpu_pmu.c',
    'chromium/kernel-compat/pen_gpu_pmu.h',
    'chromium/kernel-compat/pen_gpu_pmu_probe.c',
    'chromium/kernel-compat/pen_gpu_probe.c',
    'chromium/kernel-compat/pen_gpu_proxy.c',
    'chromium/kernel-compat/pen_gpu_proxy.h',
    'chromium/kernel-compat/pen_gpu_supply.c',
    'chromium/kernel-compat/pen_gpu_supply.h',
    'chromium/kernel-compat/pen_gpu_thermal.c',
    'chromium/kernel-compat/pen_gpu_thermal.h',
    'chromium/scripts/compare_g17_objects.py',
    'chromium/scripts/compile_g17_candidate.py',
    'chromium/scripts/inspect_gpu_module.py',
    'chromium/scripts/link_g17_stock_module.py',
    'chromium/scripts/verify_g17_mmio_object.py',
    'chromium/scripts/verify_g17_retirement.py',
)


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


def source_project_pin():
    rows = re.findall(r'kSourceProjectSha\[\] = "([0-9a-f]{64})";', profile_source().read_text())
    assert len(rows) == 1, 'Missing reviewed stock source project pin'
    return rows[0]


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


def _stock_source_inputs(source, manifest, linked):
    """Resolve only the enumerated inputs after pinned kit/receipt verification."""
    projects = {PurePosixPath(name).parents[2] for name in linked['inputs_sha256']
                if PurePosixPath(name).parts[-3:] == ('chromium', 'driver-module', 'Kbuild')}
    projects = {path for path in projects
                if hashlib.sha256(str(path).encode()).hexdigest() == source_project_pin()}
    assert len(projects) == 1, ('Unknown or missing sealed stock source mapping root; '
                               'new cohorts require rebuild/export and requalification, not receipt rewriting')
    project = projects.pop()
    mapping = {str(project/name): name for name in STOCK_SOURCE_FILES}
    assert len(STOCK_SOURCE_FILES) == len(mapping) == 84, 'Invalid sealed stock source mapping'
    historical = {name for name in linked['inputs_sha256']
                  if PurePosixPath(name).is_relative_to(project)}
    assert historical == set(mapping), 'Unknown or missing sealed stock source mapping'
    result = {}
    for original, relative in mapping.items():
        row = manifest['payload'].get(relative)
        assert row and row['kind'] == 'file' and row['sha256'] == linked['inputs_sha256'][original], \
            'Unbound sealed stock source mapping: '+original
        path = source/relative
        _regular_file(path, source_input=True)
        current = PROJECT/relative
        _regular_file(current, source_input=True)
        assert sha(current) == row['sha256'], 'Stale standalone stock GPU source: '+relative
        result[original] = path
    return result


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
    expected = source_pins(diagnostic=diagnostic)
    assert sha(source/'SOURCE-MANIFEST.json')==expected['manifest_sha256'], 'Unpinned matching source manifest'
    archive = source.parent/'stock-gpu-source.tar.gz'
    assert not archive.is_symlink() and sha(archive)==expected['archive_sha256'], 'Unpinned matching source archive'
    # Verify the pinned source closure before resolving any historical input.
    scripts = str(PROJECT/'chromium/scripts')
    if scripts not in sys.path:sys.path.insert(0,scripts)
    from export_g17_stock_source import verify
    verified = verify(source)
    manifest_data = (source/'SOURCE-MANIFEST.json').read_bytes()
    assert hashlib.sha256(manifest_data).hexdigest()==expected['manifest_sha256'], 'Source manifest changed during verification'
    manifest = json.loads(manifest_data)
    assert manifest.get('target')==target and manifest.get('diagnostic_only',False) is diagnostic, 'Wrong source scope'
    assert manifest['original_receipts']['link']==sha(link/'receipt.json') and manifest['original_receipts']['helper']==sha(helper/'receipt.json'), 'Unpaired source build receipts'
    if diagnostic:
        historical = any(hashlib.sha256(str(parent).encode()).hexdigest() == STOCK_SOURCE_PROJECT_SHA
                         for name in linked['inputs_sha256'] for parent in (Path(name), *Path(name).parents))
        assert not historical, 'Unsupported historical diagnostic stock source cohort: not ported'
        source_inputs = {}
    else:
        source_inputs = _stock_source_inputs(source, manifest, linked)
    assert linked['inputs_sha256'].get(str(helper/'receipt.json')) == sha(helper/'receipt.json'), 'Unpaired stock GPU helpers'
    for name, digest in linked['inputs_sha256'].items():
        assert sha(source_inputs.get(name, name)) == digest, 'Changed stock GPU link input: '+name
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
    assert verified['module_hashes']=={name:row['sha256'] for name,row in modules.items()}, 'Sources describe another GPU cohort'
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
