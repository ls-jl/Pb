# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Compile actual pinned PaintController search methods, not a search model."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import subprocess
import tempfile

PROJECT=Path(__file__).resolve().parents[2]
SOURCE=Path(os.environ.get('CHROMIUM_SOURCE','/srv/Pb-build/research/chromium/chromium-150'))
UNIT='third_party/blink/renderer/platform/graphics/paint/paint_controller.cc'
REGISTRY='base/trace_event/builtin_categories.h'
BASE='d3091a1912a6669eb7bf4afac17352c9c314b04d'
ORIGINAL_SHA='1bb26ae41c2d1e80259e8c9548698282125db278cfafa9361ff19b1b1d1bb919'
PATCH=PROJECT/'chromium/patches/0410-skip-indexed-paint-cache-tombstones.patch'
TRACE_PATCH=PROJECT/'chromium/patches/0430-opt-in-paint-cache-search-trace.patch'
METHODS=('FindItemFromIdIndexMap','AddToIdIndexMap','FindCachedItem',
    'FindOutOfOrderCachedItemForward','UseCachedSubsequenceIfPossible')


def extract(text,name):
    pattern=r'^(?:wtf_size_t|void|bool) PaintController::'+re.escape(name)+r'\([^\n]*(?:\n[^\n]*)*?\n\}'
    found=re.findall(pattern,text,re.M)
    assert len(found)==1,'Unknown/multiple production method boundary: '+name
    return found[0]


def run():
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    assert subprocess.check_output(['git','-C',str(SOURCE),'rev-parse','HEAD'],text=True).strip()==BASE
    baseline=subprocess.check_output(['git','-C',str(SOURCE),'show',BASE+':'+UNIT],
        env={**os.environ,'GIT_NO_LAZY_FETCH':'1'},text=True)
    assert hashlib.sha256(baseline.encode()).hexdigest()==ORIGINAL_SHA
    candidate=(SOURCE/UNIT).read_text()
    template=Path(__file__).with_name('paint_cache_scan_fixture.cc').read_text()
    before={name:extract(baseline,name) for name in METHODS}
    after={name:extract(candidate,name) for name in METHODS}
    for name in METHODS:
        if name!='FindOutOfOrderCachedItemForward':assert before[name]==after[name]
    harness=Path(__file__).with_name('paint_cache_scan_fixture.cc')
    compiler=Path(shutil.which('c++')).resolve(strict=True)
    outcomes={}
    with tempfile.TemporaryDirectory(prefix='pen-paint-cache-') as directory:
        temp=Path(directory);unit=temp/UNIT;unit.parent.mkdir(parents=True);unit.write_text(baseline)
        registry=temp/REGISTRY;registry.parent.mkdir(parents=True)
        registry.write_bytes(subprocess.check_output(['git','-C',str(SOURCE),'show',BASE+':'+REGISTRY],
            env={**os.environ,'GIT_NO_LAZY_FETCH':'1'}))
        subprocess.run(['git','apply','--check','--whitespace=error-all',str(PATCH)],cwd=temp,check=True)
        subprocess.run(['git','apply','--whitespace=error-all',str(PATCH)],cwd=temp,check=True)
        untraced={name:extract(unit.read_text(),name) for name in METHODS}
        subprocess.run(['git','apply','--check','--whitespace=error-all',str(TRACE_PATCH)],cwd=temp,check=True)
        subprocess.run(['git','apply','--whitespace=error-all',str(TRACE_PATCH)],cwd=temp,check=True)
        assert unit.read_text()==candidate,'Production source differs from replayed patch'
        assert registry.read_bytes()==(SOURCE/REGISTRY).read_bytes(),'Trace category registry differs from replayed patch'
        for mode,methods in (('original',before),('untraced',untraced),('patched',after)):
            code=template.replace('/* BASELINE_FUNCTIONS */','\n'.join(before.values()).replace('PaintController::','BaselineController::'))
            code=code.replace('/* CANDIDATE_FUNCTIONS */','\n'.join(methods.values()).replace('PaintController::','CandidateController::'))
            source=temp/'test.cc';binary=temp/('test-'+mode);source.write_text(code)
            command=[str(compiler),'-std=c++17','-O1','-g','-Wall','-Wextra','-Werror','-Wno-unused-parameter',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',str(source),'-o',str(binary)]
            subprocess.run(command,check=True,capture_output=True,timeout=60)
            result=subprocess.run([str(binary)],env={**os.environ,'ASAN_OPTIONS':'abort_on_error=1:detect_leaks=1',
                'UBSAN_OPTIONS':'halt_on_error=1'},capture_output=True,text=True,timeout=30)
            if mode=='original':
                assert result.returncode==-signal.SIGABRT and 'candidate_reads <= 2049u + 128u' in result.stderr,result.stderr
                assert 'reused_subsequence reads baseline=262273 candidate=262273' in result.stdout
            elif mode=='untraced':
                assert result.returncode==-signal.SIGABRT and 'cache_trace_events.size() == 3' in result.stderr,result.stderr
                assert 'candidate=2177' in result.stdout
            else:
                if result.returncode:print(result.stderr,end='')
                result.check_returncode();assert not result.stderr
                assert 'baseline=262272 candidate=2176' in result.stdout and 'requests=300000' in result.stdout
                assert 'reused_subsequence reads baseline=262273 candidate=2177' in result.stdout
                assert 'actual-source cache diagnostics: found, miss, empty, indexed and disabled passed' in result.stdout
            outcomes[mode]={'returncode':result.returncode,'stdout':result.stdout,'expected_failure':mode!='patched'}
    return dict(kind='actual_paint_cache_search_source_test',revision=BASE,
        original_sha256=hashlib.sha256(baseline.encode()).hexdigest(),
        candidate_sha256=hashlib.sha256(candidate.encode()).hexdigest(),methods=list(METHODS),
        compared_requests=300000,boundaries_mocked=['display items/list','ID-index map',
            'paint chunks/subsequence map','subsequence move storage','client validity/runtime feature','Perfetto trace emission'],
        production_subsequence_caller=True,whole_blink_test=False,
        outcomes=outcomes,patch_sha256=hashlib.sha256(PATCH.read_bytes()).hexdigest(),
        trace_patch_sha256=hashlib.sha256(TRACE_PATCH.read_bytes()).hexdigest(),
        harness_sha256=hashlib.sha256(harness.read_bytes()).hexdigest(),
        runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        compiler_sha256=hashlib.sha256(compiler.read_bytes()).hexdigest())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path);args=parser.parse_args()
    if not SOURCE.is_dir():
        if args.output:raise ValueError('Pinned Chromium source required')
        print('SKIP actual Paint cache source test: provide CHROMIUM_SOURCE; no download')
    else:
        result=run()
        if args.output:
            with args.output.open('x') as file:json.dump(result,file,indent=2);file.write('\n')
        print(json.dumps(result,indent=2))
