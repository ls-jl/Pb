# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
"""Symbolize source-bound, intrusive native samples, not inferred CPU durations."""
import argparse
from collections import Counter
import json
from pathlib import Path
import subprocess

from native_thread_stacks import digest,text_segment,validate_samples


def symbolize(engine,addresses,symbolizer):
    requested=sorted(set(addresses));assert requested and len(requested)<=160*48
    result=subprocess.run([str(symbolizer),'--output-style=JSON','--no-inlines','--obj='+str(engine)],
        input=''.join(hex(n)+'\n' for n in requested),capture_output=True,text=True,check=True,timeout=60)
    rows=[json.loads(line) for line in result.stdout.splitlines() if line.strip()]
    assert len(rows)==len(requested)
    output={}
    for address,row in zip(requested,rows):
        assert int(row['Address'],16)==address and len(row['Symbol'])==1
        name=row['Symbol'][0]['FunctionName'];assert isinstance(name,str)
        output[address]=name if name not in ('','??') else '[unresolved engine text]'
    return output


def aggregate(samples,bias,names):
    leaf=Counter();inclusive=Counter();runnable=Counter();unwinds=Counter();collapsed=Counter()
    for sample in samples:
        unwinds[sample['unwind']]+=1;functions=[];previous=-1
        for frame in sample['pcs']:
            depth=frame['depth']
            if depth>previous+1:functions.append('[foreign/JIT/frameless gap]')
            address=int(frame['pc'],16)-bias-(4 if depth else 0)
            functions.append(names[address]);previous=depth
        if not functions:functions=['[no engine frame recovered]']
        if sample['pcs'] and sample['pcs'][0]['depth']==0:leaf[functions[0]]+=1
        else:leaf['[foreign/JIT/frameless current PC]']+=1
        for name in set(functions):
            inclusive[name]+=1
            if sample['pre_state']=='R':runnable[name]+=1
        collapsed[';'.join(reversed(functions))]+=1
    def ordered(counter):return [{'function':name,'samples':count} for name,count in counter.most_common()]
    return dict(samples=len(samples),pre_states=dict(Counter(s['pre_state'] for s in samples)),
        unwind_reasons=dict(unwinds),current_pc=ordered(leaf),inclusive=ordered(inclusive),runnable_inclusive=ordered(runnable),
        collapsed=[dict(stack=stack,samples=count) for stack,count in collapsed.most_common()],
        limits=['Counts of interrupted stack observations, not CPU percentages, exclusive time or per-frame timing.',
            'R includes runnable/descheduled tasks, not proof the CPU was executing at the sampling instant.',
            'Foreign/JIT/frameless/unresolved entries remain explicit; recursion is counted once per inclusive stack.'])


def aggregate_libc(samples,bias,names):
    categories=Counter();functions={};with_ancestors=0
    for row in samples:
        pc=row['library_current_pc']
        if pc is None:
            categories['engine' if any(f['depth']==0 for f in row['pcs']) else 'other_unknown']+=1
            continue
        categories['libc']+=1
        name=names[int(pc,16)-bias]
        entry=functions.setdefault(name,dict(function=name,samples=0,pre_states={}))
        entry['samples']+=1
        state=row['pre_state'];entry['pre_states'][state]=entry['pre_states'].get(state,0)+1
        with_ancestors+=bool(row['pcs'])
    return dict(observations=len(samples),current_categories=dict(categories),library_current_samples=categories['libc'],
        library_current_with_engine_ancestors=with_ancestors,
        functions=sorted(functions.values(),key=lambda r:-r['samples']),
        limits=['Current register PC only, not libc ancestor unwinding, CPU percentages or time attribution.',
            'Only size-bounded exported STT_FUNC intervals; aliases/overlaps remain explicit and hidden/IFUNC code unresolved.',
            'R is runnable, not proof of executing; S/D observations must not be called CPU cost.'])


def analyze(receipt_path,engine,symbolizer,libc=None):
    before=digest(engine);symbolizer_sha=digest(symbolizer)
    receipt=json.loads(receipt_path.read_text());assert receipt['restored'] and receipt['test_app_absent']
    assert receipt['outcome']=='verified-four-direction-native-gpu' and receipt['stack_probe']['stopped']
    assert receipt['stack_probe']['engine_sha256']==before
    trials=[t for m in receipt['modes'] for t in m.get('performance_checks',[]) if t.get('native_stacks')]
    assert len(trials)==1
    trial=trials[0];meta=trial['native_stacks'];assert meta['intrusive'] is True and meta['engine_sha256']==before
    path=receipt_path.parent/meta['file'];assert not path.is_symlink() and path.resolve().is_relative_to(receipt_path.parent.resolve())
    assert digest(path)==meta['sha256']
    raw=json.loads(path.read_text());segment=text_segment(engine);assert list(segment)==meta['code_segment']
    bias=meta['load_bias'];begin,end=(bias+n for n in segment)
    library_bounds=None;library=None
    if libc:
        from native_libc_symbols import verify_libc
        image=verify_libc(libc);library=meta['libc']
        assert library['image']==image and library['after_verified'] is True
        mapped=library['before'];assert mapped['path_sha256']==mapped['mapped_file_sha256']==image['sha256']
        assert (mapped['code_begin'],mapped['code_end'])==tuple(mapped['load_bias']+n for n in image['code_segment'])
        library_bounds=(mapped['code_begin'],mapped['code_end'])
    else:assert 'libc' not in meta,'Pass the exact libc explicitly for a version2 observation'
    samples=validate_samples(raw,meta['pid'],meta['birth'],begin,end,library_bounds)
    addresses=[int(f['pc'],16)-bias-(4 if f['depth'] else 0) for s in samples for f in s['pcs']]
    assert addresses,'No engine frame recovered; do not invent attribution'
    names=symbolize(engine,addresses,symbolizer)
    assert digest(engine)==before and digest(symbolizer)==symbolizer_sha
    result=dict(kind='intrusive_owned_renderer_native_stacks',receipt_sha256=digest(receipt_path),engine_sha256=before,
        symbolizer_sha256=symbolizer_sha,analysis_inputs={n:digest(Path(__file__).with_name(n)) for n in
            ('analyze_thread_stacks.py','native_thread_stacks.py','native_map_snapshot.py')},
        observation=meta,summary=aggregate(samples,bias,names),performance_accepted=False,full_goal_complete=False)
    if libc:
        from native_libc_symbols import bounded_names,exported_functions,verify_libc
        pcs=[int(s['library_current_pc'],16)-mapped['load_bias'] for s in samples if s['library_current_pc'] is not None]
        symbols=exported_functions(libc);assert verify_libc(libc)==image
        result['libc_attribution']=aggregate_libc(samples,mapped['load_bias'],bounded_names(pcs,symbols))
        result['libc_attribution']['exported_function_intervals']=len(symbols)
        result['analysis_inputs']['native_libc_symbols.py']=digest(Path(__file__).with_name('native_libc_symbols.py'))
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--receipt',required=True,type=Path)
    parser.add_argument('--engine',required=True,type=Path)
    parser.add_argument('--symbolizer',default=Path('/usr/bin/llvm-symbolizer-18'),type=Path)
    parser.add_argument('--libc',type=Path,help='Explicit exact mapped stock libc, only for opt-in version2 samples')
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args();result=analyze(args.receipt,args.engine,args.symbolizer,args.libc)
    with args.output.open('x') as stream:json.dump(result,stream,indent=2)
    print(json.dumps({k:v for k,v in result['summary'].items() if k not in ('collapsed',)},indent=2))
