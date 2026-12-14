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
"""Opt-in, identity-bounded loader observation; never persist raw environ."""
import base64
import hashlib
from pathlib import Path
import re
from collect_gpu_scope import classify, process_identity
from native_map_snapshot import snapshot_paths

SEARCH = dict.fromkeys(('GBM_DRIVERS_PATH','LIBGL_DRIVERS_PATH','GBM_BACKENDS_PATH',
    '__EGL_VENDOR_LIBRARY_DIRS'),'/dev/null')
SEARCH['__EGL_VENDOR_LIBRARY_FILENAMES']=''
SELECTORS = ('GBM_BACKEND','GALLIUM_DRIVER','MESA_LOADER_DRIVER_OVERRIDE',
    'LIBGL_ALWAYS_SOFTWARE','GBM_ALWAYS_SOFTWARE','LD_AUDIT')


def selected_environment(encoded,session):
    assert len(encoded)<=3*1024*1024,'Unbounded process environment'
    raw=base64.b64decode(''.join(encoded.split()),validate=True)
    assert raw and len(raw)<=2*1024*1024 and raw.endswith(b'\0'),'Incomplete process environment'
    selected={}
    names=set(SEARCH)|set(SELECTORS)|{'CHROMIUM_SESSION_ID'}
    for item in raw[:-1].split(b'\0'):
        # Chromium can erase inherited entries in place. Linux still exposes
        # the original environ memory range, including its NUL padding.
        if not item:continue
        key,separator,value=item.partition(b'=')
        assert separator,'Malformed environment entry'
        name=key.decode('ascii',errors='ignore')
        if name not in names:continue
        assert name.encode()==key and name not in selected,'Ambiguous loader environment'
        selected[name]=value.decode('ascii')
    assert selected.pop('CHROMIUM_SESSION_ID',None)==session,'Foreign process session'
    assert selected==SEARCH,'Inherited or firmware driver search remains enabled'
    return selected


def observe(shell,runtime,session,accelerated,map_probe):
    assert re.fullmatch('[0-9a-f]{32}',session)
    assert runtime.startswith('/userdisk/') and '..' not in runtime.split('/')
    rows=[]
    def identity(pid):
        raw=shell('cat /proc/'+str(pid)+'/stat')
        result=process_identity(raw)
        fields=raw[raw.rfind(')')+2:].split()
        assert fields[1].isdecimal(),'Malformed process parent'
        result['parent']=int(fields[1])
        return result
    for pid in shell('pidof pen_browser weston').split():
        assert pid.isdecimal() and int(pid)>1
        prefix='/proc/'+pid
        executable=shell('readlink '+prefix+'/exe')
        if executable not in (runtime+'/pen_browser',runtime+'/weston'):continue
        before=identity(pid)
        assert before['state'] not in ('Z','X','T','t'),'Owned process is not live'
        role=classify(shell("tr '\\000' ' ' < "+prefix+'/cmdline'),executable)
        environment=None
        if role in ('browser','weston'):
            environment=selected_environment(shell('base64 '+prefix+'/environ'),session)
        paths,metadata=snapshot_paths(shell,map_probe,pid,before['birth'],executable)
        after=identity(pid)
        assert after['birth']==before['birth'] and after['parent']==before['parent'] and after['state'] not in ('Z','X','T','t'),'Process changed during loader observation'
        mali=sorted({p for p in paths if '/gpu/mali/' in p or re.search(r'/libmali[.-]',p)})
        assert (not mali or accelerated and role in ('gpu','weston')),'Mali escaped its explicit owners'
        if accelerated and role in ('gpu','weston'):assert mali,'Requested GPU owner lacks Mali'
        # Capture full file-backed mappings, not only command-line/environment
        # intent. Ordinary firmware ALSA plugins remain outside this check.
        forbidden=[p for p in paths if p.startswith('/') and not p.startswith(runtime+'/') and
            (re.search(r'/(?:dri/[^/]+_dri|[^/]+_gbm)\.so(?:\.|$)',p) or
             re.search(r'/lib(?:EGL|GLESv[12]|GLX|gbm|mali)[.-]',p))]
        assert not forbidden,'External graphics plugin/library mapped'
        rows.append(dict(pid=int(pid),birth=before['birth'],parent=before['parent'],role=role,search=environment,
            environment_observation='proc-environ' if environment is not None else 'relocated-not-observed',
            mapping_snapshot=metadata,mali_maps=mali,external_graphics_maps=forbidden))
    roles={r['role'] for r in rows}
    assert {'browser','renderer','weston'}|({'gpu'} if accelerated else set())<=roles,'Incomplete live loader observation'
    browsers=[r for r in rows if r['role']=='browser']
    assert len(browsers)==1,'Ambiguous Browser ownership'
    browser=browsers[0]
    for row in rows:
        if row['role'] in ('browser','weston'):continue
        # SetProcessTitleFromCommandLine relocates environment strings before
        # overwriting their old kernel-visible range. Do not pretend /proc
        # observes getenv() there. Prove current ancestry plus real mappings.
        chain=[];pid=row['pid']
        while True:
            assert len(chain)<16 and pid>1 and pid not in {p['pid'] for p in chain},'Invalid Browser ancestry'
            current=identity(pid)
            assert current['state'] not in ('Z','X','T','t'),'Ancestry process is not live'
            if not chain:assert current['birth']==row['birth'],'Child identity changed'
            chain.append(dict(pid=pid,**current))
            if pid==browser['pid']:
                assert current['birth']==browser['birth'],'Browser identity changed'
                break
            pid=current['parent']
        for node in chain:
            current=identity(node['pid'])
            assert current['birth']==node['birth'] and current['parent']==node['parent'] and current['state'] not in ('Z','X','T','t'),'Ancestry changed during observation'
        row['browser_ancestry']=chain
    return dict(session=session,accelerated=accelerated,processes=rows,raw_environment_retained=False,
        observer_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        atomic=False,physical_or_performance_acceptance=False)
