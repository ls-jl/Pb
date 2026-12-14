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
"""Bind vendor redistribution and independent project GPU helper build evidence."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess


PROJECT = Path(__file__).resolve().parents[1]
HELPER_RECEIPT = 'gpu/mali/helper-build.json'
HELPER_KIND = 'project-gpu-helpers-v1'
TARGET = 'aarch64-buildroot-linux-gnu'
PROFILE = 'g29p1-gles-dev-v1'
PROFILE_MARKER = 'mali-driver-profile'
HELPERS = {
    'libEGL.so.1': 'chromium/gpu/mali-api-wrapper.c',
    'libGLESv2.so.2': 'chromium/gpu/mali-api-wrapper.c',
    'libgbm.so.1': 'chromium/gpu/mali-api-wrapper.c',
    'libpen-mali-gbm-compat.so': 'chromium/gpu/mali-gbm-compat.c',
    'pen-gpu-probe': 'chromium/runtime/pen-gpu-probe.c',
}
SOURCES = set(HELPERS.values()) | {
    'chromium/shared/pen-gpu-diagnostics.h', 'chromium/shared/pen-launch-input.h',
    'scripts/build_gpu_helpers.sh', 'scripts/stage_gpu_runtime.sh',
    'scripts/build-env.sh', 'scripts/fetch_mali_driver.mjs',
    'scripts/verify_mali_runtime.mjs', 'scripts/verify_elf_abi.mjs',
    'chromium/mali_inputs.py', 'chromium/runtime/pen-mali-profile.h', 'LICENSE',
}


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _payload(root, name):
    path = Path(root).absolute() / name
    _require(path.resolve(strict=True) == path and path.is_file(),
             'Linked or non-regular GPU helper payload: ' + str(path))
    return path


def _environment():
    # No unrecorded include/library search paths or implicit Clang config files.
    ignored = {'CPATH', 'C_INCLUDE_PATH', 'CPLUS_INCLUDE_PATH', 'OBJC_INCLUDE_PATH',
               'LIBRARY_PATH', 'COMPILER_PATH', 'GCC_EXEC_PREFIX', 'SDKROOT',
               'LD_PRELOAD', 'LD_LIBRARY_PATH'}
    return {**{key: value for key, value in os.environ.items() if key not in ignored},
            'LC_ALL': 'C'}


def _tool(command):
    path = shutil.which(command)
    _require(path is not None, 'Missing GPU helper tool: ' + command)
    path = Path(path).absolute()
    return dict(path=str(path), resolved_path=str(path.resolve(strict=True)),
                sha256=_digest(path), version=subprocess.check_output(
                    [str(path), '--version'], text=True, stdin=subprocess.DEVNULL,
                    env=_environment(), timeout=30))


def _sources(project=None):
    return {name: _digest(Path(project or PROJECT) / name) for name in sorted(SOURCES)}


def _receipt_bytes(record):
    return (json.dumps(record, indent=2, sort_keys=True) + '\n').encode('utf-8')


def _vendor(driver):
    source = PROJECT / 'licenses/mali/source.json'
    pinned = json.loads(source.read_text())
    _require(pinned.get('profile') == PROFILE, 'Unknown default Mali profile')
    _require(_digest(driver) == pinned['sha256'], 'GPU helper driver differs from vendor pin')
    for name, expected in pinned['notices'].items():
        _require(_digest(PROJECT / 'licenses/mali' / name) == expected,
                 'GPU helper vendor notice changed: ' + name)
    return dict(source_sha256=_digest(source), binary_sha256=pinned['sha256'])


def _commands(configuration, compiler, linker, name, *, project=None):
    root = Path(configuration['build_root'])
    sdk = configuration['sysroot']
    driver = configuration['driver']
    base = [compiler['path'], '--no-default-config', '--target=' + TARGET,
            '--gcc-toolchain=' + configuration['gcc_toolchain'], '--sysroot=' + sdk, '-O2']
    obj = str(root / 'inputs' / (name + '.o'))
    compile_command = [*base, '-fPIC']
    if name == 'pen-gpu-probe':
        compile_command += ['-I' + sdk + '/usr/include/libdrm']
    compile_command += ['-MD', '-MF', str(root / 'inputs' / (name + '.compile.d')),
                        '-MT', 'pen-inputs', '-c', str(Path(project or PROJECT) / HELPERS[name]), '-o', obj]
    link = [*base, '--ld-path=' + linker['path'],
            '-Wl,--threads=1', '-Wl,--dependency-file=' + str(root / 'inputs' / (name + '.link.d'))]
    if name != 'pen-gpu-probe':
        link += ['-shared', '-Wl,-soname,' + name]
    link += [obj]
    if name == 'libpen-mali-gbm-compat.so':
        link += ['-ldl', '-lpthread']
    else:
        link += ['-Wl,--no-as-needed', driver]
    if name == 'pen-gpu-probe':
        link += ['-L' + sdk + '/usr/lib/aarch64-linux-gnu',
                 '-Wl,-rpath-link,' + sdk + '/usr/lib/aarch64-linux-gnu',
                 '-Wl,-rpath-link,' + str(Path(driver).parent), '-ldrm', '-ldl', '-lm']
    return compile_command, [*link, '-o', str(root / name)]


def _dependency_names(text):
    """Clang/LLD Make depfiles: only the first rule, not LLD's phony rules."""
    rule = text.replace('\\\n', ' ').splitlines()[0]
    target, separator, values = rule.partition(':')
    _require(separator and target and values.strip(), 'Missing GPU helper dependency rule')
    names = shlex.split(values)
    _require(all(Path(name).is_absolute() for name in names), 'Relative GPU compiler dependency')
    return set(names)


def _dependencies(text):
    return {name: _digest(name) for name in sorted(_dependency_names(text))}


def _output_path(name):
    return 'libexec/' + name if name == 'pen-gpu-probe' else 'gpu/mali/lib/' + name


def build_helpers(output, compiler, linker, gcc_toolchain, sysroot, driver):
    """The only receipt writer: run all compiles/links into a fresh owned directory."""
    root = Path(output).absolute()
    configuration = dict(build_root=str(root),
        gcc_toolchain=str(Path(gcc_toolchain).resolve(strict=True)),
        sysroot=str(Path(sysroot).resolve(strict=True)), driver=str(Path(driver).resolve(strict=True)))
    record = dict(kind=HELPER_KIND, sources=_sources(), vendor=_vendor(configuration['driver']),
                  compiler=_tool(compiler), linker=_tool(linker), configuration=configuration,
                  commands={}, outputs={})
    root.mkdir(parents=True, exist_ok=False)
    (root / 'inputs').mkdir()
    for name in HELPERS:
        compile_command, link = _commands(configuration, record['compiler'], record['linker'], name)
        subprocess.run(compile_command, check=True, env=_environment(), timeout=60)
        subprocess.run(link, check=True, env=_environment(), timeout=60)
        compile_text = (root / 'inputs' / (name + '.compile.d')).read_text()
        link_text = (root / 'inputs' / (name + '.link.d')).read_text()
        dependencies = _dependencies(compile_text)
        linked = _dependencies(link_text)
        del linked[compile_command[-1]]
        record['commands'][name] = dict(compile=compile_command, link=link,
            compile_depfile=compile_text, link_depfile=link_text,
            compile_inputs=dependencies, link_inputs=linked)
        record['outputs'][_output_path(name)] = _digest(root / name)
    _require(record['sources'] == _sources() and record['vendor'] == _vendor(configuration['driver'])
             and record['compiler'] == _tool(compiler) and record['linker'] == _tool(linker),
             'GPU helper inputs changed during build')
    subprocess.run(['node', str(PROJECT / 'scripts/verify_elf_abi.mjs'), str(root)],
                   check=True, env=_environment(), timeout=60)
    # Never bless pre-existing outputs or repair an older receipt in place.
    receipt = root / 'helper-build.json'
    with receipt.open('xb') as stream:
        stream.write(_receipt_bytes(record))
    verify_helper_build(root)
    return record


def verify_helper_build(directory, *, runtime=False):
    """Read-only current-source admission; no rebuilding or receipt migration."""
    root = Path(directory).absolute()
    receipt = _payload(root, HELPER_RECEIPT if runtime else 'helper-build.json')
    record = json.loads(receipt.read_text())
    _require(receipt.read_bytes() == _receipt_bytes(record), 'Noncanonical GPU helper build receipt')
    _require(set(record) == {'kind', 'sources', 'vendor', 'compiler', 'linker',
                             'configuration', 'commands', 'outputs'} and record['kind'] == HELPER_KIND,
             'Invalid GPU helper build receipt')
    _require(record['sources'] == _sources(), 'Stale GPU helper source; rebuild helpers')
    for key in ('compiler', 'linker'):
        _require(record[key] == _tool(record[key]['path']), 'GPU helper ' + key + ' changed')
    configuration = record['configuration']
    _require(set(configuration) == {'build_root', 'gcc_toolchain', 'sysroot', 'driver'}
             and all(isinstance(value, str) and Path(value).is_absolute()
                     for value in configuration.values()), 'Invalid GPU helper configuration')
    _require(record['vendor'] == _vendor(configuration['driver']), 'Stale GPU helper vendor input')
    _require(set(record['commands']) == set(HELPERS) and
             set(record['outputs']) == {_output_path(name) for name in HELPERS},
             'Incomplete GPU helper build inventory')
    for name, source in HELPERS.items():
        row = record['commands'][name]
        compile_command, link = _commands(configuration, record['compiler'], record['linker'], name)
        _require(set(row) == {'compile', 'link', 'compile_depfile', 'link_depfile',
                             'compile_inputs', 'link_inputs'} and
                 row['compile'] == compile_command and row['link'] == link,
                 'GPU helper compiler command mismatch: ' + name)
        _require(_dependencies(row['compile_depfile']) == row['compile_inputs'],
                 'GPU helper compiler inputs changed: ' + name)
        # Regenerate includes only, never compile/link or touch recorded build outputs.
        actual = subprocess.check_output([*compile_command[:compile_command.index('-MD')], '-M', '-MT', 'pen-inputs',
            str(PROJECT / source)], text=True, env=_environment(), stdin=subprocess.DEVNULL, timeout=30)
        _require(_dependencies(actual) == row['compile_inputs'],
                 'Incomplete GPU helper compiler dependencies: ' + name)
        # The intermediate object is not a redistribution input; its source is bound above.
        link_text = row['link_depfile']
        obj = compile_command[-1]
        linked_names = _dependency_names(link_text)
        _require(obj in linked_names, 'Missing GPU helper link object')
        linked = {path: _digest(path) for path in sorted(linked_names - {obj})}
        _require(linked and linked == row['link_inputs'], 'GPU helper linker inputs changed: ' + name)
        if name != 'libpen-mali-gbm-compat.so':
            _require(linked.get(configuration['driver']) == record['vendor']['binary_sha256'],
                     'GPU helper link omitted pinned driver')
        path = _payload(root, _output_path(name) if runtime else name)
        _require(_digest(path) == record['outputs'][_output_path(name)],
                 'GPU helper output changed: ' + name)
    return record


def collect_vendor_mali_inputs(runtime):
    """Historical vendor-only evidence, never current helper/build admission."""
    result = subprocess.run(
        ['node', str(PROJECT / 'scripts/verify_mali_runtime.mjs'),
         str(Path(runtime).resolve(strict=True)), '--json'],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, check=True,
        env=_environment(), timeout=60)
    return json.loads(result.stdout)


def collect_mali_inputs(runtime):
    """Current admission: vendor authorization plus mandatory real helper evidence."""
    report = collect_vendor_mali_inputs(runtime)
    report['helper_build'] = verify_helper_build(runtime, runtime=True)
    for name, digest in report['helper_build']['outputs'].items():
        _require(name not in report['files'] or report['files'][name] == digest,
                 'GPU helper/vendor payload mismatch: ' + name)
        report['files'][name] = digest
    report['files'][HELPER_RECEIPT] = _digest(_payload(runtime, HELPER_RECEIPT))
    return report


def verify_mali_inputs(runtime, claimed, packaged, *, current=False):
    """Inspect sealed legacy reports by default; new packaging must set current=True.

    New build/stage admission uses collect_mali_inputs directly, which has no
    vendor-only fallback. Neither path creates or upgrades historical receipts.
    """
    if not packaged:
        if claimed is not None:
            raise ValueError('CPU runtime must not claim packaged Mali license inputs')
        return
    _require(isinstance(claimed, dict), 'Invalid Mali redistribution inputs')
    if current or 'helper_build' in claimed:
        actual = collect_mali_inputs(runtime)
    else:
        receipt = Path(runtime) / HELPER_RECEIPT
        _require(not receipt.exists() and not receipt.is_symlink(),
                 'Historical vendor-only claim cannot omit an existing GPU helper receipt')
        actual = collect_vendor_mali_inputs(runtime)
    if claimed != actual:
        raise ValueError('Mali redistribution inputs differ from the actual licensed payload')


def verify_current_helper_manifest(manifest, *, project=None):
    """Current package admission from sealed metadata, without reading runtime files.

    Actual compiler/header/link-input/output bytes are verified at build/stage
    admission. This binds that evidence to current project source and the final
    manifest inventory; the ordinary runtime verifier still checks payload bytes.
    Historical read-only callers must not use this current-source gate.
    """
    from system_heap_inputs import verify_manifest as verify_heap
    verify_heap(manifest,project)
    if manifest.get('mali_driver_experiment') is not None:
        from mali_experiment import verify_manifest
        return verify_manifest(manifest,project)
    _require(not any(row.get('path') in ('mali-driver-experiment','gpu/mali/experiment-build.json')
                     for row in manifest.get('files', [])), 'Unmarked experimental Mali payload')
    if manifest.get('distribution_variant') == 'cpu-clean':
        _require(manifest.get('gpu_stage_inputs') is None and manifest.get('mali_redistribution') is None
                 and manifest.get('launcher_inputs', {}).get('gpu_stage_inputs') is None
                 and manifest.get('mali_driver_profile') is None
                 and manifest.get('launcher_inputs', {}).get('mali_driver_profile') is None
                 and not any(row.get('path') == PROFILE_MARKER for row in manifest.get('files', [])),
                 'CPU manifest must not claim GPU helper inputs')
        return None
    _require(manifest.get('distribution_variant') == 'gpu-private', 'Unknown GPU distribution variant')
    report = manifest.get('mali_redistribution')
    _require(isinstance(report, dict) and isinstance(report.get('helper_build'), dict),
             'Current GPU package requires helper_build; rebuild helpers and reassemble')
    _require(manifest.get('gpu_stage_inputs') == report and
             manifest.get('launcher_inputs', {}).get('gpu_stage_inputs') == report,
             'GPU helper stage/launcher/redistribution binding mismatch')
    project = Path(project or PROJECT)
    pinned_path = project / 'licenses/mali/source.json'
    pinned = json.loads(pinned_path.read_text())
    _require(pinned.get('profile') == PROFILE and manifest.get('mali_driver_profile') == PROFILE
             and manifest.get('launcher_inputs', {}).get('mali_driver_profile') == PROFILE,
             'Current GPU package must use the default g29 development profile')
    _require(report.get('kind') == 'mali-userspace-redistribution-inputs-v1' and
             report.get('source') == pinned and report.get('grant') == 'conditional-redistribution'
             and report.get('kernel_modules_covered') is False
             and report.get('whole_runtime_release_accepted') is False,
             'GPU helper manifest changed vendor authorization')
    record = report['helper_build']
    _require(set(record) == {'kind', 'sources', 'vendor', 'compiler', 'linker',
                             'configuration', 'commands', 'outputs'} and record.get('kind') == HELPER_KIND,
             'Invalid GPU helper manifest receipt')
    _require(record['sources'] == _sources(project), 'Stale GPU helper manifest source; rebuild helpers')
    _require(record['vendor'] == dict(source_sha256=_digest(pinned_path), binary_sha256=pinned['sha256']),
             'GPU helper manifest vendor pin mismatch')
    def valid_sha(value):
        return isinstance(value, str) and len(value) == 64 and all(c in '0123456789abcdef' for c in value)

    for key in ('compiler', 'linker'):
        tool = record[key]
        _require(isinstance(tool, dict) and set(tool) == {'path', 'resolved_path', 'sha256', 'version'}
                 and all(isinstance(tool[name], str) and Path(tool[name]).is_absolute()
                         for name in ('path', 'resolved_path'))
                 and valid_sha(tool['sha256']) and isinstance(tool['version'], str) and tool['version'],
                 'Invalid GPU helper manifest ' + key)
    configuration = record['configuration']
    _require(isinstance(configuration, dict) and set(configuration) ==
             {'build_root', 'gcc_toolchain', 'sysroot', 'driver'} and
             all(isinstance(value, str) and Path(value).is_absolute() for value in configuration.values()),
             'Invalid GPU helper manifest configuration')
    _require(set(record['commands']) == set(HELPERS) and
             set(record['outputs']) == {_output_path(name) for name in HELPERS},
             'Incomplete GPU helper manifest output/command inventory')
    for name, source in HELPERS.items():
        row = record['commands'][name]
        compile_command, link = _commands(configuration, record['compiler'], record['linker'], name, project=project)
        _require(set(row) == {'compile', 'link', 'compile_depfile', 'link_depfile',
                             'compile_inputs', 'link_inputs'} and row['compile'] == compile_command and row['link'] == link,
                 'GPU helper manifest command mismatch: ' + name)
        _require(set(row['compile_inputs']) == _dependency_names(row['compile_depfile']) and
                 set(row['link_inputs']) | {compile_command[-1]} == _dependency_names(row['link_depfile']) and
                 row['compile_inputs'].get(str(project / source)) == record['sources'][source] and
                 row['link_inputs'] and all(valid_sha(value) for key in ('compile_inputs', 'link_inputs')
                                            for value in row[key].values()),
                 'GPU helper manifest dependency mismatch: ' + name)
        if name != 'libpen-mali-gbm-compat.so':
            _require(row['link_inputs'].get(configuration['driver']) == pinned['sha256'],
                     'GPU helper manifest link omitted vendor pin')
    files = {'gpu/mali/lib/libmali.so.1': pinned['sha256'],
             PROFILE_MARKER: hashlib.sha256((PROFILE+'\n').encode()).hexdigest(),
             **{'share/licenses/mali/' + name: value for name, value in pinned['notices'].items()},
             'share/licenses/mali/source.json': _digest(pinned_path),
             'share/licenses/mali/WRAPPERS-LICENSE.txt': _digest(project / 'LICENSE'),
             **record['outputs'], HELPER_RECEIPT: hashlib.sha256(_receipt_bytes(record)).hexdigest()}
    _require(report.get('files') == files and all(valid_sha(value) for value in files.values()),
             'GPU helper manifest payload/receipt hash mismatch')
    rows = manifest.get('files', [])
    for name, expected in files.items():
        matching = [row for row in rows if row.get('path') == name]
        _require(len(matching) == 1 and matching[0].get('sha256') == expected and
                 type(matching[0].get('bytes')) is int and matching[0]['bytes'] > 0,
                 'GPU helper missing/changed final manifest output: ' + name)
    return record


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest='mode', required=True)
    build = modes.add_parser('build')
    build.add_argument('directory')
    for option in ('compiler', 'linker', 'gcc-toolchain', 'sysroot', 'driver'):
        build.add_argument('--' + option, required=True)
    for mode in ('verify-build', 'verify-runtime'):
        modes.add_parser(mode).add_argument('directory')
    args = parser.parse_args()
    if args.mode == 'build':
        build_helpers(args.directory, args.compiler, args.linker, args.gcc_toolchain, args.sysroot, args.driver)
    elif args.mode == 'verify-build':
        verify_helper_build(args.directory)
    else:
        collect_mali_inputs(args.directory)
