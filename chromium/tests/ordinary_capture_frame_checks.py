# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Ordinary cross-origin source ownership, observed without a debug interface."""
import json
import math
import re
import shlex
import time
from native_capture_frame_checks import capture_camera_closed,capture_sources_idle
from ordinary_capture_checks import ordinary_browser_owner,ordinary_audio_owner,ordinary_camera_owner
from native_process_sample import stat_identity


def rectangle(value,view):
    assert isinstance(value,list) and len(value)==4
    assert all(type(v) in (int,float) and math.isfinite(v) for v in value)
    x,y,w,h=value
    assert 0<=x<x+w<=view[0] and 0<=y<y+h<=view[1],'Control is outside its document'
    return value


def decode_title(title,token,last_sequence):
    if not title.startswith('PENFRAME1:'):return None
    assert len(title)<=4096,'Unbounded cross-origin metadata'
    state=json.loads(title[10:])
    assert type(state['v']) is int and state['v']==1 and state['s']==token
    assert type(state['n']) is int and max(1,last_sequence)<=state['n']<=256
    assert type(state['alive']) is bool
    assert isinstance(state['token'],str) and bool(re.fullmatch('[0-9a-f]{32}',state['token']))==state['alive']
    assert state['token'] or not state['alive']
    for child in (False,True):
        value=state['child'] if child else state['parent']
        if child and value is None:continue
        assert value['origin']==('http://localhost:49153' if child else 'http://127.0.0.1:49153') and value['secure'] is True
        assert value['error']=='' and type(value['autoStopped']) is int and value['autoStopped']==0,value
        assert all(type(value[key]) is int and 0<=value[key]<=10000000 for key in ('a','f'))
        assert isinstance(value['view'],list) and len(value['view'])==2 and all(type(v) is int and 0<v<=10000 for v in value['view'])
        assert isinstance(value['video'],list) and len(value['video'])==2 and all(type(v) is int and 0<=v<=4096 for v in value['video'])
        assert isinstance(value['tracks'],dict) and set(value['tracks'])<= {'audio','video'}
        assert all(v in ('live','ended') for v in value['tracks'].values())
        assert isinstance(value['requests'],list) and len(value['requests'])<=6
        for row in value['requests']:
            assert row['kind'] in ('audio','video') and row['trusted'] is True and row['activated'] is True
            assert row['outcome'] in ('pending','live','denied') and row['error'] in ('','NotAllowedError')
        for key in ('audio','video') if child else ('audio','frame'):rectangle(value['controls'][key],value['view'])
    if state['alive']:rectangle(state['frame'],state['parent']['view'])
    else:assert state['frame'] is None and state['child'] is None and state['token']==''
    return state


def request_renderer_identity(shell,runtime,browser,text,allowed):
    rows=re.findall(r'^\[([0-9]+):[0-9]+:[0-9]{4}/[0-9]{6}\.[0-9]+:INFO:'
        r'third_party/blink/renderer/modules/mediastream/user_media_client\.cc:[0-9]+\] '
        r'Pen capture preflight result allowed=([01])\r?$',text,re.MULTILINE)
    assert len(rows)==1 and rows[0][1]==str(int(allowed)),'Ambiguous or missing per-request Blink preflight'
    pid=rows[0][0];assert int(pid)>1
    raw=shell('cat /proc/'+pid+'/stat');identity=stat_identity(raw)
    assert identity['state'] not in ('T','t','Z') and raw[raw.rfind(')')+2:].split()[2]==browser['group']
    assert shell('readlink /proc/'+pid+'/exe')==runtime+'/pen_browser','Foreign capture requester'
    command=shell("tr '\\000' ' ' < /proc/"+pid+'/cmdline')
    assert re.search(r'(?:^| )--type=renderer(?: |$)',command),'Capture requester is not a renderer'
    clients=re.findall(r'(?:^| )--renderer-client-id=([0-9]+)(?: |$)',command)
    assert len(clients)==1 and int(clients[0])>0,'No unique native renderer-client ID'
    after=stat_identity(shell('cat /proc/'+pid+'/stat'))
    assert after['birth']==identity['birth'] and after['state'] not in ('T','t','Z'),'Requester changed during observation'
    assert stat_identity(shell('cat /proc/'+browser['pid']+'/stat'))['birth']==browser['birth']
    return dict(pid=pid,birth=identity['birth'],renderer_client_id=clients[0],preflight_allowed=allowed)


def check_control_center(read,log,wait,center,sources_idle):
    before=read();offset=len(log());attempted=False
    assert before['parent']['tracks']=={'audio':'live'} and before['child']['tracks']=={'video':'live'}
    counts=(len(before['parent']['requests']),len(before['child']['requests']))
    try:
        attempted=True
        opened=center(True)
        def ended():
            state=read()
            if not state or state['n']<=before['n']:return None
            assert state['alive'] and state['token']==before['token'],'Control center replaced the source document'
            return state if state['parent']['tracks']=={'audio':'ended'} and state['child']['tracks']=={'video':'ended'} else None
        stopped=wait(ended,'Control center did not revoke both ordinary documents')
        wait(sources_idle,'Control center retained physical sources')
        assert 'Pen capture host authority lost' in log()[offset:],'No native host-authority revocation'
        assert 'Pen capture revoked removed=2 stops=2' in log()[offset:],'Not two native source revocations'
    finally:
        if attempted:closed=center(False)
    after=read()
    assert after and after['token']==before['token'] and after['alive']
    assert after['parent']['tracks']=={'audio':'ended'} and after['child']['tracks']=={'video':'ended'},'Closing control center resurrected sources'
    assert (len(after['parent']['requests']),len(after['child']['requests']))==counts,'Control center reopened consent without a page click'
    assert 'Pen capture consent opened' not in log()[offset:],'Control center reopened native consent'
    assert sources_idle(),'Closing control center reopened a physical device'
    return dict(kind='control-center-two-documents',opened=opened,closed=closed,
        parent_audio_frames=stopped['parent']['a'],child_video_frames=stopped['child']['f'],
        same_documents=True,no_automatic_resume=True,physical_sources_released=True)


def run_ordinary_capture_frame(shell,inject,work,runtime,session,token,geometry,trial,profile=None,control_center=None):
    from capture_trial_profile import capture_trial_profile
    profile=profile or capture_trial_profile('meb')
    q=shlex.quote;last_sequence=0
    result={'completed':False,'no_cdp':True,'no_capture_endpoint':True,'raw_media_saved':False,'media_transmitted':False,
        'observation':'ordinary active-tab title persisted by production BrowserStore',
        'process_isolation_directly_observed':False,
        'process_observation_scope':'Sequential physical per-document requests, native Blink preflight PID and owned renderer identity; not a complete RFH tree enumeration',
        'source_camera_size':list(profile.size),'audio_endpoint':profile.endpoint,
        'requests':[],'steps':[]}
    trial['capture_frame']=result
    browser=ordinary_browser_owner(shell,runtime,session)
    def log():return shell('cat '+q(work+'/chromium.log'))
    def read():
        nonlocal last_sequence
        title=shell('sqlite3 -readonly -cmd '+q('.timeout 500')+' '+q(work+'/chromium/browser.sqlite3')+' '+
            q('SELECT title FROM tabs WHERE profile_id=1 AND active=1;'))
        state=decode_title(title,token,last_sequence)
        if state:last_sequence=state['n']
        return state
    def wait(test,label,seconds=8):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            value=test()
            if value:return value
            time.sleep(.1)
        result['failure_state']=read();raise AssertionError(label)
    def ready():
        value=read()
        if not value or not value['child']:return None
        assert value['parent']['view']==[geometry['panel'][0],geometry['panel'][1]-geometry['toolbar']]
        return value if value['child']['view']==value['frame'][2:] else None
    def tap_control(name,child=False):
        page=read();value=page['child'] if child else page['parent']
        x,y,w,h=value['controls'][name];offset=page['frame'] if child else [0,0]
        inject(offset[0]+x+w/2,geometry['toolbar']+offset[1]+y+h/2)
    def request(kind,child=False,allow=True):
        page=read();before=len((page['child'] if child else page['parent'])['requests']);offset=len(log())
        tap_control(kind,child)
        wait(lambda:'Pen capture consent opened' in log()[offset:],'No fresh ordinary per-document prompt')
        x,y,w,h=geometry['allow' if allow else 'deny'];inject(x+w/2,y+h/2)
        def terminal():
            page=read();value=page['child'] if child else page['parent']
            return page if value and len(value['requests'])==before+1 and value['requests'][-1]['outcome']!='pending' else None
        page=wait(terminal,'Ordinary per-document request did not settle');value=page['child'] if child else page['parent']
        row=value['requests'][-1]
        assert row['kind']==kind and row['outcome']==('live' if allow else 'denied'),value
        if not allow:assert row['error']=='NotAllowedError'
        assert log()[offset:].count('Pen capture consent opened')==1,'Duplicate prompt for one physical click'
        assert 'Pen capture permission result granted='+str(int(allow))+' mask='+('1' if kind=='audio' else '2') in log()[offset:]
        renderer=request_renderer_identity(shell,runtime,browser,log()[offset:],allow)
        if child:
            parent=next(r['renderer'] for r in result['requests'] if r['document']=='parent')
            assert renderer['pid']!=parent['pid'] and renderer['renderer_client_id']!=parent['renderer_client_id'], \
                'Cross-origin requests did not execute in separate renderer processes'
        else:
            parents=[r['renderer'] for r in result['requests'] if r['document']=='parent']
            assert not parents or all((r['pid'],r['birth'])==(renderer['pid'],renderer['birth']) for r in parents), \
                'Parent renderer changed during the ownership trial'
        result['requests'].append(dict(document='child' if child else 'parent',kind=kind,index=before+1,
            token=page['token'] if child else token,allowed=allow,renderer=renderer))
    def live_audio(after=0):
        page=wait(lambda:(s:=read()) and s['parent']['a']>=max(4800,after+3072) and s,'Parent PDM did not advance')
        assert page['parent']['tracks']=={'audio':'live'}
        result['audio_owner']=ordinary_audio_owner(shell,runtime,browser,profile)
        return page['parent']['a']
    def live_camera():
        page=wait(lambda:(s:=read()) and s['child'] and s['child']['f']>=5 and s,'No real child camera frames')
        expected=list(profile.size)  # video:true uses the fixed source, not an encoder's adapted output.
        assert page['child']['tracks']=={'video':'live'} and page['child']['video']==expected,page['child']
        result['camera_owner']=ordinary_camera_owner(shell,runtime,browser)
        return page['child']['f']
    initial=wait(ready,'Ordinary cross-origin frame was not ready')
    assert initial['parent']['requests']==initial['child']['requests']==[]
    assert capture_sources_idle(shell,profile) and 'Pen capture consent opened' not in log()
    result['panel']=geometry['panel'];result['viewport']=initial['parent']['view']
    request('audio');sample=live_audio()
    request('audio',True,False);sample=live_audio(sample)
    result['steps'].append({'kind':'child-does-not-inherit-parent','parent_audio_frames':sample})
    request('video',True);frames=live_camera();sample=live_audio()
    tap_control('frame');wait(lambda:(s:=read()) and not s['alive'] and s,'Live child removal was not persisted')
    wait(lambda:capture_camera_closed(shell),'Removed child retained its camera FD');sample=live_audio(sample)
    result['steps'].append({'kind':'remove-live-child','child_video_frames':frames,'parent_audio_frames':sample})
    tap_control('frame');fresh=wait(ready,'New ordinary child was not ready')
    assert fresh['token']!=initial['token'] and fresh['child']['requests']==[]
    request('video',True,False);sample=live_audio(sample)
    assert capture_camera_closed(shell),'Denied recreated child reopened the camera'
    result['steps'].append({'kind':'recreated-child-needs-consent','parent_audio_frames':sample})
    request('video',True);frames=live_camera()
    offset=len(log());inject(geometry['panel'][0]-24,geometry['panel'][1]-50)
    wait(lambda:(s:=read()) and s['parent']['tracks']=={'audio':'ended'} and s['child']['tracks']=={'video':'ended'} and s,
        'Native Stop did not revoke both documents')
    wait(lambda:capture_sources_idle(shell,profile),'Native Stop retained physical sources')
    assert 'Pen capture revoked removed=2 stops=2' in log()[offset:]
    result['steps'].append({'kind':'native-stop-two-documents','child_video_frames':frames})
    request('audio');sample=live_audio();request('video',True);frames=live_camera()
    if control_center:
        result['steps'].append(check_control_center(read,log,wait,control_center,lambda:capture_sources_idle(shell,profile)))
        request('audio');sample=live_audio();request('video',True);frames=live_camera()
    result['steps'].append({'kind':'pending-home','parent_audio_frames':sample,'child_video_frames':frames})
    assert any(r['document']=='parent' for r in result['requests']) and any(r['document']=='child' for r in result['requests'])
    result['process_isolation_directly_observed']=True
    result['completed']=True
