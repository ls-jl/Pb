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
"""Real announcement parser/controller with host Chromium base; transport adapted.

No network, Ninja, upstream writes or devices. Model also runs under ASan/UBSan.
The host test uses real JSONReader, timers, callbacks, weak pointers and GURL.
"""
import argparse
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

from check_application_chromium_syntax import flags
from test_mpp_video_encoder_rates import method


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, default=Path('/srv/Pb-build/research/chromium/chromium-150'))
    parser.add_argument('--out', default='out/dictpen-arm64')
    args = parser.parse_args()
    project = Path(__file__).resolve().parents[2]
    embedder = project / 'chromium/embedder'
    source = args.source.resolve()
    output = source / args.out
    host = output / 'clang_x64'
    if not (host / 'obj/base/libbase.a').is_file():
        parser.error('Existing host base archive required; no build is started.')
    compiler = source / 'third_party/llvm-build/Release+Asserts/bin/clang++'
    with tempfile.TemporaryDirectory(prefix='pb-announcements-') as scratch:
        temporary = Path(scratch)
        model = temporary / 'model'
        subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                        '-fsanitize=address,undefined', '-fno-pie', '-no-pie', '-I' + str(embedder),
                        str(embedder / 'pen_announcement_model.cc'),
                        str(project / 'chromium/tests/announcement_model_test.cc'), '-o', str(model)],
                       check=True, timeout=90)
        subprocess.run([str(model)], check=True, timeout=20, env=dict(os.environ,
                       ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
        include = temporary / 'pen_browser'
        include.mkdir()
        for name in ('pen_announcement_model.h', 'pen_announcements.h'):
            (include / name).symlink_to(embedder / name)
        boundary = project / 'chromium/tests/announcement_boundaries.h'
        (include / 'pen_service_network.h').symlink_to(boundary)
        policy = temporary / 'network_policy.cc'
        policy.write_text('#include "pen_browser/pen_service_network.h"\n'
                          '#include "pen_browser/pen_announcement_model.h"\nnamespace pen {\n' +
                          method((embedder / 'pen_service_network.cc').read_text(),
                                 'bool ServiceNetwork::Allowed(') + '\n}\n')
        values = flags(host / 'obj/base/base.ninja')
        arguments = ['-I' + scratch, '-I' + str(embedder)]
        for key in ('defines', 'include_dirs', 'cflags', 'cflags_cc', 'module_deps'):
            arguments.extend(shlex.split(values.get(key, '')))
        arguments = [a for a in arguments if not a.startswith('-fcrash-diagnostics-dir=')]
        index = 0
        while index < len(arguments) - 3:
            if arguments[index] == '-Xclang' and (arguments[index + 1] == '-add-plugin' or
                    arguments[index + 1].startswith('-plugin-arg-')):
                del arguments[index:index + 4]
            else:
                index += 1
        arguments += ['-fcrash-diagnostics-dir=' + scratch,
                      '-fmodule-name=' + values['cc_module_name'] + '_Private',
                      '-Wno-error=sign-conversion', '-Wno-global-constructors', '-Wno-exit-time-destructors']
        units = [embedder / name for name in (
            'pen_announcement_model.cc', 'pen_announcement_feed.cc', 'pen_announcements.cc')]
        units += [policy, project / 'chromium/tests/announcements_test.cc']
        objects = []
        for index, unit in enumerate(units):
            obj = temporary / f'{index}.o'
            subprocess.run([str(compiler), *arguments, '-c', str(unit), '-o', str(obj)],
                           cwd=output, check=True, timeout=120)
            objects.append(str(obj))
        archives = []
        for path in sorted(p for suffix in ('*.a', '*.rlib') for p in host.rglob(suffix)):
            with path.open('rb') as stream:
                thin = stream.read(8) == b'!<thin>\n'
            if thin:
                members = subprocess.check_output([str(compiler.parent / 'llvm-ar'), 't', str(path)],
                                                  text=True).splitlines()
                if any(not (path.parent / member).is_file() for member in members):
                    continue
            archives.append(str(path))
        directories = [host / 'obj/third_party/boringssl/boringssl_asm',
                       host / 'obj/third_party/perfetto', host / 'obj/third_party/abseil-cpp']
        directories += [host / 'obj/third_party/zlib' / name for name in (
            'zlib_adler32_simd', 'zlib_crc32_simd', 'zlib_slide_hash_simd', 'zlib_data_chunk_simd')]
        members = sorted(str(p) for directory in directories for p in directory.rglob('*.o'))
        dependencies = temporary / 'source_sets.a'
        subprocess.run([str(compiler.parent / 'llvm-ar'), 'qcs', str(dependencies), *members],
                       check=True, timeout=120)
        binary = temporary / 'announcements'
        subprocess.run([str(compiler), '-fuse-ld=lld', '-nostdlib++', '-pthread',
                        '-Wl,--gc-sections,--error-limit=8', *objects, '-Wl,--start-group',
                        *archives, str(dependencies), '-Wl,--end-group', '-ldl', '-lrt', '-lm',
                        '-latomic', '-o', str(binary)], cwd=output, check=True, timeout=120)
        subprocess.run([str(binary)], check=True, timeout=30)
    print('Announcements: real parsing/sorting, first-frame admission, three attempts, timeout, '
          'manual refresh, retained content, cancellation/late replies and exact network policy passed; '
          'model ASan/UBSan passed. Transport adapted, not a device/network test.')


if __name__ == '__main__':
    main()
