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
"""Explicit browser-PM diagnostic admission; never a normal-runtime default."""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess

from gpu_owner_inputs import STOCK_POLICY, SOURCE_MANIFEST, pins, source_pins
from sdk_config import SDKConfig

PROJECT = Path(__file__).resolve().parents[1]
PROTOCOL = 'pm-child-v1'
HELPER = 'libexec/pm-device-test'
MARKER = 'browser-pm-protocol'
RECEIPT = 'share/licenses/pen-gpu-kernel/PM-ACTOR-BUILD.json'
DEFINE = '-DPEN_BROWSER_PM_DIAGNOSTIC=1'
SOURCES = tuple('chromium/tests/'+name for name in (
    'pm_device_test.cc', 'pm_device_transaction.h', 'rtc_alarm_transaction.h',
    'rtc_alarm_linux.h', 'pm_deep_transaction.h', 'gpu_bound_identity.h',
    'pm_browser_binding.h')) + (
    'chromium/runtime/pen-gpu-stock-profile.h', 'chromium/shared/pen-process-stamp.h',
    'chromium/tests/native_gpu_owner_trial.py', 'scripts/verify_elf_abi.mjs')
ADMISSION_SOURCES = ('chromium/browser_pm_inputs.py', 'chromium/assemble_runtime.py',
    'chromium/runtime_policy.py', 'chromium/verify_runtime.py', 'chromium/build_miniapp.py',
    'chromium/gpu_owner_inputs.py', 'chromium/sdk_config.py')
EXPERIMENTS = ('wayland_sync_file', 'wayland_frame_clock', 'rga_output', 'rga_output_inputs',
    'visibility_transfer', 'visibility_transfer_inputs', 'visibility_reader',
    'visibility_reader_inputs', 'visibility_gpu', 'tile_raster_trial',
    'gbm_allocation_trace', 'repaint_window_trial_ms', 'mpp_cpu_output', 'mpp_cpu_cacheable')


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _regular(path, *, mode=None, source=False, private=False):
    path = Path(path)
    assert path.resolve(strict=True) == path.absolute(), 'Browser PM linked input: '+str(path)
    info = path.lstat()
    assert stat.S_ISREG(info.st_mode), 'Browser PM non-regular input: '+str(path)
    unsafe = info.st_mode & 0o022
    if private and unsafe == 0o020:
        # build_pm_actor inherits umask: its 0775 ELF is inside a private 0700 dir.
        parent = path.parent.lstat()
        unsafe = not (stat.S_ISDIR(parent.st_mode) and not parent.st_mode & 0o077
            and parent.st_uid == info.st_uid)
    assert source or not unsafe, 'Browser PM writable payload: '+str(path)
    assert mode is None or stat.S_IMODE(info.st_mode) == mode, 'Browser PM payload mode mismatch: '+str(path)
    return info


def _closure(project, seeds):
    """Track local quoted includes, including the supervisor's embedder -I path."""
    pending = [project/name for name in seeds]
    found = set()
    while pending:
        path = pending.pop()
        name = path.relative_to(project).as_posix()
        if name in found:
            continue
        _regular(path, source=True)
        found.add(name)
        for include in re.findall(r'^\s*#\s*include\s*"([^"\n]+)"', path.read_text(), re.M):
            options = (path.parent/include, project/'chromium/embedder'/include)
            dependency = next((option for option in options if option.exists()), None)
            assert dependency is not None, 'Browser PM missing source include: '+include
            canonical = dependency.resolve(strict=True)
            assert canonical.is_relative_to(project), 'Browser PM external source include'
            # Normalize lexical ../ components, but do not permit symlink aliases.
            assert Path(os.path.abspath(dependency)) == canonical, 'Browser PM linked source include'
            pending.append(canonical)
    return found


def binding_inputs(project=None):
    project = Path(project or PROJECT)
    sources = set(SOURCES) | set(ADMISSION_SOURCES) | _closure(project, (
        'chromium/runtime/pen-supervisor.cc', 'chromium/embedder/pen_exit.cc',
        'chromium/embedder/pen_control.cc'))
    for name in sources:
        _regular(project/name, source=True)
    return {name: sha(project/name) for name in sorted(sources)}


def actor_command(project, output):
    config = SDKConfig()
    return [config.clangxx, '--target=aarch64-buildroot-linux-gnu',
        '--gcc-toolchain='+str(config.gcc),
        '--sysroot='+str(config.sysroot), '-fuse-ld=lld-18',
        '-O2', '-std=c++17', '-Wall', '-Wextra', '-Werror',
        str(Path(project)/SOURCES[0]), '-o', str(output)]


def supervisor_flags(enabled):
    assert type(enabled) is bool, 'Browser PM assembly selection must be explicit'
    return [DEFINE] if enabled else []


def _stock(stock):
    assert type(stock) is dict and stock.get('kind') == STOCK_POLICY, 'Browser PM needs normal stock-owned development inputs'
    expected = pins()
    assert type(stock.get('modules')) is dict and set(stock['modules']) == set(expected), 'Browser PM stock inventory mismatch'
    for name, pin in expected.items():
        assert type(stock['modules'][name]) is dict and all(stock['modules'][name].get(key) == value
            for key, value in pin.items()), 'Browser PM normal stock profile mismatch'
    assert stock.get('source_delivery') == dict(source_pins(), path=SOURCE_MANIFEST), 'Browser PM normal stock source mismatch'
    assert stock.get('hardware_fault_paths_accepted') is False and stock.get('public_release_accepted') is False, 'Browser PM is development only'


def verify_scope(manifest, *, diagnostic_gpu=False):
    assert not diagnostic_gpu and 'diagnostic_gpu_owner' not in manifest, 'Browser PM cannot use diagnostic GPU faults'
    assert manifest.get('kind') == 'private_experimental_runtime' and manifest.get('release_accepted') is False, 'Browser PM is private development only'
    assert manifest.get('engine') == 'pen_browser' and manifest.get('distribution_variant') == 'gpu-private' and \
        manifest.get('platform', {}).get('available') == 'cooperative', 'Browser PM requires cooperative GPU Pen Browser'
    assert manifest.get('gpu_kernel_policy') == STOCK_POLICY and manifest.get('gpu_owner_protocol') == 'native-v1', 'Browser PM requires normal stock ownership'
    assert not any(manifest.get(key) for key in EXPERIMENTS), 'Browser PM must be isolated from rendering experiments'
    _stock(manifest.get('stock_gpu_inputs'))


def verify_assembly(args):
    if args.browser_pm_diagnostic is None:
        return False
    assert args.private and args.variant == 'gpu-private' and args.engine == 'pen_browser' and \
        args.platform == 'cooperative', 'Browser PM requires private cooperative GPU Pen Browser'
    assert all((args.stock_gpu_link, args.stock_gpu_helper, args.stock_gpu_source)), 'Browser PM requires actual stock GPU link/helper/source'
    assert not args.diagnostic_gpu_owner, 'Browser PM cannot use diagnostic GPU faults'
    assert not any((args.wayland_sync_file, args.wayland_frame_clock, args.rga_output,
        args.visibility_copy, args.visibility_reader, args.visibility_gpu, args.cpu_tile_raster_trial,
        args.gbm_allocation_trace, args.repaint_window_trial, args.mpp_cpu_output,
        args.mpp_cpu_cacheable)), 'Browser PM must be isolated from rendering experiments'
    return True


def _environment():
    environment = dict(os.environ)
    for name in ('LD_LIBRARY_PATH', 'LD_PRELOAD', 'LD_AUDIT', 'CPATH', 'C_INCLUDE_PATH',
            'CPLUS_INCLUDE_PATH', 'LIBRARY_PATH'):
        environment.pop(name, None)
    return environment


def _verify_abi(path, project):
    from elftools.elf.elffile import ELFFile
    with path.open('rb') as stream:
        elf = ELFFile(stream)
        section = elf.get_section_by_name('.text')
        assert section is not None and section['sh_size'], 'Browser PM helper has no code'
    subprocess.run(['node', str(project/'scripts/verify_elf_abi.mjs'), str(path)],
        check=True, env=_environment(), timeout=30, capture_output=True)


def _artifact(binary, receipt, stock, project, *, private=False):
    _stock(stock)
    assert _regular(binary, private=private).st_mode & 0o111, 'Browser PM helper is not executable'
    _regular(receipt, private=private)
    raw = receipt.read_bytes()
    record = json.loads(raw)
    assert type(record) is dict and set(record) == {'command', 'inputs', 'sha256', 'compiler',
        'physical_suspend_accepted', 'browser_suspend_accepted'}, 'Browser PM malformed build receipt'
    assert record['physical_suspend_accepted'] is False and record['browser_suspend_accepted'] is False, 'Browser PM receipt is not acceptance'
    compiled = _closure(project, (SOURCES[0],))
    assert compiled == set(SOURCES[:-2]), 'Browser PM source closure changed; rebuild with complete controller inputs'
    expected = {str(project/name): sha(project/name) for name in SOURCES}
    for name in SOURCES:
        _regular(project/name, source=True)
    assert record['inputs'] == expected, 'Browser PM source/header/controller/ABI input mismatch'
    command = record['command']
    assert type(command) is list and len(command) == 13 and type(command[-1]) is str, 'Browser PM malformed compiler command'
    output = Path(command[-1])
    assert output.is_absolute() and output.name == 'pm-device-test' and '..' not in output.parts, 'Browser PM invalid historical output'
    assert command == actor_command(project, output), 'Browser PM actor compiler flags mismatch'
    compiler = record['compiler']
    assert type(compiler) is dict and set(compiler) == {'path', 'sha256', 'version'}, 'Browser PM malformed compiler provenance'
    current = shutil.which(SDKConfig().clangxx)
    assert current and str(Path(current).resolve(strict=True)) == compiler['path'], 'Browser PM current compiler path mismatch'
    compiler_path = Path(compiler['path'])
    _regular(compiler_path)
    assert sha(compiler_path) == compiler['sha256'], 'Browser PM compiler fingerprint changed'
    version = subprocess.check_output([str(compiler_path), '--version'], env=_environment(), text=True, timeout=10)
    assert version and version == compiler['version'], 'Browser PM compiler version changed'
    data = binary.read_bytes()
    digest = hashlib.sha256(data).hexdigest()
    assert digest == record['sha256'], 'Browser PM helper fingerprint mismatch'
    assert len(data) >= 64 and data[:6] == b'\x7fELF\x02\x01' and \
        int.from_bytes(data[16:18], 'little') in (2, 3) and \
        int.from_bytes(data[18:20], 'little') == 183, 'Browser PM invalid AArch64 ELF'
    _verify_abi(binary, project)
    assert sha(binary) == digest and receipt.read_bytes() == raw and sha(compiler_path) == compiler['sha256'], 'Browser PM artifacts changed during verification'
    assert all(sha(path) == value for path, value in expected.items()), 'Browser PM sources changed during verification'
    return dict(protocol=PROTOCOL, path=HELPER, receipt_path=RECEIPT,
        receipt_sha256=hashlib.sha256(raw).hexdigest(), binary_sha256=digest,
        inputs={name: expected[str(project/name)] for name in SOURCES},
        compiler=compiler, command=command)


def candidate(directory, stock_inputs, *, project=None):
    directory = Path(directory).absolute()
    assert directory.resolve(strict=True) == directory and directory.is_dir() and \
        not directory.stat().st_mode & 0o022, 'Browser PM unsafe build directory'
    return _artifact(directory/'pm-device-test', directory/'pm-device-build.json', stock_inputs,
        Path(project or PROJECT), private=True)


def install(directory, root, descriptor):
    """Copy the receipt verbatim; historical absolute paths are provenance."""
    for source, destination, mode, digest in (
            ('pm-device-test', HELPER, 0o755, descriptor['binary_sha256']),
            ('pm-device-build.json', RECEIPT, 0o644, descriptor['receipt_sha256'])):
        target = Path(root)/destination
        target.parent.mkdir(parents=True, exist_ok=True)
        assert not target.exists() and not target.is_symlink(), 'Browser PM existing payload'
        shutil.copyfile(Path(directory)/source, target)
        target.chmod(mode)
        assert sha(target) == digest, 'Browser PM copy fingerprint mismatch'
    marker = Path(root)/MARKER
    assert not marker.exists() and not marker.is_symlink(), 'Browser PM existing marker'
    marker.write_bytes((PROTOCOL+'\n').encode('ascii'))
    marker.chmod(0o644)


def _defines(command):
    return [arg for arg in command if 'PEN_BROWSER_PM_DIAGNOSTIC' in arg]


def verify_runtime(root, manifest, *, diagnostic_gpu=False, project=None):
    root, project = Path(root), Path(project or PROJECT)
    commands = manifest.get('helper_toolchain', {}).get('commands', [])
    launcher = manifest.get('launcher_inputs', {})
    if 'browser_pm_diagnostic' not in manifest:
        assert not any((root/name).exists() or (root/name).is_symlink()
            for name in (HELPER, MARKER, RECEIPT)), 'Browser PM unmarked payload'
        assert 'browser_pm_diagnostic' not in launcher and not any(_defines(command)
            for command in commands), 'Browser PM unmarked launcher/compile define'
        return False
    verify_scope(manifest, diagnostic_gpu=diagnostic_gpu)
    for name, mode in ((HELPER, 0o755), (MARKER, 0o644), (RECEIPT, 0o644)):
        _regular(root/name, mode=mode)
        rows = [row for row in manifest.get('files', []) if row.get('path') == name]
        assert len(rows) == 1 and rows[0].get('sha256') == sha(root/name) and \
            rows[0].get('bytes') == (root/name).stat().st_size, 'Browser PM payload inventory mismatch: '+name
    assert (root/MARKER).read_bytes() == (PROTOCOL+'\n').encode('ascii'), 'Browser PM marker mismatch'
    descriptor = _artifact(root/HELPER, root/RECEIPT, manifest['stock_gpu_inputs'], project)
    assert manifest['browser_pm_diagnostic'] == descriptor and launcher.get('browser_pm_diagnostic') == descriptor, 'Browser PM descriptor/launcher mismatch'
    expected = binding_inputs(project)
    for section in ('helper_inputs', 'launcher_inputs'):
        assert all(manifest.get(section, {}).get(name) == value for name, value in expected.items()), 'Browser PM current helper/launcher source binding mismatch'
    supervisors = [command for command in commands if str(project/'chromium/runtime/pen-supervisor.cc') in command]
    assert len(supervisors) == 1 and _defines(supervisors[0]) == [DEFINE] and \
        sum(len(_defines(command)) for command in commands) == 1, 'Browser PM supervisor compile define mismatch'
    assert manifest.get('launcher') == 'native_supervisor', 'Browser PM requires native supervisor'
    return True


def verify_launch(manifest, *, gpu_mode, diagnostics, timeout, startup_override):
    if 'browser_pm_diagnostic' not in manifest:
        return False
    verify_scope(manifest)
    assert type(manifest['browser_pm_diagnostic']) is dict and manifest['browser_pm_diagnostic'].get('protocol') == PROTOCOL, 'Browser PM missing diagnostic descriptor'
    assert diagnostics is True and gpu_mode in ('auto', 'required'), 'Browser PM requires explicit diagnostics and GPU auto/required'
    assert type(timeout) in (int, float) and math.isfinite(timeout) and 15 <= timeout <= 600, 'Browser PM requires a positive finite 15..600 second deadline'
    assert startup_override == '', 'Browser PM forbids startup override'
    return True
