# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Host-only staged Rockchip callback -> real PM client -> domain/supply test.

Stages source and applies every diagnostic target patch; never builds a kernel
or loads a driver. Reset retirement publication and kernel services are fixtures.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile

from test_g17_opp_power import function
from test_gpu_client_failure import RETIRED_CASES
from project_history_fixtures import baseline, source_bytes

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
sys.path.insert(0, str(PROJECT / 'chromium/scripts'))
import compile_g17_candidate as compiler

TARGET = 'g17-reset-fault'
CALLBACK = Path('platform/rk/mali_kbase_config_rk.c')
PM = Path('chromium/driver-overlays/pen_mali_pm.c')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def hashes(paths):
    return {str(path): sha(path.read_bytes()) for path in paths}


def check_source(source):
    revision = subprocess.check_output(
        ['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip()
    dirty = subprocess.check_output(
        ['git', '-C', str(source), 'status', '--porcelain', '--untracked-files=no'], text=True)
    if revision != compiler.REVISION or dirty:
        raise ValueError('Requires the clean pinned non-Android source')


def run(source):
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    source = source.resolve()
    check_source(source)
    patches = [PROJECT / 'chromium/driver-patches' / name
               for name in compiler.TARGET_PATCHES[TARGET]]
    actors = [Path(__file__).resolve(), HERE / 'gpu_retired_callback_test.c',
              HERE / 'gpu_client_failure_test.c', HERE / 'pen_mali_pm_test.c',
              HERE / 'gpu_opps_test.c', HERE / 'test_gpu_client_failure.py',
              HERE / 'test_g17_opp_power.py', Path(compiler.__file__).resolve(),
              *[HERE / 'fixtures' / name for name in (
                  'gpu_pm_boundary.h', 'gpu_opps_boundary.h',
                  'gpu_domain_boundary.h', 'gpu_supply_test_boundary.h')],
              *[PROJECT / 'chromium/kernel-compat' / name for name in (
                  'pen_gpu_supply.c', 'pen_gpu_supply.h', 'pen_gpu_domain.c',
                  'pen_gpu_domain.h', 'pen_gpu_opps.c', 'pen_gpu_opps.h', 'pen_gpu_pmu.h')],
              *[PROJECT / path for path in compiler.TARGET_OVERLAYS[TARGET]], *patches,
              PROJECT / 'chromium/kernel-compat/pen_gpu_platform.h',
              PROJECT / 'chromium/kernel-compat/pen_gpu_thermal.h',
              PROJECT / 'chromium/kernel-compat/pen_gpu_devfreq.h']
    inputs = hashes(actors)
    source_files = sorted(path for path in (source / compiler.BIFROST).rglob('*')
                          if path.is_file())
    source_inputs = hashes(source_files)
    old_revision = baseline('retired-callback')[str(PM)]['revision']
    old_pm = source_bytes('retired-callback', PM)
    results = {}
    with tempfile.TemporaryDirectory(prefix='pen-retired-callback-') as temporary:
        root = Path(temporary)
        module = compiler.stage_module_inputs(source, root / 'module', TARGET)
        for path in source_files:
            staged = module / path.relative_to(source / compiler.BIFROST)
            if sha(staged.read_bytes()) != source_inputs[str(path)]:
                raise RuntimeError('Staged upstream source differs: ' + str(path))
        for patch in patches:
            subprocess.run(['git', 'apply', '--whitespace=error-all', str(patch)],
                           cwd=root / 'module', check=True, timeout=15)
        platform = (module / CALLBACK).read_text()
        callback = platform[:platform.index('#include')] + function(
            platform, 'static void rk_pm_power_off_locked(')
        staged_pm = (module / 'pen_mali_pm.c').read_bytes()
        if sha(staged_pm) != inputs[str(PROJECT / PM)]:
            raise RuntimeError('Staged PM client differs from frozen production overlay')
        # Preserve relative includes while compiling the freshly staged PM bytes.
        stage = root / 'source'
        for path in actors:
            if path.suffix in ('.c', '.h'):
                destination = stage / path.relative_to(PROJECT)
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(path.read_bytes())
        for name in ('clk.h', 'of_clk.h', 'device.h', 'err.h', 'errno.h', 'kernel.h',
                     'list.h', 'module.h', 'mutex.h', 'of.h', 'slab.h', 'string.h',
                     'regulator/consumer.h', 'nvmem-consumer.h', 'pm_opp.h',
                     'thermal.h', 'types.h', 'devfreq.h'):
            path = root / 'linux' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('#include "gpu_opps_boundary.h"\n')
        for name in ('linux/pm_runtime.h', 'mali_kbase.h', 'platform/rk/mali_kbase_rk.h'):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('#include "gpu_pm_boundary.h"\n')
        for variant in ('candidate', 'old-source', 'suppress-callback-log'):
            body = callback
            if variant == 'suppress-callback-log':
                token = 'dev_err(kbdev->dev, "owned GPU power-off failed=%d\\n", error);'
                if body.count(token) != 1:
                    raise RuntimeError('Callback diagnostic changed')
                body = body.replace(token, '(void)error;', 1)
            (root / 'retired_callback.inc').write_text(body)
            pm = old_pm if variant == 'old-source' else staged_pm
            (stage / PM).write_bytes(pm)
            binary = root / variant
            subprocess.run([
                'cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                '-Wno-unused-function', '-fsanitize=address,undefined',
                '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-pthread',
                *['-D' + name + '=1' for name in (
                    'PEN_PM_RETIRED_TEST', 'PEN_GPU_STOCK_OWNED_PM',
                    'PEN_GPU_STOCK_FATAL_QUIESCE', 'PEN_GPU_STOCK_CLIENT_FAILURE',
                    'PEN_GPU_STOCK_CONTEXT_CANCEL', 'PEN_GPU_STOCK_RESET_REFS')],
                '-I' + str(root), '-I' + str(stage / 'chromium/tests/fixtures'),
                '-I' + str(stage / 'chromium/driver-overlays'),
                '-I' + str(stage / 'chromium/kernel-compat'),
                str(stage / 'chromium/tests/gpu_retired_callback_test.c'), '-o', str(binary)
            ], check=True, timeout=30)
            cases = RETIRED_CASES if variant == 'candidate' else (
                ('cleanup-active',) if variant == 'old-source' else ('cleanup-pmu-on',))
            rows = []
            for case in cases:
                done = subprocess.run(
                    [str(binary), case], text=True, capture_output=True, timeout=10,
                    env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                             UBSAN_OPTIONS='halt_on_error=1'))
                observations = [json.loads(line) for line in done.stdout.splitlines()
                                if line.startswith('{')]
                messages = [line for line in done.stdout.splitlines()
                            if not line.startswith('{')]
                if not observations:
                    raise RuntimeError(f'{variant}/{case}: missing callback observation: {done.stderr}')
                for observation in observations:
                    count = observation['callback_dev_err_count']
                    error = observation['callback_error']
                    if count != int(error != 0):
                        raise RuntimeError('Inconsistent callback diagnostic count')
                expected_messages = [f'owned GPU power-off failed={row["callback_error"]}'
                                     for row in observations if row['callback_dev_err_count']]
                if messages != expected_messages:
                    raise RuntimeError('Callback formatted diagnostics differ from recorded errno')
                if variant == 'candidate':
                    if done.returncode or done.stderr:
                        raise RuntimeError(f'{case}: {done.returncode}: {done.stderr}')
                else:
                    if done.returncode != -6 or 'cleanup_off(kbdev)==expected' not in done.stderr:
                        raise RuntimeError(f'{variant} did not reproduce intended assertion: {done.stderr}')
                    expected_error = -5 if variant == 'old-source' else 0
                    if observations != [dict(callback_dev_err_count=int(expected_error != 0),
                                             callback_error=expected_error)]:
                        raise RuntimeError('Negative control did not observe intended diagnostic')
                rows.append(dict(case=case, callbacks=observations,
                                 expected_assertion=variant != 'candidate'))
            results[variant] = dict(cases=rows, callback_sha256=sha(body.encode()),
                                    pm_source_sha256=sha(pm))
    check_source(source)
    if hashes(actors) != inputs or hashes(source_files) != source_inputs:
        raise RuntimeError('Frozen test or production source inputs changed')
    return dict(results=results, inputs_sha256=inputs,
                source_revision=compiler.REVISION, old_pm_revision=old_revision,
                upstream_bifrost_manifest_sha256=sha(json.dumps(
                    {str(Path(path).relative_to(source)): digest
                     for path, digest in source_inputs.items()}, sort_keys=True).encode()),
                staged_platform_sha256=sha(platform.encode()), target=TARGET,
                patches=[path.name for path in patches],
                actual_staged_callback_pm_domain_supply=True,
                retirement_publication_fixture_only=True,
                kernel_services_and_hardware_mocked=True,
                reset_coordinator_executed=False, hardware_accepted=False,
                kernel_or_module_build_performed=False, driver_loading_allowed=False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    print(json.dumps(run(parser.parse_args().source_root), indent=2))
