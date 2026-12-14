# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute actual runtime-resume and devfreq queue publication methods."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import tempfile
from test_g17_reset_lifetime import PROJECT, compiler
from test_g17_opp_power import function

PATCH = '0034-g17-publish-initialized-devfreq-work-and-honor-resume-errors.patch'
CASES = ('publish', 'publish-request', 'allocation-failure', 'empty-term',
         'null-device', 'resume-error', 'resume-positive', 'no-callback', 'resume-ok')


def methods(module):
    devfreq = (module / 'backend/gpu/mali_kbase_devfreq.c').read_text()
    core = (module / 'mali_kbase_core_linux.c').read_text()
    return '\n'.join([function(devfreq, name) for name in (
        'void kbase_devfreq_enqueue_work(', 'static int kbase_devfreq_work_init(',
        'static void kbase_devfreq_work_term(')] + [
        function(core, 'static int kbase_device_runtime_resume(')])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--control-only', action='store_true')
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    source = args.source_root.resolve()
    if (subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip()
            != compiler.REVISION or subprocess.check_output(
                ['git', '-C', str(source), 'status', '--porcelain', '--untracked-files=no'], text=True)):
        raise ValueError('Requires clean pinned source')
    actors = [Path(__file__), Path(__file__).with_name('g17_devfreq_publication_test.c'),
              PROJECT / 'chromium/scripts/compile_g17_candidate.py',
              Path(__file__).with_name('test_g17_opp_power.py'),
              Path(__file__).with_name('test_g17_reset_lifetime.py')]
    actors += [PROJECT / 'chromium/driver-patches' / p for p in compiler.TARGET_PATCHES['g17-pm-drain']]
    actors += [source / compiler.BIFROST / p for p in (
        'backend/gpu/mali_kbase_devfreq.c', 'mali_kbase_core_linux.c')]
    if not args.control_only:
        actors.append(PROJECT / 'chromium/driver-patches' / PATCH)
    inputs = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in actors}
    results = {}
    with tempfile.TemporaryDirectory(prefix='pen-devfreq-publication-') as tmp:
        root = Path(tmp)
        module = compiler.stage_module_inputs(source, root / 'staged', 'g17-pm-drain')
        for patch in compiler.TARGET_PATCHES['g17-pm-drain']:
            subprocess.run(['git', 'apply', '--whitespace=error-all',
                            str(PROJECT / 'chromium/driver-patches' / patch)],
                           cwd=root / 'staged', check=True, timeout=15)
        variants = ('control',) if args.control_only else (
            'control', 'candidate', 'ignore-resume-error', 'publish-before-init',
            'destroy-empty', 'reset-request-after-publish')
        for variant in variants:
            if variant == 'candidate':
                subprocess.run(['git', 'apply', '--whitespace=error-all',
                                str(PROJECT / 'chromium/driver-patches' / PATCH)],
                               cwd=root / 'staged', check=True, timeout=15)
            body = methods(module)
            reason = None
            cases = CASES
            if variant == 'control':
                cases = ('publish', 'empty-term')
            elif variant == 'ignore-resume-error':
                token = '\t\tif (ret)\n\t\t\treturn ret;'
                assert body.count(token) == 1
                body = body.replace(token, '', 1)
                cases = ('resume-error',); reason = '!d.is_runtime_resumed'
            elif variant == 'publish-before-init':
                token = '\tINIT_WORK(&kbdev->devfreq_queue.work,'
                assert body.count(token) == 1
                body = body.replace(token, '\tkbdev->devfreq_queue.workq = workq;\n' + token, 1)
                cases = ('publish',); reason = 'workq==NULL'
            elif variant == 'destroy-empty':
                token = '\tif (workq)\n\t\tdestroy_workqueue(workq);'
                assert body.count(token) == 1
                body = body.replace(token, '\tdestroy_workqueue(workq);', 1)
                cases = ('empty-term',); reason = 'q!=NULL'
            elif variant == 'reset-request-after-publish':
                name = 'static int kbase_devfreq_work_init('
                original = function(body, name)
                token = '\tkbdev->devfreq_queue.req_type = DEVFREQ_WORK_NONE;'
                assert original.count(token) == 1
                altered = original.replace(token, '', 1).replace('\treturn 0;', token + '\n\treturn 0;', 1)
                body = body.replace(original, altered, 1)
                cases = ('publish-request',); reason = 'req_type==DEVFREQ_WORK_SUSPEND'
            (root / 'devfreq_publication_methods.inc').write_text(body)
            results[variant] = {'actual_methods_sha256': hashlib.sha256(body.encode()).hexdigest()}
            # Compile both services together and each optional service independently.
            configs = ('both',) if variant not in ('control', 'candidate') else ('both', 'devfreq', 'dvfs', 'neither')
            for config in configs:
                flags = (['-DCONFIG_MALI_BIFROST_DEVFREQ=1'] if config in ('both', 'devfreq') else [])
                flags += (['-DCONFIG_MALI_BIFROST_DVFS=1'] if config in ('both', 'dvfs') else [])
                binary = root / (variant + '-' + config)
                subprocess.run(['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                    '-Wno-unused-function', '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
                    '-fno-pie', '-no-pie', *flags, '-I' + str(root),
                    str(Path(__file__).with_name('g17_devfreq_publication_test.c')), '-o', str(binary)],
                    check=True, timeout=30)
                tested = cases
                # Old failure tests bypass queue initialization to reach the resume error.
                if variant == 'control' and config != 'both':
                    tested = ('resume-error-direct',)
                for case in tested:
                    done = subprocess.run([str(binary), case], text=True, capture_output=True, timeout=10,
                        env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                                 UBSAN_OPTIONS='halt_on_error=1'))
                    expected = reason
                    if variant == 'control':
                        expected = 'workq==NULL' if case == 'publish' else (
                            'q!=NULL' if case == 'empty-term' else '!d.is_runtime_resumed')
                    if expected:
                        if done.returncode != -6 or expected not in done.stderr:
                            raise RuntimeError(variant + '/' + config + '/' + case + ': ' + done.stderr)
                    elif done.returncode or done.stderr:
                        raise RuntimeError(variant + '/' + config + '/' + case + ': ' + done.stderr)
                results[variant][config] = list(tested)
    if any(hashlib.sha256(Path(p).read_bytes()).hexdigest() != h for p, h in inputs.items()):
        raise RuntimeError('Devfreq publication inputs changed')
    print(json.dumps(dict(results=results, inputs_sha256=inputs,
        actual_production_methods=True, kernel_workqueue_and_power_services_mocked=True,
        devfreq_reference_and_profile_retirement_complete=False, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
