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
"""Explicit, intrusive diagnostic of an owned Renderer; never a timing benchmark."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import struct
import subprocess

from native_map_snapshot import read_snapshot
from native_process_sample import stat_identity
from remote_shell import checked_shell


def digest(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def text_segment(engine):
    with Path(engine).open('rb') as stream:
        header=stream.read(64)
        assert len(header)==64 and header[:6]==b'\x7fELF\x02\x01'
        kind,machine=struct.unpack_from('<HH',header,16);assert kind==3 and machine==183
        offset=struct.unpack_from('<Q',header,32)[0]
        size,count=struct.unpack_from('<HH',header,54);assert size==56 and 1<=count<=64
        stream.seek(offset);programs=stream.read(size*count);assert len(programs)==size*count
        stream.seek(0,2);file_size=stream.tell()
    loads=[struct.unpack_from('<IIQQQQQQ',programs,i*size) for i in range(count)]
    loads=[p for p in loads if p[0]==1];assert loads and loads[0][2]==loads[0][3]==0
    assert all(p[2]+p[5]<=file_size and p[5]<=p[6] for p in loads)
    code=[p for p in loads if p[1]&1];assert len(code)==1 and code[0][5]==code[0][6]>0
    return code[0][3],code[0][3]+code[0][6]


def image_bounds(value,executable,segment):
    mappings=[row for row in value['mappings'] if bytes.fromhex(row['path_hex']).decode('utf-8','surrogateescape')==executable]
    assert len(mappings)>=3,'Missing complete native image mappings'
    bias=min(int(row['start'],16) for row in mappings)
    begin,end=(bias+n for n in segment)
    assert any(int(row['start'],16)<=begin<end<=int(row['end'],16) for row in mappings),'ELF text segment is not completely mapped'
    return bias,begin,end


def validate_samples(value,pid,birth,begin,end,library_bounds=None,process_type='renderer',link_register=False):
    assert process_type in ('renderer','gpu-process'),'Unsupported explicitly selected process role'
    assert type(link_register) is bool and (not link_register or process_type=='gpu-process')
    fields={'version','complete','pid','birth','period_ms','code_begin','code_end','samples'}
    if process_type=='gpu-process':
        fields.add('process_type')
        assert value.get('process_type')==process_type,'GPU sample role mismatch'
    if library_bounds:
        low,high=library_bounds
        assert 4096<=low<high and high-low<=64*1024*1024 and not (low<end and begin<high)
        fields|={'library_begin','library_end'}
        assert (value['library_begin'],value['library_end'])==(str(low),str(high))
    assert set(value)==fields
    expected_version=(2 if library_bounds else 1)+(2 if process_type=='gpu-process' else 0)+(2 if link_register else 0)
    assert type(value['version']) is int and value['version']==expected_version and value['complete'] is True
    assert type(value['pid']) is int and value['pid']==int(pid) and value['birth']==str(birth)
    assert type(value['period_ms']) is int and value['period_ms']==50
    assert value['code_begin']==str(begin) and value['code_end']==str(end)
    samples=value['samples'];assert isinstance(samples,list) and len(samples)==160
    previous=0
    for sample in samples:
        fields={'began_ns','stopped_ns','finished_ns','pre_state','unwind','foreign','pcs'}
        if library_bounds:fields.add('library_current_pc')
        if link_register:fields.add('code_link_pc')
        assert set(sample)==fields
        assert all(type(sample[k]) is int and sample[k]>0 for k in ('began_ns','stopped_ns','finished_ns'))
        assert previous<sample['began_ns']<=sample['stopped_ns']<=sample['finished_ns'];previous=sample['finished_ns']
        assert sample['finished_ns']-sample['began_ns']<=100000000,'Observer excessively stalled the thread'
        assert sample['pre_state'] in ('R','S','D','I')
        assert sample['unwind'] in ('end','depth_limit','invalid_frame_pointer','unavailable_frame_memory','nonincreasing_frame_pointer')
        assert type(sample['foreign']) is int and 0<=sample['foreign']<=48
        assert isinstance(sample['pcs'],list) and len(sample['pcs'])+sample['foreign'] in range(1,49)
        depth=-1
        for frame in sample['pcs']:
            assert set(frame)=={'pc','depth'} and isinstance(frame['pc'],str) and re.fullmatch('[0-9a-f]{16}',frame['pc'])
            assert begin<=int(frame['pc'],16)<end and type(frame['depth']) is int and depth<frame['depth']<48
            depth=frame['depth']
        if library_bounds and sample['library_current_pc'] is not None:
            pc=sample['library_current_pc']
            assert isinstance(pc,str) and re.fullmatch('[0-9a-f]{16}',pc) and low<=int(pc,16)<high
            assert sample['foreign']>=1 and not any(f['depth']==0 for f in sample['pcs'])
        if link_register and sample['code_link_pc'] is not None:
            pc=sample['code_link_pc']
            assert isinstance(pc,str) and re.fullmatch('[0-9a-f]{16}',pc)
            assert begin+4<=int(pc,16)<end and int(pc,16)%4==0
    assert 7000000000<samples[-1]['began_ns']-samples[0]['began_ns']<10000000000
    return samples


def build_probe(project,output):
    source=Path(project)/'tools/diagnostics/pen_thread_stacks.c';binary=Path(output)/'thread-stacks'
    assert not binary.exists() and not binary.is_symlink();before=digest(source)
    command=['clang-18','--target=aarch64-linux-gnu','--sysroot=/srv/Pb-build/sdk/debian12-arm64',
        '-fuse-ld=lld-18','-std=c11','-O2','-Wall','-Wextra','-Werror',str(source),'-o',str(binary)]
    subprocess.run(command,check=True,timeout=60)
    subprocess.run(['node',str(Path(project)/'scripts/verify_elf_abi.mjs'),str(binary)],check=True,timeout=30)
    assert digest(source)==before
    return binary,dict(source_sha256=before,binary_sha256=digest(binary),adapter_sha256=digest(__file__),command=command,
        intrusive=True,one_owned_renderer_thread_only=True,samples=160,period_ms=50,performance_accepted=False)


class ThreadStacks:
    def __init__(self,serial,shell,runtime,work,session,remote,probe_sha,map_probe,engine,engine_sha,output,libc=None):
        assert re.fullmatch(r'/userdisk/pen-[A-Za-z0-9_.-]+',remote)
        assert re.fullmatch('[0-9a-f]{32}',session) and digest(engine)==engine_sha
        self.serial,self.shell,self.runtime,self.work,self.session=serial,shell,runtime,work,session
        self.remote,self.probe_sha,self.map_probe=remote,probe_sha,map_probe
        self.engine,self.engine_sha,self.output=Path(engine),engine_sha,Path(output)
        self.libc=Path(libc) if libc else None;self.library_before=None
        self.prepared=self.closed=False;self.executor=self.future=None;self.receipt=None

    def prepare(self,processes):
        assert not self.prepared and not self.closed
        q=shlex.quote;shell=self.shell
        assert shell('cat '+q(self.work+'/browser-session'))==self.session
        assert shell('sha256sum '+q(self.remote+'/thread-stacks')).split()[0]==self.probe_sha
        assert isinstance(processes,list)
        targets=[p for p in processes if p['type']=='renderer']
        assert len(targets)==1,'Native profile requires one Browser-reported Renderer, not guessed OOPIF attribution'
        pid=targets[0]['id'];assert type(pid) is int and pid>1
        self.pid=str(pid)
        assert shell('readlink /proc/'+self.pid+'/exe')==self.runtime+'/pen_browser'
        identity=stat_identity(shell('cat /proc/'+self.pid+'/stat'))
        assert identity['state'] not in ('T','t','X','x','Z')
        self.birth=identity['birth'];self.exe=self.runtime+'/pen_browser'
        before=read_snapshot(shell,self.map_probe,self.pid,self.birth,self.exe)
        self.segment=text_segment(self.engine);self.bounds=image_bounds(before,self.exe,self.segment)
        if self.libc:
            from native_libc_symbols import verify_libc,mapped_libc
            self.library_image=verify_libc(self.libc)
            self.library_before=mapped_libc(shell,self.pid,before,self.library_image)
            low,high=self.library_before['code_begin'],self.library_before['code_end']
            assert not (low<self.bounds[2] and self.bounds[1]<high)
        self.prepared=True

    def start(self):
        assert self.prepared and not self.closed and self.future is None
        _,begin,end=self.bounds
        arguments=[self.remote+'/thread-stacks',self.pid,self.birth,self.exe,160,50,begin,end]
        if self.library_before:arguments += [self.library_before['code_begin'],self.library_before['code_end']]
        command='/bin/timeout -s KILL 20 '+' '.join(shlex.quote(str(x)) for x in arguments)
        self.executor=ThreadPoolExecutor(max_workers=1,thread_name_prefix='pen-owned-stacks')
        def run():
            try:
                return checked_shell(command,lambda wrapped:subprocess.check_output(['adb','-s',self.serial,'shell',wrapped],
                    stdin=subprocess.DEVNULL,text=True,timeout=25).replace('\r',''))
            except subprocess.CalledProcessError as error:
                # The generic RPC deliberately redacts its exception. Preserve
                # this bounded helper-only failure privately, never as samples.
                output=error.output or '';assert isinstance(output,str) and len(output)<=1024*1024
                fd=os.open(self.output.with_suffix('.failed.json'),os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
                with os.fdopen(fd,'w') as stream:
                    json.dump(dict(complete=False,returncode=error.returncode,helper_output=output,
                        pid=int(self.pid),birth=self.birth,session=self.session,probe_sha256=self.probe_sha),stream)
                raise
        self.future=self.executor.submit(run)

    def finish(self):
        assert self.future is not None and self.receipt is None
        raw=self.future.result(timeout=26)
        def unique(pairs):
            output={}
            for key,value in pairs:
                assert key not in output,'Duplicate sample field'
                output[key]=value
            return output
        value=json.loads(raw,object_pairs_hook=unique);bias,begin,end=self.bounds
        library_bounds=(self.library_before['code_begin'],self.library_before['code_end']) if self.library_before else None
        samples=validate_samples(value,self.pid,self.birth,begin,end,library_bounds)
        after=read_snapshot(self.shell,self.map_probe,self.pid,self.birth,self.exe)
        assert image_bounds(after,self.exe,self.segment)==self.bounds
        if self.libc:
            from native_libc_symbols import verify_libc,mapped_libc
            assert verify_libc(self.libc)==self.library_image
            assert mapped_libc(self.shell,self.pid,after,self.library_image)==self.library_before
        assert self.shell('cat '+shlex.quote(self.work+'/browser-session'))==self.session
        assert digest(self.engine)==self.engine_sha
        fd=os.open(self.output,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'w') as stream:json.dump(value,stream)
        self.receipt=dict(file=self.output.name,sha256=digest(self.output),engine_sha256=self.engine_sha,
            probe_sha256=self.probe_sha,adapter_sha256=digest(__file__),pid=int(self.pid),birth=self.birth,
            session=self.session,load_bias=bias,code_segment=list(self.segment),samples=len(samples),intrusive=True,
            duration_ns=samples[-1]['finished_ns']-samples[0]['began_ns'],
            stopped_ns=sum(row['finished_ns']-row['stopped_ns'] for row in samples),role_source='Browser.SystemInfo.getProcessInfo',
            limits=['One explicitly interrupted Renderer thread, not unbiased CPU time or a performance gate.',
                'Only owned engine text addresses are retained; foreign/JIT frames and incomplete walks stay unknown.'])
        if self.libc:
            self.receipt['libc']=dict(image=self.library_image,before=self.library_before,after_verified=True)
            self.receipt['limits'][1]='Owned engine text plus the explicit hash-bound libc current PC only; all other foreign/JIT frames remain unknown.'
            self.receipt['limits'].append('Opt-in exact mapped libc current PC only; its ancestors and hidden functions stay unknown.')
        return self.receipt

    def close(self):
        if self.closed:return
        try:
            if self.future is not None:self.future.result(timeout=26)
        finally:
            if self.executor:self.executor.shutdown(wait=True)
            self.closed=True
