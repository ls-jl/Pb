# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Replay diagnostic-only changes; run the actual child traversal with sanitizers."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

PROJECT=Path(__file__).resolve().parents[2]
SOURCE=Path(os.environ.get('CHROMIUM_SOURCE','/srv/Pb-build/research/chromium/chromium-150'))
BASE='d3091a1912a6669eb7bf4afac17352c9c314b04d'
DIRECTORY='third_party/blink/renderer/core/paint/'
PATCH=PROJECT/'chromium/patches/0450-opt-in-fragment-paint-stage-trace.patch'
ORIGINALS={'box_fragment_painter.cc':'c83de3c2f15b602d97b8f523179854a15fb8c19dcd8c5285871b0af13d7971bb',
           'text_fragment_painter.cc':'de5c1b7dec4de80b8dba4128b16c7efaec288acb918188b61d033026367ad747',
           'replaced_painter.cc':'d5e554116d66812e876dd00bbfdde230220490ff9bfd78a6b64a60a5a0c1eeee'}
SCOPES=('Pen.FragmentLineBoxes','Pen.FragmentBlockChildren','Pen.FragmentText','Pen.FragmentReplaced')

def sha(data):return hashlib.sha256(data).hexdigest()
def method(text,name):
    matches=re.findall(r'^void BoxFragmentPainter::PaintBlockChildren\(.*?\n\}',text,re.S|re.M)
    assert len(matches)==1
    return matches[0].replace('BoxFragmentPainter',name)

def run():
    assert subprocess.check_output(['git','-C',str(SOURCE),'rev-parse','HEAD'],text=True).strip()==BASE
    originals={};scopes=[]
    pattern=r'^  TRACE_EVENT\(TRACE_DISABLED_BY_DEFAULT\("blink\.debug\.layout"\),\n              "(Pen\.Fragment\w+)", "phase", static_cast<int>\(paint_info.phase\)\);\n'
    for name,expected in ORIGINALS.items():
        original=subprocess.check_output(['git','-C',str(SOURCE),'show',BASE+':'+DIRECTORY+name],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
        assert sha(original)==expected;originals[name]=original.decode()
        current=(SOURCE/DIRECTORY/name).read_text()
        scopes.extend(re.findall(pattern,current,re.M))
        stripped=re.sub(pattern,'',current,flags=re.M).replace('#include "base/trace_event/trace_event.h"\n','')
        assert stripped==original.decode(),'Non-diagnostic painter change: '+name
    assert tuple(scopes)==SCOPES
    phase=subprocess.check_output(['git','-C',str(SOURCE),'show',BASE+':'+DIRECTORY+'paint_phase.h'],text=True)
    assert phase==(SOURCE/DIRECTORY/'paint_phase.h').read_text()
    enum=re.findall(r'enum class PaintPhase \{.*?\n\};',phase,re.S);assert len(enum)==1
    fixture=Path(__file__).with_name('fragment_paint_stage_fixture.cc')
    outcomes={}
    with tempfile.TemporaryDirectory(prefix='pen-fragment-source-') as temp:
        root=Path(temp)
        for name,text in originals.items():
            path=root/DIRECTORY/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text)
        subprocess.run(['git','apply','--check','--whitespace=error-all',str(PATCH)],cwd=root,check=True)
        subprocess.run(['git','apply','--whitespace=error-all',str(PATCH)],cwd=root,check=True)
        for name in originals:assert (root/DIRECTORY/name).read_bytes()==(SOURCE/DIRECTORY/name).read_bytes()
        template=fixture.read_text().replace('/* PAINT_PHASE_ENUM */',enum[0])
        template=template.replace('/* BASELINE_METHOD */',method(originals['box_fragment_painter.cc'],'BaselinePainter'))
        for mode,text in (('original',originals['box_fragment_painter.cc']),('patched',(SOURCE/DIRECTORY/'box_fragment_painter.cc').read_text())):
            path=root/'fixture.cc';binary=root/mode
            path.write_text(template.replace('/* CANDIDATE_METHOD */',method(text,'CandidatePainter')))
            subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',str(path),'-o',str(binary)],check=True,timeout=60)
            done=subprocess.run([str(binary)],capture_output=True,text=True,timeout=20,
                env={**os.environ,'ASAN_OPTIONS':'abort_on_error=1:detect_leaks=1','UBSAN_OPTIONS':'halt_on_error=1'})
            assert not done.stderr,done.stderr
            assert done.returncode==(5 if mode=='original' else 0),done.stdout
            assert ('REQUIRED_SCOPE_MISSING' if mode=='original' else 'cases=12288') in done.stdout
            outcomes[mode]={'exit':done.returncode,'stdout':done.stdout}
    return dict(kind='actual_fragment_paint_source',revision=BASE,originals=ORIGINALS,
        patch_sha256=sha(PATCH.read_bytes()),fixture_sha256=sha(fixture.read_bytes()),
        runner_sha256=sha(Path(__file__).read_bytes()),scopes=SCOPES,outcomes=outcomes,
        limits=['Only actual PaintBlockChildren executes with mocked fragment/storage/delegate/trace boundaries.',
                'All three whole files must strip to pinned original bytes; no whole-engine sanitizer or performance acceptance.'])

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path);args=parser.parse_args()
    if not SOURCE.is_dir():
        if args.output:raise ValueError('Pinned local source required')
        print('SKIP actual fragment source: no pinned local SDK/source')
    else:
        result=run()
        if args.output:
            with args.output.open('x') as out:json.dump(result,out,indent=2);out.write('\n')
        print(json.dumps(result,indent=2))
