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
"""Run unchanged controller/model/diagnostics C++ with pinned host Chromium base.

Only transport, downloader, directory-parser and archive-verifier boundaries are
adapted. Real base callbacks/weak pointers/timers/JSON and real DiagnosticsQueue
run against a deterministic single-thread scheduler and temporary private files.
No Ninja, upstream writes, network, device or installer execution. Existing host
archives are required; missing dependencies fail rather than silently skipping.
"""
import argparse
import fnmatch
import hashlib
from pathlib import Path
import resource
import shlex
import subprocess
import tempfile

from check_diagnostics_chromium_syntax import flags


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(
        '/srv/Pb-build/research/chromium/chromium-150'))
    parser.add_argument('--out', default='out/dictpen-arm64')
    parser.add_argument('--case', default='*', help='case name or shell glob')
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    project = Path(__file__).resolve().parents[2]
    source = args.source.resolve()
    output = source / args.out
    host = output / 'clang_x64'
    required = ('obj/base/libbase.a','obj/crypto/libcrcrypto.a')
    missing = [name for name in required if not (host/name).is_file()]
    if missing:
        parser.error('Pinned host logic archives missing: '+', '.join(missing)+
            '; run npm run build:test-host after engine configuration; no build started.')
    compiler = source / 'third_party/llvm-build/Release+Asserts/bin/clang++'
    values = flags(host / 'obj/base/base.ninja')
    inputs = [project / 'chromium/embedder' / name for name in (
        'pen_update_controller.h', 'pen_update_controller.cc', 'pen_update_catalog_parser.h',
        'pen_update_model.h', 'pen_update_model.cc', 'pen_update_archive.h',
        'pen_diagnostics.h', 'pen_diagnostics.cc')]
    shared = ('pen-launch-budget.h', 'pen-device-consent.h', 'pen-run-log.h',
              'pen-private-state.h', 'pen-launch-ui.h')
    inputs.extend(project / 'chromium/shared' / name for name in shared)
    fingerprints = {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs}
    with tempfile.TemporaryDirectory(prefix='pen-controller-') as scratch:
        temporary = Path(scratch)
        include = temporary / 'pen_browser'
        include.mkdir()
        for name in ('pen_update_controller.h', 'pen_update_archive.h',
                     'pen_update_model.h', 'pen_diagnostics.h',
                     'pen_update_catalog_parser.h'):
            (include / name).symlink_to(project / 'chromium/embedder' / name)
        for name in shared:
            (include / name).symlink_to(project / 'chromium/shared' / name)
        boundary = project / 'chromium/tests/update_controller_boundaries.h'
        for name in ('pen_service_network.h', 'pen_update_download.h'):
            (include / name).symlink_to(boundary)
        for name in ('net/base/net_errors.h', 'net/http/http_util.h'):
            adapted = temporary / name
            adapted.parent.mkdir(parents=True, exist_ok=True)
            adapted.symlink_to(boundary)
        arguments = ['-I' + scratch, '-I' + str(project / 'chromium/embedder')]
        for key in ('defines', 'include_dirs', 'cflags', 'cflags_cc', 'module_deps'):
            arguments.extend(shlex.split(values.get(key, '')))
        arguments = [arg for arg in arguments
                     if not arg.startswith('-fcrash-diagnostics-dir=')]
        # Host adapters intentionally use inline fake classes. Do not apply the
        # Chromium production style/raw_ptr plugins to these test boundaries.
        index = 0
        while index < len(arguments) - 3:
            if arguments[index] == '-Xclang' and (
                    arguments[index + 1] == '-add-plugin' or
                    arguments[index + 1].startswith('-plugin-arg-')):
                del arguments[index:index + 4]
            else:
                index += 1
        arguments += ['-fcrash-diagnostics-dir=' + scratch,
                      '-fmodule-name=' + values['cc_module_name'] + '_Private',
                      # This stricter libbase host warning remains visible;
                      # behavior execution is not a production syntax gate.
                      '-Wno-error=sign-conversion']
        units = [project / 'chromium/embedder' / name for name in (
            'pen_update_controller.cc', 'pen_update_model.cc', 'pen_diagnostics.cc')]
        units += [project / 'chromium/tests/update_controller_test.cc',
                  source / 'third_party/zlib/google/compression_utils.cc',
                  source / 'third_party/zlib/google/compression_utils_portable.cc']
        objects = []
        for index, unit in enumerate(units):
            obj = temporary / f'{index}.o'
            extra = ['-Wno-exit-time-destructors', '-Wno-global-constructors']
            subprocess.run([str(compiler), *arguments, *extra, '-c', str(unit),
                            '-o', str(obj)], cwd=output, check=True, timeout=120)
            objects.append(str(obj))
        archives = []
        for path in sorted(p for suffix in ('*.a', '*.rlib') for p in host.rglob(suffix)):
            with path.open('rb') as stream:
                thin = stream.read(8) == b'!<thin>\n'
            if thin:
                members = subprocess.check_output(
                    [str(compiler.parent / 'llvm-ar'), 't', str(path)], text=True).splitlines()
                if any(not (path.parent / member).is_file() for member in members):
                    continue
            archives.append(str(path))
        directories = [host / 'obj/third_party/boringssl/boringssl_asm']
        directories += [host / 'obj/third_party/zlib' / name for name in (
            'zlib_adler32_simd', 'zlib_crc32_simd', 'zlib_slide_hash_simd', 'zlib_data_chunk_simd')]
        directories += [host / 'obj/third_party/perfetto', host / 'obj/third_party/abseil-cpp']
        members = sorted(str(p) for directory in directories for p in directory.rglob('*.o'))
        dependencies = temporary / 'source_sets.a'
        subprocess.run([str(compiler.parent / 'llvm-ar'), 'qcs', str(dependencies), *members],
                       check=True, timeout=120)
        executable = temporary / 'controller'
        subprocess.run([str(compiler), '-fuse-ld=lld', '-nostdlib++', '-pthread',
                        '-Wl,--gc-sections,--error-limit=8', *objects,
                        '-Wl,--start-group', *archives, str(dependencies),
                        '-Wl,--end-group', '-ldl', '-lrt', '-lm', '-latomic',
                        '-o', str(executable)], cwd=output, check=True, timeout=120)
        cases = subprocess.check_output([str(executable), '--list'], text=True).splitlines()
        if len(cases) != len(set(cases)):
            raise SystemExit('Duplicate controller case names')
        cases = [name for name in cases if fnmatch.fnmatchcase(name, args.case)]
        if not cases:
            parser.error('No matching controller case')
        failed = []
        for name in cases:
            # Independent processes preserve all audit evidence after an assert.
            try:
                result = subprocess.run([str(executable), name], timeout=30, cwd=temporary)
            except subprocess.TimeoutExpired:
                print(f'FAIL {name}: timeout', flush=True)
                failed.append(name)
                continue
            if result.returncode:
                print(f'FAIL {name}: exit {result.returncode}', flush=True)
                failed.append(name)
        print(f'Controller: {len(cases) - len(failed)}/{len(cases)} passed', flush=True)
        print('Real controller/model/queue/base; adapted transport/download/parser/verifier. '
              'No real threads, loader, HTML, ZIP, installer, ASan/full-UBSan or device certification.',
              flush=True)
        changed = [path.name for path, digest in fingerprints.items()
                   if hashlib.sha256(path.read_bytes()).hexdigest() != digest]
        if changed:
            raise SystemExit('Production sources changed during the run; rerun: ' + ', '.join(changed))
        print('Controller source SHA256: ' + fingerprints[inputs[1]], flush=True)
        if failed:
            raise SystemExit('Controller regressions: ' + ', '.join(failed))


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit(f'Controller compile/link/run failed (exit {error.returncode})') from None
