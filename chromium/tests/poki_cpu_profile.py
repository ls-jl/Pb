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
"""Low-rate, explicit CPU attribution with anonymized frames and native clocks."""
from collections import Counter
import hashlib
import json
import math
import os
from pathlib import Path
import re
import time

SPECIAL={'(root)':'root','(idle)':'idle','(program)':'unresolved_program',
    '(garbage collector)':'gc'}
WEBGL_NAMES=frozenset(('drawArrays','drawElements','drawArraysInstanced','drawElementsInstanced',
    'drawRangeElements','bufferData','bufferSubData','texImage2D','texSubImage2D','readPixels',
    'getParameter','uniformMatrix4fv','flush','finish'))
PHYSICS_NAMES=frozenset(('stepSimulation','_emscripten_bind_btDiscreteDynamicsWorld_stepSimulation_3'))


def integer(value,low=0):
    assert type(value) is int and low<=value<=2**63-1
    return value


def protocol_us(value):
    # V8's inspector serializes its integral microsecond clock as a protocol
    # double. Preserve the integer value, not a guessed/clamped timestamp.
    assert type(value) in (int,float) and math.isfinite(value) and value==int(value)
    return integer(int(value))


def observer_script(client,object_id):
    assert type(object_id) is str and 0<len(object_id)<=256
    reply=client.call('Runtime.getProperties',dict(objectId=object_id,ownProperties=True,
        accessorPropertiesOnly=False,generatePreview=False))
    assert not reply.get('exceptionDetails'),'Observer function no longer exists'
    matches=[p['value'] for p in reply.get('internalProperties',[]) if p.get('name')=='[[FunctionLocation]]']
    assert len(matches)==1 and matches[0].get('subtype')=='internal#location'
    location=matches[0].get('value');assert type(location) is dict
    script=location.get('scriptId')
    assert type(script) is str and re.fullmatch('[1-9][0-9]{0,15}',script)
    integer(location.get('lineNumber'));integer(location.get('columnNumber'))
    return script


def sanitize(profile,session,renderer_pid,observer_id):
    assert re.fullmatch('[0-9a-f]{32}',session)
    integer(renderer_pid,2)
    assert type(observer_id) is str and re.fullmatch('[1-9][0-9]{0,15}',observer_id)
    assert type(profile) is dict
    start=protocol_us(profile.get('startTime'));end=protocol_us(profile.get('endTime'))
    assert start<end
    assert end-start<=35_000_000,'CPU profile exceeded the short diagnostic budget'
    nodes=profile.get('nodes');samples=profile.get('samples');deltas=profile.get('timeDeltas')
    assert type(nodes) is list and 0<len(nodes)<=50000
    assert type(samples) is type(deltas) is list and 0<len(samples)==len(deltas)<=10000
    output=[];seen=set();parents={}
    for node in nodes:
        identity=integer(node.get('id'),1)
        assert identity not in seen;seen.add(identity)
        frame=node.get('callFrame');assert type(frame) is dict
        name,url,script=(frame.get(k) for k in ('functionName','url','scriptId'))
        assert type(name) is type(url) is type(script) is str and len(name)<=4096 and len(url)<=8192
        # CpuProfileNode::GetScriptId is an int and the inspector uses
        # String16::fromInteger, including nonpositive unresolved/native IDs.
        assert re.fullmatch(r'(?:0|[1-9][0-9]{0,9}|-[1-9][0-9]{0,9})',script) and -2**31<=int(script)<2**31
        line=integer(frame.get('lineNumber'),-1);column=integer(frame.get('columnNumber'),-1)
        hint='physics_name_hint' if name in PHYSICS_NAMES else 'webgl_api_name_hint' if name in WEBGL_NAMES else \
            'wasm_url_hint' if url.startswith('wasm://') else 'unresolved_frame' if int(script)<=0 else 'script_unclassified'
        kind='observer' if script==observer_id else SPECIAL.get(name,hint)
        # No URL, source text, arbitrary frame name or line table is persisted.
        # Hashes distinguish nodes in this capture, not stable user identities.
        token=hashlib.sha256(json.dumps([script,line,column,name],separators=(',',':')).encode()).hexdigest()
        children=node.get('children',[]);assert type(children) is list
        assert len(children)==len(set(children))
        for child in children:
            integer(child,1);assert child not in parents and child!=identity
            parents[child]=identity
        output.append(dict(id=identity,kind=kind,frame_sha256=token,children=children))
    assert set(parents)<=seen
    roots=seen-set(parents);assert len(roots)==1
    by_id={n['id']:n for n in output};root=next(iter(roots))
    assert by_id[root]['kind']=='root'
    visited=set();pending=[(root,0)]
    while pending:
        node,depth=pending.pop();assert node not in visited and depth<1024;visited.add(node)
        pending.extend((child,depth+1) for child in by_id[node]['children'])
    assert visited==seen,'Disconnected/cyclic CPU profile tree'
    stamp=start
    for node,delta in zip(samples,deltas):
        assert integer(node,1) in seen
        stamp+=integer(delta);assert stamp<=end,'CPU sample timestamp outside the profile'
    return dict(version=2,session=session,renderer_pid=renderer_pid,start_us=start,end_us=end,
        sampling_interval_us=10000,nodes=output,samples=samples,time_deltas_us=deltas,
        tail_unobserved_us=end-stamp,raw_retained=False,performance_accepted=False)


def sample_rows(value):
    nodes={n['id']:n for n in value['nodes']};parents={c:n['id'] for n in value['nodes'] for c in n['children']}
    stamp=value['start_us'];result=[]
    for node,delta in zip(value['samples'],value['time_deltas_us']):
        stamp+=delta;chain=[];current=node
        while current is not None:
            assert len(chain)<1024,'Excessive CPU profile depth'
            chain.append(nodes[current]['kind']);current=parents.get(current)
        kind=next((name+'_chain' for name in ('observer','physics_name_hint','webgl_api_name_hint','wasm_url_hint')
            if name in chain),nodes[node]['kind'])
        result.append(dict(at_us=stamp,preceding_interval_us=delta,node=node,kind=kind))
    return result


def summarize(value,begin_us=None,end_us=None):
    begin=value['start_us'] if begin_us is None else begin_us
    end=value['end_us'] if end_us is None else end_us
    assert value['start_us']<=begin<end<=value['end_us']
    rows=[r for r in sample_rows(value) if begin<=r['at_us']<=end]
    counts=Counter(r['kind'] for r in rows)
    return dict(samples=len(rows),by_kind=dict(counts),interval_us=[begin,end],
        observer_nodes_present=any(n['kind']=='observer' for n in value['nodes']),
        initial_unobserved_us=value['time_deltas_us'][0],
        max_post_first_interval_us=max(value['time_deltas_us'][1:],default=None),
        tail_unobserved_us=value['tail_unobserved_us'],
        limits=['Sample points and preceding intervals are not exclusive CPU durations or causal stacks.',
            'Observer attribution follows an exact function ScriptID in the retained observer session, including called helpers.',
            'wasm_url_hint is only a URL-scheme hint; unresolved_program is not proof of native or GPU work.',
            'Physics/WebGL function-name hints are not verified API bindings or proof of exclusive physics/GPU work.',
            'Unclassified scripts may be JS or Wasm and can belong to any frame in the Renderer, not only game logic.',
            'CPU profiling is diagnostic overhead, never a performance acceptance window.'])


class PokiCPUProfile:
    def __init__(self,client,path,session,renderer_pid,observer_id,guard,native_clock):
        self.client=client;self.path=Path(path);self.session=session;self.pid=renderer_pid;self.observer_id=observer_id
        self.guard=guard;self.clock=native_clock;self.enabled=False;self.active=False;self.closed=False;self.started=None
        self.brackets={};self.receipt=None
        try:
            assert self.path.parent.is_dir() and not self.path.exists() and not self.path.is_symlink()
            assert re.fullmatch('[0-9a-f]{32}',session)
            integer(renderer_pid,2)
            assert type(observer_id) is str and re.fullmatch('[1-9][0-9]{0,15}',observer_id)
            guard()
        except BaseException:self.close();raise

    def start(self):
        assert not self.closed and self.started is None
        self.guard()
        try:
            self.client.call('Profiler.enable');self.enabled=True
            self.client.call('Profiler.setSamplingInterval',dict(interval=10000))
            before=integer(self.clock(),1)
            self.client.call('Profiler.start');self.active=True;self.started=time.monotonic()
            after=integer(self.clock(),before)
            self.brackets['begin']=[before,after]
        except BaseException:self.close();raise

    def finish(self):
        assert self.active and not self.closed
        try:
            assert 0<=time.monotonic()-self.started<=30,'CPU profile missed its short stop budget'
            self.guard();before=integer(self.clock(),1)
            profile=self.client.call('Profiler.stop')['profile'];self.active=False
            after=integer(self.clock(),before);self.brackets['end']=[before,after]
            self.guard()
            value=sanitize(profile,self.session,self.pid,self.observer_id)
            low=max(self.brackets[k][0]-value[field]*1000 for k,field in (('begin','start_us'),('end','end_us')))
            high=min(self.brackets[k][1]-value[field]*1000 for k,field in (('begin','start_us'),('end','end_us')))
            assert low<=high,'CPU/native clocks cannot be consistently aligned'
            value.update(native_marker_brackets=self.brackets,native_offset_bounds_ns=[low,high])
            analysis=summarize(value)
            encoded=(json.dumps(value,separators=(',',':'))+'\n').encode()
            fd=os.open(self.path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
            with os.fdopen(fd,'wb') as stream:stream.write(encoded)
            self.receipt=dict(file=self.path.name,sha256=hashlib.sha256(encoded).hexdigest(),bytes=len(encoded),
                summary=analysis,sampling_interval_us=10000,performance_accepted=False,
                native_offset_uncertainty_ns=high-low,raw_retained=False)
            return self.receipt
        finally:self.close()

    def close(self):
        if self.closed:return
        try:
            if self.active:
                try:self.client.call('Profiler.stop')
                except Exception:pass
            if self.enabled:self.client.call('Profiler.disable')
        finally:self.active=False;self.closed=True;self.client.close()
