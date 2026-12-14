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
"""Require a newly presented generation and its complete scoped identity."""
import posixpath
import re
import math
import shlex


def read_optional_session_text(shell,path):
    """Only an absent leaf is pending; unsafe type, IO and bad parents fail."""
    assert isinstance(path,str) and path.startswith('/') and '\0' not in path
    value=shlex.quote(path);parent=shlex.quote(posixpath.dirname(path))
    raw=shell(f'''test -d {parent} -a -x {parent} || exit 70
if [ -L {value} ]; then exit 71
elif [ -f {value} ]; then printf 'PEN_OPTIONAL_PRESENT='; head -c 4097 {value}
elif [ -e {value} ]; then exit 72
else printf 'PEN_OPTIONAL_ABSENT'; fi''')
    if raw=='PEN_OPTIONAL_ABSENT':return None
    prefix='PEN_OPTIONAL_PRESENT='
    assert raw.startswith(prefix),'Malformed optional-file response'
    text=raw[len(prefix):]
    assert len(text.encode('utf-8'))<=4096,'Oversized session metadata'
    return text


class StartupObservation:
    """Host observation bounds, not GPU timestamps or foreground authority."""
    def __init__(self,trigger,started,returned,previous=''):
        assert trigger in ('cli_frame','native_rotation')
        assert all(type(value) in (int,float) and math.isfinite(value) for value in (started,returned))
        assert 0<=started<=returned
        self.trigger=trigger;self.started=started;self.returned=returned;self.previous=previous
        self.session='';self.last=returned;self.polls=0
        self.phases={name:dict(lower=started,upper=None,negative=0) for name in
            ('session_file','presentation_receipt','input_permission_file','fixture_qualified')}
        self.queries=dict(count=0,failed=0,total_ms=0.,max_ms=0.)

    def clock(self,began,ended):
        assert all(type(value) in (int,float) and math.isfinite(value) for value in (began,ended))
        assert self.last<=began<=ended,'Startup observation clock reversed'
        self.last=ended

    def mark(self,name,present,began,ended):
        value=self.phases[name]
        if value['upper'] is not None:return
        if present:value['upper']=ended
        else:value['lower']=began;value['negative']+=1

    def snapshot(self,session,ready,permission,owner_verified,began,ended):
        assert type(owner_verified) is bool
        self.clock(began,ended);self.polls+=1
        fresh=bool(re.fullmatch('[0-9a-f]{32}',session)) and session!=self.previous
        if fresh:
            assert not self.session or self.session==session,'Startup generation changed'
            self.session=session
        self.mark('session_file',fresh,began,ended)
        self.mark('presentation_receipt',fresh and owner_verified and ready==session,began,ended)
        self.mark('input_permission_file',fresh and owner_verified and permission=='1',began,ended)

    def query(self,qualified,began,ended):
        assert type(qualified) is bool
        assert all(self.phases[name]['upper'] is not None for name in
            ('session_file','presentation_receipt','input_permission_file')),'Fixture queried before scoped readiness'
        self.clock(began,ended)
        self.mark('fixture_qualified',qualified,began,ended)
        elapsed=(ended-began)*1000
        self.queries['count']+=1;self.queries['failed']+=not qualified
        self.queries['total_ms']+=elapsed;self.queries['max_ms']=max(self.queries['max_ms'],elapsed)

    def report(self):
        assert self.session and all(value['upper'] is not None for value in self.phases.values())
        return dict(version=1,clock='host_monotonic',trigger=self.trigger,session=self.session,
            trigger_command_ms=(self.returned-self.started)*1000,polls=self.polls,queries=dict(self.queries),
            after_presentation_observation_ms=(self.phases['fixture_qualified']['upper']-self.phases['presentation_receipt']['upper'])*1000,
            phases={name:dict(lower_ms=(value['lower']-self.started)*1000,
                upper_ms=(value['upper']-self.started)*1000,left_censored=value['negative']==0)
                for name,value in self.phases.items()},
            limits=['Bounds locate publication/observation, not the exact presentation or hardware input time.',
                'The input permission file alone is not fresh compositor scene authority.',
                'Fixture queries may include JS/layout/WebGL work and observer overhead.'])


def presented_identity(session,ready,payload,previous,runtime,workdir):
    if not re.fullmatch(r'[0-9a-f]{32}',session) or session==previous or ready!=session:return None
    return scoped_identity(payload,runtime,workdir)


def scoped_identity(payload,runtime,workdir):
    fields={}
    for line in payload.splitlines():
        if '=' not in line:return None
        key,value=line.split('=',1)
        if key in fields or '\0' in value:return None
        fields[key]=value
    if set(fields)!=set(('version','pid','pgid','starttime','runtime','workdir')) or fields['version']!='1':return None
    if any(not re.fullmatch(r'[0-9]+',fields[k]) for k in ('pid','pgid','starttime')):return None
    if int(fields['pid'])<=1 or fields['pid']!=fields['pgid'] or int(fields['starttime'])<=0:return None
    if posixpath.normpath(fields['runtime'])!=posixpath.normpath(runtime) or posixpath.normpath(fields['workdir'])!=posixpath.normpath(workdir):return None
    return fields


def terminate_scoped_supervisor(shell,owner,runtime,workdir):
    """A concurrent orderly exit is harmless; a live signal failure is not."""
    payload=''.join(str(key)+'='+str(value)+'\n' for key,value in owner.items())
    current=scoped_identity(payload,runtime,workdir)
    assert current is not None,'Refuse to stop an unscoped supervisor'
    pid=current['pid'];birth=shlex.quote(current['starttime'])
    identity=f"$(awk '{{print $22}}' /proc/{pid}/stat 2>/dev/null || true)"
    result=shell(f'if [ "{identity}" != {birth} ]; then echo not_current; '
        f'elif kill -TERM {pid} 2>/dev/null; then echo signalled; '
        f'elif [ "{identity}" != {birth} ]; then echo already_exited; else exit 1; fi').strip()
    assert result in ('not_current','signalled','already_exited'),'Unknown stop observation'
    return result
