# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""ASan/UBSan regression of actual encoder probe and hard-IRQ function bodies."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile

from test_g17_opp_power import function

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT / 'chromium/scripts'))
import compile_mpp_encoder_candidate as builder
from compile_g17_candidate import REVISION

PATCH_NAME = '0008-initialize-encoder-metadata-before-irq.patch'
CONTRACT = 'CONTRACT: IRQ metadata must precede publication\n'
DEFINITIONS = (
    ('mpp_rkvenc2.c', 'static int rkvenc_irq('),
    ('mpp_common.c', 'irqreturn_t mpp_dev_irq('),
    ('mpp_rkvenc2.c', 'static int rkvenc_core_probe('),
    ('mpp_rkvenc2.c', 'static int rkvenc_probe_default('),
)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, required=True)
    parser.add_argument('--work-dir', type=Path, default=Path('/dev/shm'))
    parser.add_argument('--baseline-only', action='store_true')
    args = parser.parse_args()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    source = args.source_root.resolve(strict=True)
    work = args.work_dir.resolve(strict=True)
    if not work.is_relative_to(Path('/dev/shm')):
        raise ValueError('Host harness must remain under /dev/shm')
    def git(*arguments):
        return subprocess.check_output(['git', '-C', str(source), *arguments], text=True).strip()
    if git('rev-parse', 'HEAD') != REVISION or git('status', '--porcelain', '--untracked-files=no'):
        raise ValueError('Requires clean pinned non-Android source')
    previous = tuple(p for p in builder.PATCHES if p.name != PATCH_NAME)
    if len(previous) != 7 or [p.name[:4] for p in previous] != [f'{n:04}' for n in range(1, 8)]:
        raise ValueError('Requires exactly the existing 0001-0007 baseline')
    candidate = builder.PATCH_DIRECTORY / PATCH_NAME
    harness = Path(__file__).with_name('mpp_encoder_irq_probe_test.c')
    sources = {name: source / builder.MODULE / name for name in ('mpp_common.c', 'mpp_rkvenc2.c')}
    paths = [Path(__file__), harness, Path(builder.__file__),
             Path(__file__).with_name('test_g17_opp_power.py'),
             PROJECT / 'chromium/scripts/compile_g17_candidate.py', *sources.values(), *previous]
    if not args.baseline_only:
        if tuple(builder.PATCHES) != previous + (candidate,):
            raise ValueError('Candidate must be the final production PATCHES entry')
        paths.append(candidate)
    inputs = {str(p): sha(p) for p in paths}
    output = Path(tempfile.mkdtemp(prefix='pen-mpp-irq-probe-', dir=work))
    stage = output / 'stage'
    module = stage / builder.MODULE
    shutil.copytree(source / builder.MODULE, module)
    receipt = dict(kind='actual-mpp-encoder-irq-publication', outcome='running', inputs=inputs,
                   source_root=str(source), revision=REVISION, output=str(output), results=[], builds={},
                   kernel_providers_mocked=True, mmio_fake_and_bounded=True,
                   powered_off_irq_safety_tested=False, dma_drain_tested=False,
                   stock_abi_accepted=False, module_load_accepted=False, hardware_accepted=False)
    print(str(output), file=sys.stderr, flush=True)

    def apply(patch):
        for flags in (['--check', '--whitespace=error-all'], ['--whitespace=error-all']):
            subprocess.run(['git', 'apply', *flags, str(patch)], cwd=stage, check=True, timeout=10)

    def run(label, cases, negative=False, mutation=None):
        texts = {name: (module / name).read_text() for name in sources}
        bodies = [function(texts[name], definition) for name, definition in DEFINITIONS]
        if mutation:
            path, missing = mutation
            index = 2 if path == 'core' else 3
            assignment = '\tenc->hw_info = to_rkvenc_info(mpp->var->hw_info);\n'
            body = bodies[index]
            if body.count(assignment) != 1:
                raise ValueError('Mutation metadata assignment must be unique')
            body = body.replace(assignment, '', 1)
            if not missing:
                needle = '\tmpp->session_max_buffers = RKVENC_SESSION_MAX_BUFFERS;\n'
                if body.count(needle) != 1:
                    raise ValueError('Mutation insertion must be unique')
                body = body.replace(needle, needle + assignment, 1)
            bodies[index] = body
        # Preserve both upstream copyright and SPDX notices with the extracted bodies.
        notices = [text[:text.index('#include')] for text in texts.values()]
        text = '\n'.join(notices + bodies)
        directory = output / label
        directory.mkdir()
        include = directory / 'mpp_irq_probe_functions.inc'
        include.write_text(text)
        binary = directory / 'irq-probe'
        command = ['cc', '-std=gnu11', '-O0', '-g', '-Wall', '-Wextra', '-Werror',
                   '-Wno-unused-parameter', '-fsanitize=address,undefined',
                   '-fno-omit-frame-pointer', '-fno-pie', '-no-pie', '-I' + str(directory),
                   str(harness), '-o', str(binary)]
        compiled = subprocess.run(command, capture_output=True, text=True, timeout=30)
        (directory / 'compile.log').write_text(compiled.stdout + compiled.stderr)
        compiled.check_returncode()
        receipt['builds'][label] = dict(command=command, functions_sha256=sha(include),
            binary_sha256=sha(binary), extracted_functions={definition: hashlib.sha256(body.encode()).hexdigest()
                for (_, definition), body in zip(DEFINITIONS, bodies)})
        for path, case in cases:
            done = subprocess.run([str(binary), path, case], capture_output=True, text=True, timeout=8,
                env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                         UBSAN_OPTIONS='halt_on_error=1'))
            row = dict(build=label, path=path, case=case, returncode=done.returncode,
                       stdout=done.stdout, stderr=done.stderr, negative_control=negative)
            receipt['results'].append(row)
            (directory / f'{path}-{case}.json').write_text(json.dumps(row, indent=2) + '\n')
            if negative:
                if done.returncode != 42 or done.stderr != CONTRACT or done.stdout:
                    raise RuntimeError('Old/mutated source must fail the specific prepublication contract: ' + str(row))
            elif done.returncode or done.stderr or done.stdout != 'PASS IRQ publication contract\n':
                raise RuntimeError('Actual-source harness failed: ' + str(row))

    try:
        for patch in previous:
            apply(patch)
        run('old-0007', [('default', 'normal'), ('core', 'normal')], negative=True)
        if not args.baseline_only:
            apply(candidate)
            cases = [(path, case) for path in ('default', 'core')
                     for case in ('normal', 'allocation', 'probe', 'irq', 'irq-defer', 'done', 'slice', 'handled')]
            cases += [('core', 'attach'), ('core', 'secondary')]
            run('fixed-0008', cases)
            for path in ('default', 'core'):
                run('mutation-late-' + path, [(path, 'normal')], negative=True, mutation=(path, False))
            run('mutation-missing-core', [('core', 'normal')], negative=True, mutation=('core', True))
        receipt['outcome'] = 'passed-baseline-contract' if args.baseline_only else 'passed'
    except Exception as error:
        receipt.update(outcome='failed', error=type(error).__name__ + ': ' + str(error))
        raise
    finally:
        receipt['inputs_unchanged'] = all(sha(Path(name)) == value for name, value in inputs.items())
        receipt['reference_clean'] = git('rev-parse', 'HEAD') == REVISION and not git('status', '--porcelain', '--untracked-files=no')
        receipt['staged_sources'] = {name: sha(module / name) for name in sources}
        if not receipt['inputs_unchanged'] or not receipt['reference_clean']:
            receipt.update(outcome='failed', error='Input/source changed during test')
        record = output / 'receipt.json'
        record.write_text(json.dumps(receipt, indent=2) + '\n')
        if not receipt['inputs_unchanged'] or not receipt['reference_clean']:
            raise RuntimeError('Input/source changed during test')
    print(json.dumps(dict(receipt=str(record), receipt_sha256=sha(record), outcome=receipt['outcome'],
                          scenarios=len(receipt['results']), module_load_accepted=False, hardware_accepted=False), indent=2))


if __name__ == '__main__':
    main()
