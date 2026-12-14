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
"""Observe active media -> real Home -> orderly exit; never signal or stop JS."""
import posixpath
import re
import shlex
import time
from native_process_sample import stat_identity
from native_session_readiness import scoped_identity
from native_y07_ime_home_checks import orderly_home_receipt
from ordinary_lifecycle_trial import parse_start_reply


def browser_pids(shell):
    raw=shell('''pids=$(pidof pen_browser weston browser-supervisor pen-vis-copy pen-alpha-reader)
status=$?
case "$status" in
0) [ -n "$pids" ] || exit 71;;
1) [ -z "$pids" ] || exit 72;;
*) exit 73;;
esac
printf 'PEN_HOME_PIDS=%s\\n' "$pids"''').strip()
    assert raw.startswith('PEN_HOME_PIDS='),'Missing complete process observation'
    values=raw[len('PEN_HOME_PIDS='):].split()
    assert all(value.isdecimal() and int(value)>1 for value in values)
    assert len(values)==len(set(values))
    return values


def live_media(state):
    assert state['mode']=='webrtc' and state['homeDiagnostic'] is True and state['limitMs']==90000
    assert state['trusted'] and state['started'] and not state['finished'] and not state['error']
    assert not state['paused'] and state['audioContext']=='running'
    assert state['connection']==state['remoteConnection']=='connected'
    assert state['videoCodec'].lower()=='video/h264' and state['audioCodec'].lower()=='audio/opus'
    assert state['received']==state['echoed']==8 and state['audioRms']>.001
    assert state['frames']>30 and state['decoded']>30 and state['audioPackets']>50


def run_active_media_home(shell,work,runtime,current,home,observe,result,clock=time.monotonic,sleep=time.sleep):
    result.update(verified=False,trigger='framework Home application switch',test_agent_signals=0,
        page_stop_or_navigation=False,emergency_stop_needed=False)
    assert re.fullmatch('[0-9]{16}',home) and home!='8001237796221269'
    session=current['session'];assert re.fullmatch('[0-9a-f]{32}',session)
    owner=current['owner'];q=shlex.quote
    payload=''.join(key+'='+value+'\n' for key,value in owner.items())
    assert scoped_identity(payload,runtime,work),'Unscoped active media supervisor'
    pid=owner['pid']
    assert shell('readlink /proc/'+pid+'/exe').strip()==runtime+'/browser-supervisor'
    stat=stat_identity(shell('cat /proc/'+pid+'/stat'))
    assert stat['birth']==owner['starttime'] and stat['state'] not in ('T','t','Z','X')
    assert shell('cat '+q(work+'/browser-session')).strip()==session
    assert shell('cat '+q(work+'/input-enabled')).strip()=='1'
    assert pid in browser_pids(shell)
    before_log=shell('cat '+q(work+'/chromium.log'))
    before=observe();live_media(before);sleep(.5);after=observe();observed=clock();live_media(after)
    assert all(after[key]>before[key] for key in ('frames','decoded','audioPackets')),'Media stalled before Home'
    result.update(session=session,owner=owner,media_before=before,media_at_home=after)
    began=clock();assert 0<=began-observed<=2,'Active-media observation expired before Home'
    reply=shell('miniapp_cli start '+q(home)+' index')
    result['home_reply']=reply
    assert parse_start_reply(reply)['ret']==0,'Framework rejected Home'
    deadline=began+15
    while True:
        remaining=browser_pids(shell)
        if not remaining:break
        if clock()>=deadline:
            result.update(emergency_stop_needed=True,remaining_pids=remaining)
            raise AssertionError('Home alone did not stop active media within 15 seconds')
        sleep(.1)
    result['stop_seconds']=clock()-began
    assert result['stop_seconds']<=15,'Home observation exceeded its deadline'
    after_log=shell('cat '+q(work+'/chromium.log'))
    assert after_log.startswith(before_log),'Home replaced its session log'
    result['exit']=orderly_home_receipt(after_log,session)
    quiet=clock()+2;polls=0
    while clock()<quiet:
        assert not browser_pids(shell),'Home was followed by an unexpected browser restart'
        assert shell('cat '+q(work+'/browser-session')).strip()==session,'Home changed the native session'
        polls+=1;sleep(.1)
    assert posixpath.normpath(owner['workdir'])==posixpath.normpath(work)
    result.update(quiet_seconds=clock()-quiet+2,quiet_polls=polls,verified=True,
        limits='One active synthetic RTC Home transition; not optical/audio quality, ten-cycle or long-run acceptance')
