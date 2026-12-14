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
"""Delay only the fresh trial's SQLite writes while entering a native editor."""
import json
import hashlib
import re
import shlex
import time

from native_profile_geometry import ProfileGeometry
from native_profile_transition_checks import held_writer, prepare_writer_helper
from native_settings_controls import SettingsControls


def validate_case(record):
    assert record['operation'] in ('bookmark','preference')
    assert type(record['lock_seconds']) in (float,int)
    assert 0 < record['lock_seconds'] < 1.5, 'Exceeded the normal SQLite busy window'
    for key in ('editor_opened_while_locked','commit_observed','same_request_after_commit',
                'owned_cancelled','home_url_unchanged'):
        assert record[key] is True,key
    assert type(record['editor_rebuilds_after_commit']) is int and record['editor_rebuilds_after_commit']==0
    assert type(record['observed_seconds']) in (float,int)
    assert record['observed_seconds'] >= 1, 'No post-commit editor observation window'


def run_async_panel_checks(project,serial,output,remote,runtime,work,session,
                           shell,adb,inject,system_inject,wait,capture,evidence):
    q=shlex.quote
    geometry=ProfileGeometry(568,1210,180,(0,568,0,1210))
    controls=SettingsControls(inject,geometry)
    helper=prepare_writer_helper(project,output,remote,adb,shell,evidence)
    database=q(work+'/chromium/browser.sqlite3')
    current=work+'/keyboard/requests/current.json'
    def log():return shell('cat '+q(work+'/chromium.log'))
    def query(sql):return shell('sqlite3 -readonly '+database+' '+q(sql)).splitlines()
    def request():
        raw=shell('cat '+q(current)+' 2>/dev/null || true')
        return json.loads(raw) if raw else None
    def panel(number):
        found=re.findall(r'Pen panel=(\d+) epoch=(\d+)',log())
        return bool(found and int(found[-1][0])==number)
    def tap(x,y):controls.tap(x,y)
    home=query("SELECT value FROM profile_settings WHERE profile_id=1 AND key='home_url'")
    assert query('SELECT count(*) FROM profiles')==['1'], 'Not a fresh single-Profile trial'
    assert query('SELECT count(*) FROM bookmarks')==['0'], 'Do not alter pre-existing bookmarks'
    assert not request()
    cases=evidence['async_panel_checks']=[]
    for operation in ('bookmark','preference'):
        if operation=='bookmark':
            tap(*geometry.button(4));wait(lambda:panel(2),'Overflow did not open')
        else:
            controls.open('web');wait(lambda:panel(5),'Web settings did not open')
        record={'operation':operation,'owned_cancelled':False}
        cases.append(record)
        with held_writer(shell,work,runtime,remote,helper,serial,output,
                         'async-'+operation,evidence,wait) as release:
            began=time.monotonic()
            if operation=='bookmark':
                tap(*geometry.menu(0))
                assert query('SELECT count(*) FROM bookmarks')==['0'], 'Write was not delayed'
                tap(*geometry.menu(5));wait(lambda:panel(3),'Settings did not replace overflow')
            else:
                controls.row('web',1,toggle=True)
                tap(20,96);wait(lambda:panel(3),'Settings parent did not open')
            controls.row('settings',2);wait(lambda:panel(6),'Startup settings did not open')
            controls.row('startup',2);wait(lambda:panel(16),'Native editor did not open')
            opened=wait(request,'No actual native home-url keyboard request')
            assert opened['kind']=='home_url' and opened['session']==session
            record['request_id']=opened['id']
            record['editor_opened_while_locked']=True
            record['lock_seconds']=round(time.monotonic()-began,3)
            assert record['lock_seconds']<1.5, 'Do not extend the normal 2s writer timeout'
            release()
        if operation=='bookmark':
            wait(lambda:query('SELECT count(*) FROM bookmarks')==['1'],'Delayed bookmark did not commit')
        else:
            wait(lambda:query("SELECT value FROM profile_settings WHERE profile_id=1 AND key='javascript_enabled'")==['0'],
                 'Delayed preference did not commit')
            wait(lambda:'Pen preference profile=1 key=javascript_enabled' in log(),'Preference reply was not dispatched')
        record['commit_observed']=True
        def active():
            value=request()
            assert value and value['id']==opened['id'] and value['session']==session, 'Stale completion replaced the editor'
            assert 'Pen keyboard completion id='+opened['id'] not in log(), 'Editor was completed without user action'
            return value
        active()
        baseline=log().count('Pen list panel=16 ')
        observed=time.monotonic()
        while time.monotonic()-observed<1:
            active();time.sleep(.05)
        record['observed_seconds']=round(time.monotonic()-observed,3)
        record['same_request_after_commit']=True
        record['editor_rebuilds_after_commit']=log().count('Pen list panel=16 ')-baseline
        (output/('async-'+operation+'-pending.log')).write_text(log())
        wait(lambda:'keyboard textarea panel observed id='+opened['id'] in shell(
            'grep -F '+q(opened['id'])+' /userdata/applog/YD_PEN_APP.log | tail -n 50'),
             'The real textarea backend did not display its owned editor')
        capture('async-'+operation+'-editor.png')
        active();assert shell('cat '+q(work+'/input-enabled'))=='0'
        system_inject('tap '+' '.join(map(str,geometry.raw(142,24))))
        wait(lambda:'Pen keyboard completion id='+opened['id']+' status=cancelled' in log(),
             'Owned Dismiss did not cancel its editor')
        wait(lambda:shell('cat '+q(work+'/input-enabled'))=='1','Keyboard did not restore browser input')
        native_log=output/('async-'+operation+'-terminal.log')
        bridge_log=output/('async-'+operation+'-bridge.log')
        native_log.write_text(log())
        bridge_log.write_text(shell('grep -F '+q(opened['id'])+' /userdata/applog/YD_PEN_APP.log | tail -n 80'))
        record['native_log_sha256']=hashlib.sha256(native_log.read_bytes()).hexdigest()
        record['bridge_log_sha256']=hashlib.sha256(bridge_log.read_bytes()).hexdigest()
        assert query("SELECT value FROM profile_settings WHERE profile_id=1 AND key='home_url'")==home
        record['home_url_unchanged']=True;record['owned_cancelled']=True
        validate_case(record)
        controls.close()
        if operation=='preference':
            controls.open('web');controls.row('web',1,toggle=True)
            wait(lambda:query("SELECT value FROM profile_settings WHERE profile_id=1 AND key='javascript_enabled'")==['1'],
                 'Restore JavaScript before the ordinary settings regression')
            controls.close()
