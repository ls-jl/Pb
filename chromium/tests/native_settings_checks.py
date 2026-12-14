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
"""Physical native settings controls; CDP observes only the owned fixture."""
import shlex
import time
from native_settings_controls import SettingsControls


def run_settings_checks(endpoint, round_number, shell, inject, work, evidence, capture, web=False, geometry=None):
    from cdp_client import Client, get_json
    checks=evidence.setdefault('settings_checks',[])
    def read():
        page=next(item for item in get_json(endpoint+'/json/list') if item['type']=='page')
        client=Client(page['webSocketDebuggerUrl'])
        try:return client.call('Runtime.evaluate',{'expression':'window.settingsProbe?.()','returnByValue':True})['result'].get('value')
        finally:client.close()
    def wait(predicate,label):
        deadline=time.monotonic()+12
        value=None
        while time.monotonic()<deadline:
            try:
                value=read()
                if value and value['ready'] and not value['error'] and predicate(value):return value
            except (OSError,RuntimeError,StopIteration):pass
            time.sleep(.1)
        evidence['settings_wait_failure']={'label':label,'observed':value}
        raise AssertionError(label)
    controls=SettingsControls(inject,geometry)
    def expect(value):
        assert value['language']=='en-US' and value['languages']==['en-US','en'],value
        assert value['headers']['language'].startswith('en-US'),value
        assert abs(value['dpr']-.9)<.015 and value['font']=='20px',value
        assert 'Mobile' in value['ua'] and 'Mobile' in value['headers']['ua'],value
    if round_number:
        value=wait(lambda value:abs(value['dpr']-.9)<.015,'Legacy serialized zoom did not apply after Home')
        expect(value);checks.append({'home_reentry':True,'legacy_zoom_read':True,'page':value})
        controls.open('appearance');capture('settings-reentry')
        capture('settings-gpu-consistent')
        controls.close()
        return
    initial=wait(lambda value:value['language']=='zh-CN' and value['headers']['language'].startswith('zh-CN'),
                 'Initial Chinese request and navigator language disagree')
    checks.append({'initial_language':initial['language'],'accept_language':initial['headers']['language']})
    controls.open('appearance')
    controls.row('appearance',1,toggle=True)  # Fixed toolbar for this trial.
    controls.close()
    controls.choose('appearance',0,1)  # Theme: dark.
    time.sleep(.2);capture('settings-dark')
    controls.close()
    controls.open('language');controls.tap(*controls.geometry.row(1,2))
    value=wait(lambda value:value['language']=='en-US' and value['headers']['language'].startswith('en-US'),
               'Native language did not reach navigator and request headers')
    assert value['headers']['language'].startswith('en-US'),value
    checks.append({'language':value['language'],'languages':value['languages'],'accept_language':value['headers']['language']})
    capture('settings-english');controls.close()
    controls.choose('appearance',5,1)  # Zoom: 90%.
    wait(lambda value:abs(value['dpr']-.9)<.015,'Native page zoom did not apply')
    capture('settings-zoom');controls.close()
    controls.choose('appearance',6,2)  # Default font: 20px.
    value=wait(lambda value:value['font']=='20px','Default font did not reach WebPreferences')
    expect(value);checks.append({'page':value,'physical_controls':True})
    capture('settings-font');controls.close()
    controls.choose('web',0,1)
    desktop=wait(lambda value:'Mobile' not in value['ua'],'Desktop UA did not apply')
    assert 'Mobile' not in desktop['headers']['ua'] and desktop['width']>=980,desktop
    assert desktop['width']>value['width'], 'Desktop viewport/layout did not differ from mobile'
    checks.append({'desktop_page':desktop,'physical_site_mode':True})
    capture('settings-desktop');controls.close()
    controls.choose('web',0,0)
    mobile=wait(lambda value:'Mobile' in value['ua'] and abs(value['dpr']-.9)<.015,'Mobile mode did not restore native zoom')
    expect(mobile);checks.append({'restored_mobile':mobile});controls.close()
    if web:
        from native_web_settings_checks import run_web_settings_checks
        run_web_settings_checks(endpoint,shell,work,controls,evidence,capture)


def audit_settings(work,shell,legacy=False):
    assert not shell('pidof pen_browser weston browser-supervisor || true').strip()
    database=shlex.quote(work+'/chromium/browser.sqlite3')
    query="SELECT key,value FROM profile_settings WHERE profile_id=1 AND key IN ('language','page_zoom','default_font_size','site_profile') ORDER BY key; SELECT key,value FROM meta WHERE key IN ('ui_theme','toolbar_auto_hide') ORDER BY key;"
    rows=shell('sqlite3 -readonly '+database+' '+shlex.quote(query)).strip().splitlines()
    expected=['default_font_size|20','language|en-US','page_zoom|'+('0.90000000000000002' if legacy else '0.9'),'site_profile|mobile','toolbar_auto_hide|0','ui_theme|dark']
    assert rows==expected,rows
    if not legacy:
        # Only the fresh suite-owned DB, after all children exit. Model the
        # exact WPE serialization without editing the user's source database.
        query="UPDATE profile_settings SET value='0.90000000000000002' WHERE profile_id=1 AND key='page_zoom'; INSERT OR REPLACE INTO meta(key,value) VALUES('gpu_acceleration','0');"
        result=shell('sqlite3 '+database+' '+shlex.quote(query)+'; echo SEED_STATUS:$?')
        assert result.strip()=='SEED_STATUS:0',result
        runtime=work.rsplit('/data/',1)[0]+'/a/assets/browser-runtime'
        shell('LD_LIBRARY_PATH='+shlex.quote(runtime+'/lib')+' '+shlex.quote(runtime+'/pen_state')+' '+shlex.quote(work)+' gpu-mode auto')
        assert shell('cat '+shlex.quote(work+'/gpu-mode')).strip()=='auto','Stale mirror fixture not published'
    else:
        assert shell('cat '+shlex.quote(work+'/gpu-mode')).strip()=='off','Database preference did not replace stale GPU mirror'
        assert shell('cat '+shlex.quote(work+'/gpu-profile')).strip()=='cpu-off'
        assert shell('cat /proc/sys/kernel/tainted').strip()=='0','Disabled GPU still loaded unsigned modules'
        assert 'source=chromium-db requested=off' in shell('cat '+shlex.quote(work+'/chromium.log'))
    return {'saved_rows':rows,'legacy_seeded':not legacy,'gpu_stale_mirror_seeded':not legacy,
            'gpu_database_honored':legacy,'read_after_shutdown':True}
