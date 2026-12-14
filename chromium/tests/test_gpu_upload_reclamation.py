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
"""Execute patched upload-buffer code with upstream fake GPU and real base tasks.

Uses existing pinned host archives, never starts Ninja or modifies upstream.
Sanitized GPU units use ASan's malloc interposition instead of the incompatible
unsanitized host PartitionAlloc shim; normal tests retain the original shim.
These tests and the AArch64 compile check are not engine/hardware acceptance.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

from check_diagnostics_chromium_syntax import flags


def definition(text, signature):
    start = text.index(signature)
    end = text.index('{', start) + 1
    depth = 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path(os.environ.get(
        'CHROMIUM_SOURCE', '/srv/Pb-build/research/chromium/chromium-150')))
    parser.add_argument('--out', default='out/dictpen-arm64')
    parser.add_argument('--sanitizers', action='store_true')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    project = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(project / 'chromium'))
    from source_patches import relative_path
    source = args.source.resolve(strict=True)
    if args.report:
        assert args.report.is_absolute() and not args.report.resolve().is_relative_to(project)
        assert not args.report.exists() and args.report.parent.is_dir()
    output = source / args.out
    host = output / 'clang_x64'
    spec = json.loads((project / 'chromium/sources.json').read_bytes())
    revision = spec['chromium']['revision']
    observed = subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip()
    if observed != revision or not (host / 'obj/base/libbase.a').is_file():
        parser.error('Pinned Chromium source and existing host base archive required; no build started')
    compiler = source / 'third_party/llvm-build/Release+Asserts/bin/clang++'
    client = 'gpu/command_buffer/client/'
    provider = 'services/viz/public/cpp/gpu/context_provider_command_buffer'
    originals = [client + name for name in (
        'transfer_buffer.cc', 'transfer_buffer.h', 'transfer_buffer_unittest.cc',
        'ring_buffer.cc', 'ring_buffer.h', 'cmd_buffer_helper.cc', 'cmd_buffer_helper.h',
        'client_test_helper.cc', 'client_test_helper.h', 'mapped_memory.cc', 'mapped_memory.h',
        'fenced_allocator.cc', 'fenced_allocator.h', 'implementation_base.cc', 'implementation_base.h')]
    originals += ['gpu/command_buffer/common/' + name for name in (
        'buffer.cc', 'buffer.h', 'cmd_buffer_common.cc', 'cmd_buffer_common.h')]
    originals += [provider + '.cc', provider + '.h']
    policy = 'content/common/memory_coordinator/'
    policy_units = [policy + name + '.cc' for name in (
        'memory_pressure_listener_policy', 'memory_pressure_listener_policy_unittest',
        'memory_coordinator_policy', 'memory_coordinator_policy_manager',
        'memory_coordinator_policy_state')]
    originals += [*policy_units, 'gpu/config/pen_unused_upload_memory.h',
                  'gpu/config/gpu_finch_features.cc']
    cache = Path(os.environ.get('CHROMIUM_TEST_CACHE', str(Path.home() / '.cache/chromium-ydp-tests')))
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    assert not cache.resolve().is_relative_to(project)
    with tempfile.TemporaryDirectory(prefix='gpu-upload-', dir=cache) as directory:
        work = Path(directory)
        objects = work / 'objects'
        objects.mkdir()
        upstream_objects = subprocess.check_output(['git', '-C', str(source), 'rev-parse',
            '--path-format=absolute', '--git-path', 'objects'], text=True).strip()
        env = dict(os.environ, GIT_INDEX_FILE=str(work / 'index'),
                   GIT_OBJECT_DIRECTORY=str(objects),
                   GIT_ALTERNATE_OBJECT_DIRECTORIES=upstream_objects)
        subprocess.run(['git', '-C', str(source), 'read-tree', revision], env=env, check=True)
        series = project / 'chromium/patches/series'
        fingerprints = {series: hashlib.sha256(series.read_bytes()).hexdigest()}
        for path in (Path(__file__), project / 'chromium/sources.json'):
            fingerprints[path] = hashlib.sha256(path.read_bytes()).hexdigest()
        for name in series.read_text().splitlines():
            patch = series.parent / relative_path(name)
            assert not patch.is_symlink()
            fingerprints[patch] = hashlib.sha256(patch.read_bytes()).hexdigest()
            subprocess.run(['git', '-C', str(source), 'apply', '--cached', str(patch)],
                           env=env, check=True)
        for name in originals:
            data = subprocess.check_output(['git', '-C', str(source), 'show', ':' + name], env=env)
            target = work / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
        text = (work / (provider + '.cc')).read_text()
        feature_definition = 'BASE_FEATURE(kPenUnusedUploadMemory, base::FEATURE_DISABLED_BY_DEFAULT);'
        assert feature_definition in (work / 'gpu/config/gpu_finch_features.cc').read_text()
        assert text.index('upload_memory_reclaimer_.reset();') < text.index('command_buffer_->ShutdownClientMessageFilter();')
        fixture = project / 'chromium/tests/gpu_upload_reclaimer_fixture.cc'
        generated = fixture.read_text()
        for marker, signature, suffix in (
            ('PRODUCTION_UPLOAD_RECLAIMER', 'class ContextProviderCommandBuffer::UploadMemoryReclaimer final', ';'),
            ('PRODUCTION_RELEASE_METHOD', 'void ContextProviderCommandBuffer::ReleaseUnusedUploadMemory()', '')):
            assert generated.count(marker) == 1
            generated = generated.replace(marker, definition(text, signature) + suffix)
        forwarding = definition((work / (client + 'implementation_base.cc')).read_text(),
                                'void ImplementationBase::FreeUnusedSharedMemory(')
        assert generated.count('PRODUCTION_MAPPED_RELEASE_BODY') == 1
        generated = generated.replace('PRODUCTION_MAPPED_RELEASE_BODY',
                                      forwarding[forwarding.index('{') + 1:-1])
        runtime_fixture = work / 'reclaimer-runtime.cc'
        runtime_fixture.write_text(generated)
        fingerprints[fixture] = hashlib.sha256(fixture.read_bytes()).hexdigest()
        feature_unit = work / 'upload-feature.cc'
        feature_unit.write_text('#include "gpu/config/pen_unused_upload_memory.h"\n'
                                'namespace features {\n' + feature_definition + '\n}\n')
        policy_test = work / (policy + 'memory_pressure_listener_policy_unittest.cc')
        policy_host = work / 'memory_pressure_listener_policy_unittest_host.cc'
        support = project / 'chromium/tests/gpu_upload_pressure_test_support.h'
        adapted = policy_test.read_text()
        for before, after in (
            ('#include "base/test/task_environment.h"', support.read_text()),
            ('#include "base/test/scoped_feature_list.h"', ''),
            ('base::test::TaskEnvironment task_environment_;',
             'base::SingleThreadTaskExecutor executor_;\n'
             '  base::SingleThreadTaskRunner::MainThreadDefaultHandle main_{executor_.task_runner()};')):
            assert adapted.count(before) == 1
            adapted = adapted.replace(before, after)
        assert adapted.count('base::test::ScopedFeatureList') == 2
        policy_host.write_text(adapted.replace('base::test::ScopedFeatureList', 'ScopedUploadFeatureList'))
        fingerprints.update({path: hashlib.sha256(path.read_bytes()).hexdigest()
                             for path in (policy_test, support)})

        base_flags = flags(host / 'obj/base/base.ninja')
        gpu_flags = flags(output / 'obj/gpu/command_buffer/client/client_sources.ninja')
        gpu_warnings = {arg for key in ('cflags', 'cflags_cc')
                        for arg in shlex.split(gpu_flags.get(key, '')) if arg.startswith('-W')}
        assert '-Werror' in gpu_warnings and '-Wall' in gpu_warnings
        arguments = ['-I' + str(work), '-I' + str(host / 'gen'), '-I' + str(output / 'gen')]
        google = source / 'third_party/googletest/src'
        arguments += ['-I' + str(google / part) for part in (
            'googletest', 'googlemock', 'googletest/include', 'googlemock/include')]
        for key in ('defines', 'include_dirs', 'cflags', 'cflags_cc', 'module_deps'):
            arguments += shlex.split(base_flags.get(key, ''))
        # Match the GPU target instead of inheriting libbase-only narrowing
        # warnings. Test adapters do not run Chromium's production style plugins.
        arguments = [arg for arg in arguments if not arg.startswith('-fcrash-diagnostics-dir=')
                     and (not arg.startswith('-W') or arg in gpu_warnings)]
        index = 0
        while index < len(arguments) - 3:
            if arguments[index] == '-Xclang' and (arguments[index + 1] == '-add-plugin'
                    or arguments[index + 1].startswith('-plugin-arg-')):
                del arguments[index:index + 4]
            else:
                index += 1
        arguments += ['-fcrash-diagnostics-dir=' + str(work),
                      '-fmodule-name=' + base_flags['cc_module_name'] + '_UploadTest',
                      '-Wno-exit-time-destructors', '-Wno-global-constructors']
        units = [work / (client + name) for name in (
            'transfer_buffer.cc', 'transfer_buffer_unittest.cc', 'ring_buffer.cc',
            'cmd_buffer_helper.cc', 'client_test_helper.cc', 'mapped_memory.cc', 'fenced_allocator.cc')]
        units += [work / ('gpu/command_buffer/common/' + name) for name in ('buffer.cc', 'cmd_buffer_common.cc')]
        units += [google / name for name in ('googletest/src/gtest-all.cc', 'googlemock/src/gmock-all.cc')]
        units += [project / 'chromium/tests/gpu_upload_test_main.cc', runtime_fixture,
                  project / 'chromium/tests/gpu_upload_mapped_test.cc',
                  source / 'base/memory_coordinator/test_memory_consumer_registry.cc',
                  source / 'base/test/scoped_command_line.cc']
        units += [policy_host if name.endswith('_unittest.cc') else work / name
                  for name in policy_units] + [feature_unit]
        fingerprints.update({path: hashlib.sha256(path.read_bytes()).hexdigest() for path in units})
        archives = []
        for path in sorted(p for suffix in ('*.a', '*.rlib') for p in host.rglob(suffix)):
            with path.open('rb') as stream:
                thin = stream.read(8) == b'!<thin>\n'
            if thin:
                members = subprocess.check_output([compiler.parent / 'llvm-ar', 't', path], text=True).splitlines()
                if any(not (path.parent / member).is_file() for member in members):
                    continue
            archives.append(path)
        assert host / 'obj/base/libbase.a' in archives
        directories = [host / 'obj/third_party' / name for name in (
            'boringssl/boringssl_asm', 'perfetto', 'abseil-cpp', 'zlib/zlib_adler32_simd',
            'zlib/zlib_crc32_simd', 'zlib/zlib_slide_hash_simd', 'zlib/zlib_data_chunk_simd')]
        directories.append(host / 'obj/base/third_party/superfasthash')
        members = sorted(path for directory in directories for path in directory.rglob('*.o'))
        library = work / 'source_sets.a'
        subprocess.run([compiler.parent / 'llvm-ar', 'qcs', library, *members], check=True, timeout=120)
        pkg_env = {key: value for key, value in os.environ.items() if not key.startswith('PKG_CONFIG')}
        glib = shlex.split(subprocess.check_output(
            ['/usr/bin/pkg-config', '--libs', 'glib-2.0'], env=pkg_env, text=True))

        def run(command, log, timeout=180):
            with log.open('a') as stream:
                result = subprocess.run(list(map(str, command)), cwd=output,
                                        stdout=stream, stderr=subprocess.STDOUT, timeout=timeout)
            if result.returncode:
                raise RuntimeError(log.read_text()[-7000:])

        # Compile the entire real context provider with its production target
        # flags/plugins too; the host state fixture only adapts GPU endpoints.
        syntax = flags(output / 'obj/services/viz/public/cpp/gpu/gpu.ninja')
        target_arguments = ['-I' + str(work)]
        for key in ('defines', 'include_dirs', 'cflags', 'cflags_cc', 'module_deps'):
            target_arguments += shlex.split(syntax.get(key, ''))
        target_arguments = [arg for arg in target_arguments if not arg.startswith('-fcrash-diagnostics-dir=')]
        run([compiler, *target_arguments, '-fcrash-diagnostics-dir=' + str(work), '-fsyntax-only',
             '-fmodule-name=' + syntax['cc_module_name'] + '_UploadCandidate', work / (provider + '.cc')],
            work / 'context-syntax.log')
        run([compiler, *target_arguments, '-fcrash-diagnostics-dir=' + str(work), '-fsyntax-only',
             '-fmodule-name=' + syntax['cc_module_name'] + '_UploadPressure',
             work / (policy + 'memory_pressure_listener_policy.cc')], work / 'policy-syntax.log')
        results = []
        for sanitized in (False, True) if args.sanitizers else (False,):
            build = work / ('asan' if sanitized else 'normal')
            build.mkdir()
            # Abseil adds ABI-changing iterator-generation fields under ASan.
            # Match the prepared non-ASan host archives' layout, while keeping
            # address/UB instrumentation on every newly compiled unit.
            instrumentation = ['-fsanitize=address,undefined', '-fno-omit-frame-pointer',
                               '-DNDEBUG_SANITIZER'] if sanitized else []
            objects = []
            for index, unit in enumerate(units):
                obj = build / (str(index) + '.o')
                extra = ['-Wno-inconsistent-missing-override'] if (
                    'test' in unit.name or 'googletest' in str(unit)) else []
                run([compiler, *arguments, *extra, *instrumentation, '-c', unit, '-o', obj], build / 'build.log')
                objects.append(obj)
            libraries = [path for path in archives if not sanitized or path.name != 'liballocator_shim.a']
            binary = build / 'upload-tests'
            run([compiler, '-fuse-ld=lld', '-nostdlib++', '-pthread', *instrumentation,
                 '-Wl,--gc-sections,--error-limit=12', *objects, '-Wl,--start-group', *libraries,
                 library, '-Wl,--end-group', *glib, '-ldl', '-lrt', '-lm', '-latomic', '-o', binary], build / 'build.log')
            run([binary, '--gtest_filter=TransferBuffer*:UploadReclaimerTest.*:UploadMappedMemoryTest.*:MemoryPressureListenerPolicyTest.*',
                 '--gtest_output=json:' + str(build / 'results.json')], build / 'run.log', timeout=45)
            result = json.loads((build / 'results.json').read_bytes())
            assert result['tests'] >= 33 and result['failures'] == 0 and result['disabled'] == 0
            results.append(dict(asan_ubsan=sanitized, tests=result['tests'], failures=result['failures'],
                                disabled=result['disabled']))
            print(f'GPU upload production logic: {result["tests"]} tests passed; '
                  f'asan_ubsan={sanitized}; compile-only AArch64 context check passed', flush=True)
        assert all(hashlib.sha256(path.read_bytes()).hexdigest() == digest for path, digest in fingerprints.items())
        if args.report:
            with os.fdopen(os.open(args.report, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as stream:
                json.dump(dict(revision=revision, context_aarch64_syntax=True, results=results,
                    source_sha256={str(path): digest for path, digest in fingerprints.items()},
                    limits=['No rebuilt engine or hardware acceptance.',
                            'ASan owns malloc interposition; normal tests retain the prepared host shim.',
                            'NDEBUG_SANITIZER keeps Abseil generation layout ABI-compatible with prepared host archives; address/UB instrumentation remains enabled.',
                            'Pressure registration, tasks, locks and buffer ownership run real production code; GPU endpoints are fake.',
                            'Policy test bodies use real single-thread base tasks/FeatureList instead of absent host test_support archives.']), stream, indent=2)
                stream.write('\n')
                stream.flush()
                os.fsync(stream.fileno())


if __name__ == '__main__':
    main()
