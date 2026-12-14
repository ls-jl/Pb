# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Replay opt-in diagnostics and compile actual painter methods with sanitizers."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import subprocess
import tempfile

PROJECT=Path(__file__).resolve().parents[2]
SOURCE=Path(os.environ.get('CHROMIUM_SOURCE','/srv/Pb-build/research/chromium/chromium-150'))
BASE='d3091a1912a6669eb7bf4afac17352c9c314b04d'
UNIT='third_party/blink/renderer/core/paint/paint_layer_painter.cc'
PHASE_UNIT='third_party/blink/renderer/core/paint/paint_phase.h'
PATCH=PROJECT/'chromium/patches/0440-opt-in-paint-layer-stage-trace.patch'
ORIGINAL_SHA='bffd704d13699d5d427180910be3b70af5cd6b9b536b5f0d03c307b5b945be7e'
SCOPES=('Pen.PaintLayer','Pen.PaintLayerCull','Pen.PaintLayerSubsequence','Pen.PaintLayerChildren','Pen.PaintLayerPhase')

def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def methods(text,klass):
    output=[]
    for name in ('PaintWithPhase','PaintForegroundPhases'):
        found=re.findall(r'^void PaintLayerPainter::'+name+r'\([^\n]*(?:\n[^\n]*)*?\n\}',text,re.M)
        assert len(found)==1,'Ambiguous actual painter method: '+name
        output.append(found[0].replace('PaintLayerPainter::',klass+'::'))
    return '\n'.join(output)

def run():
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))
    assert subprocess.check_output(['git','-C',str(SOURCE),'rev-parse','HEAD'],text=True).strip()==BASE
    before=subprocess.check_output(['git','-C',str(SOURCE),'show',BASE+':'+UNIT],
        env={**os.environ,'GIT_NO_LAZY_FETCH':'1'},text=True)
    assert hashlib.sha256(before.encode()).hexdigest()==ORIGINAL_SHA
    current=(SOURCE/UNIT).read_text()
    pattern=r'^[ ]+TRACE_EVENT\(TRACE_DISABLED_BY_DEFAULT\("blink\.debug"\),\s*"(Pen\.PaintLayer\w*)"(?:, "phase", static_cast<int>\(phase\))?\);\n'
    found=re.findall(pattern,current,re.M)
    assert tuple(found)==SCOPES,'Unexpected scope, duplicate or additional diagnostic argument'
    assert re.sub(pattern,'',current,flags=re.M)==before,'Non-diagnostic painter behavior changed'
    fixture=Path(__file__).with_name('paint_layer_stage_fixture.cc')
    phase_source=subprocess.check_output(['git','-C',str(SOURCE),'show',BASE+':'+PHASE_UNIT],
        env={**os.environ,'GIT_NO_LAZY_FETCH':'1'},text=True)
    assert phase_source==(SOURCE/PHASE_UNIT).read_text(),'Unmatched production phase enum'
    enums=re.findall(r'enum class PaintPhase \{.*?\n\};',phase_source,re.S)
    assert len(enums)==1
    template=fixture.read_text().replace('/* PAINT_PHASE_ENUM */',enums[0]);outcomes={}
    with tempfile.TemporaryDirectory(prefix='pen-paint-layer-') as directory:
        root=Path(directory);unit=root/UNIT;unit.parent.mkdir(parents=True);unit.write_text(before)
        subprocess.run(['git','apply','--check','--whitespace=error-all',str(PATCH)],cwd=root,check=True)
        subprocess.run(['git','apply','--whitespace=error-all',str(PATCH)],cwd=root,check=True)
        assert unit.read_text()==current,'Patched engine source differs from replay'
        for mode,source in (('original',before),('patched',current)):
            code=template.replace('/* BASELINE_METHODS */',methods(before,'BaselinePainter'))
            code=code.replace('/* CANDIDATE_METHODS */',methods(source,'CandidatePainter'))
            path=root/'test.cc';binary=root/('test-'+mode);path.write_text(code)
            built=subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror','-Wno-unused-parameter',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',str(path),'-o',str(binary)],text=True,capture_output=True,timeout=60)
            assert built.returncode==0,built.stderr
            result=subprocess.run([str(binary)],capture_output=True,text=True,timeout=20,
                env={**os.environ,'ASAN_OPTIONS':'abort_on_error=1:detect_leaks=1','UBSAN_OPTIONS':'halt_on_error=1'})
            if mode=='original':assert result.returncode==-signal.SIGABRT and 'trace_phases==' in result.stderr,result.stderr
            else:
                result.check_returncode();assert not result.stderr
            outcomes[mode]=dict(returncode=result.returncode,stdout=result.stdout,expected_failure=mode=='original')
    return dict(kind='actual_paint_layer_stage_source_test',revision=BASE,original_sha256=ORIGINAL_SHA,
        candidate_sha256=digest(SOURCE/UNIT),patch_sha256=digest(PATCH),fixture_sha256=digest(fixture),
        phase_source_sha256=digest(SOURCE/PHASE_UNIT),
        runner_sha256=digest(Path(__file__)),scopes=SCOPES,outcomes=outcomes,
        whole_engine_sanitized=False,hardware_accepted=False,performance_accepted=False,
        boundaries=['layout/fragments','paint recording','trace emission'],
        limits=['Only actual PaintWithPhase/ForegroundPhases methods execute; whole-file diagnostic-only equivalence is checked separately.',
            'Disabled-by-default existing category; no text, object IDs, URLs, refresh or paint-policy changes.'])

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',type=Path);args=parser.parse_args()
    if not SOURCE.is_dir():
        if args.output:raise ValueError('Pinned source required')
        print('SKIP actual paint-layer source test: provide CHROMIUM_SOURCE; no download')
    else:
        result=run()
        if args.output:
            with args.output.open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
        print(json.dumps(result,indent=2))
