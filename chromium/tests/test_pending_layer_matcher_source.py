# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute actual pinned matching code with controlled storage, not a model."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

PROJECT = Path(__file__).resolve().parents[2]
SOURCE = Path(os.environ.get('CHROMIUM_SOURCE', '/srv/Pb-build/research/chromium/chromium-150'))
BASE = 'd3091a1912a6669eb7bf4afac17352c9c314b04d'
UNIT = 'third_party/blink/renderer/platform/graphics/compositing/paint_artifact_compositor.cc'
ORIGINAL_SHA = '7ec2ad537e5671d7e67ef5c7f5476e02951c6963898af1a201fc99a8bf29f509'
PATCH = PROJECT / 'chromium/patches/0530-index-out-of-order-pending-layers.patch'


def block(text, prefix):
    start = text.index(prefix)
    begin = text.index('{', start)
    depth = 1
    end = begin + 1
    while depth:
        depth += (text[end] == '{') - (text[end] == '}')
        end += 1
    return text[start:end]


def run():
    def original(unit):
        return subprocess.check_output(['git','-C',str(SOURCE),'show',BASE+':'+unit],
            env={**os.environ,'GIT_NO_LAZY_FETCH':'1'},text=True)
    assert subprocess.check_output(['git','-C',str(SOURCE),'rev-parse','HEAD'],text=True).strip() == BASE
    before = original(UNIT)
    assert hashlib.sha256(before.encode()).hexdigest() == ORIGINAL_SHA
    chunk = original('third_party/blink/renderer/platform/graphics/paint/paint_chunk.h')
    layer = original('third_party/blink/renderer/platform/graphics/compositing/pending_layer.cc')
    header = original('third_party/blink/renderer/platform/graphics/compositing/pending_layer.h')
    for name, text, prefixes in (
        ('third_party/blink/renderer/platform/graphics/paint/paint_chunk.h', chunk,
         ('bool Matches(const PaintChunk& old) const', 'bool CanMatchOldChunk() const', 'bool Matches(const Id& other_id) const')),
        ('third_party/blink/renderer/platform/graphics/compositing/pending_layer.cc', layer, ('bool PendingLayer::Matches(',)),
        ('third_party/blink/renderer/platform/graphics/compositing/pending_layer.h', header, ('static bool RequiresOwnLayer(',)),
    ):
        actual = (SOURCE/name).read_text()
        assert all(block(actual, prefix) == block(text, prefix) for prefix in prefixes), 'Matching predicate changed: '+name
    template = Path(__file__).with_name('pending_layer_matcher_fixture.cc').read_text()
    common = template.replace('/* CHUNK_METHODS */','\n'.join(block(chunk,prefix) for prefix in (
        'bool Matches(const PaintChunk& old) const', 'bool CanMatchOldChunk() const', 'bool Matches(const Id& other_id) const')))
    common = common.replace('/* LAYER_MATCHES */',block(layer,'bool PendingLayer::Matches('))
    common = common.replace('/* REQUIRES_OWN_LAYER */',block(header,'static bool RequiresOwnLayer('))
    prefix = 'class PaintArtifactCompositor::OldPendingLayerMatcher'
    baseline = block(before,prefix)+';'
    common = common.replace('/* REFERENCE_MATCHER */',baseline.replace('PaintArtifactCompositor::','ReferenceCompositor::'))
    compiler = Path(shutil.which('c++')).resolve(strict=True)
    outcomes = {}
    with tempfile.TemporaryDirectory(prefix='pen-pending-layer-') as directory:
        temp = Path(directory)
        unit = temp / UNIT
        unit.parent.mkdir(parents=True)
        unit.write_text(before)
        subprocess.run(['git','apply','--check','--whitespace=error-all',str(PATCH)],cwd=temp,check=True)
        subprocess.run(['git','apply','--whitespace=error-all',str(PATCH)],cwd=temp,check=True)
        after = unit.read_text()
        # Before staging, only the pristine original is allowed. After staging,
        # the production unit must equal this exact patch replay byte-for-byte.
        assert (SOURCE/UNIT).read_text() in (before,after)
        patched = block(after,prefix)+';'
        for mode,implementation in (('original',baseline),('patched',patched)):
            code = common.replace('/* CANDIDATE_MATCHER */',implementation.replace('PaintArtifactCompositor::','CandidateCompositor::'))
            source = temp/'fixture.cc';binary = temp/('fixture-'+mode)
            source.write_text(code)
            subprocess.run([str(compiler),'-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',str(source),'-o',str(binary)],
                check=True,capture_output=True,timeout=60)
            result = subprocess.run([str(binary)],text=True,capture_output=True,timeout=60,
                env={**os.environ,'ASAN_OPTIONS':'abort_on_error=1:detect_leaks=1','UBSAN_OPTIONS':'halt_on_error=1'})
            assert not result.stderr,result.stderr
            if mode == 'original':
                assert result.returncode == 6 and 'baseline=16777216 candidate=16777216 inserts=0' in result.stdout
            else:
                result.check_returncode()
                assert 'baseline=16777216 candidate=12287 inserts=2048' in result.stdout,result.stdout
                assert 'sequential no-index cases passed' in result.stdout
            outcomes[mode] = dict(returncode=result.returncode,stdout=result.stdout,expected_failure=mode=='original')
    return dict(kind='actual_pending_layer_matcher_source_test',revision=BASE,
        original_sha256=ORIGINAL_SHA,patched_sha256=hashlib.sha256(after.encode()).hexdigest(),
        patch_sha256=hashlib.sha256(PATCH.read_bytes()).hexdigest(),
        harness_sha256=hashlib.sha256(template.encode()).hexdigest(),
        runner_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        boundaries_mocked=['WTF vectors/hash storage and layer resources','checked span storage','outer compositor and allocation annotations'],
        actual_predicates=['PendingLayer::Matches','PendingLayer::RequiresOwnLayer','PaintChunk::Matches/CanMatchOldChunk'],
        whole_blink_sanitized=False,device_performance_accepted=False,outcomes=outcomes)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path)
    args = parser.parse_args()
    if not SOURCE.is_dir():
        if args.output:raise ValueError('Pinned Chromium source required')
        print('SKIP actual pending-layer matcher: provide CHROMIUM_SOURCE; no download')
    else:
        result = run()
        if args.output:
            with args.output.open('x') as file:json.dump(result,file,indent=2);file.write('\n')
        print(json.dumps(result,indent=2))
