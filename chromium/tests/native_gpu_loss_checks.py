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
"""Single owned GPU-service crash: real context recovery, input and scanout."""
import json
import math
from pathlib import Path
import re
import select
import shlex
import subprocess
import time

from cdp_client import Client,get_json
from native_process_sample import stat_identity
from native_renderer_evidence import decode_renderer,observe_renderer
from native_profile_geometry import ProfileGeometry
from native_settings_controls import SettingsControls
from miniapp_rotation_trial import scanout_point


def recovery_scanout_points(geometry,canvas):
    content_height=geometry.height-geometry.toolbar
    assert content_height>=96 and geometry.width>=116, 'Recovery fixture does not fit the viewport'
    expected=dict(x=20,y=min(200,content_height-96),width=96,height=96)
    assert isinstance(canvas,dict) and set(canvas)==set(expected), 'Missing recovery canvas geometry'
    assert all(type(value) in (int,float) and math.isfinite(value) for value in canvas.values())
    assert canvas==expected, 'Recovery canvas does not match the viewport'
    top=min(240,content_height-28)
    assert canvas['y']<=top and top+16<canvas['y']+canvas['height']<=content_height
    return [scanout_point(x,geometry.toolbar+y,geometry.width,geometry.height,geometry.rotation)
        for x,y in ((60,top),(68,top+8),(76,top+16))]


def validate_loss_records(raw,initial,final):
    assert raw and len(raw)%96==0 and len(raw)<=64*96,'Incomplete/bounded renderer recording required'
    records=[decode_renderer(raw[offset:offset+96]) for offset in range(0,len(raw),96)]
    assert records[0]==initial and records[-1]==final
    keys=('session','generation','browser_pid','browser_birth','supervisor_pid','supervisor_birth')
    assert all(all(record[key]==initial[key] for key in keys) for record in records),'Recovery replaced its Browser/session'
    assert [int(record['sequence']) for record in records]==sorted({int(record['sequence']) for record in records})
    assert all(int(a['observed_us'])<=int(b['observed_us']) for a,b in zip(records,records[1:]))
    assert initial['presentation_epoch']==1 and initial['status']=='gpu'
    pending=[record for record in records if record['flags']&512]
    assert pending and all(record['status']=='busy' and record['presentation_epoch']==2 for record in pending),'Missing real pending/lost observation'
    assert final['presentation_epoch']==2 and final['status']=='gpu' and not final['flags']&512
    assert all(record['presentation_epoch'] in (1,2) for record in records),'Repeated GPU crash or epoch rollback'
    assert [record['presentation_epoch'] for record in records]==sorted(record['presentation_epoch'] for record in records)
    return records


def validate_recovery_page(before,after,viewport=(568,1130)):
    assert before['token']==after['token'] and before['url']==after['url'],'Page reloaded instead of recovering'
    assert before['builds']==1 and before['lost']==before['restored']==0
    assert after['lost']==after['restored']==1 and after['builds']==2
    assert after['frames']>before['frames']+10 and not after['error'] and 'Mali' in after['renderer']
    assert after['trusted'] and after['clicks']==2
    assert (before.get('width',viewport[0]),before.get('height',viewport[1]))==viewport
    assert (after['width'],after['height'])==viewport


class RendererRecording:
    def __init__(self,serial,shell,adb,tool,remote,work,session,output):
        self.shell,self.adb,self.remote,self.output=shell,adb,remote,output
        self.target=remote+'/renderer-observations.bin'
        self.error=(output/'renderer-watch.log').open('w')
        self.process=subprocess.Popen(['adb','-s',serial,'shell','exec '+shlex.quote(tool)+' '+
            ' '.join(shlex.quote(value) for value in (work,session,self.target,'12000'))],
            stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=self.error,text=True)
        self.pid=self.birth=None
        try:
            assert select.select([self.process.stdout],[],[],5)[0],'No finite renderer observer readiness'
            ready=self.process.stdout.readline().strip().split()
            assert len(ready)==2 and ready[0]=='READY' and ready[1].isdecimal(),ready
            self.pid=ready[1]
            assert shell('readlink /proc/'+self.pid+'/exe')==tool
            self.birth=stat_identity(shell('cat /proc/'+self.pid+'/stat'))['birth']
        except BaseException:
            try:self.process.wait(timeout=18)
            finally:self.process.stdout.close();self.error.close()
            raise

    def close(self):
        # Timeout is an observation, never permission to restart this helper.
        try:
            self.process.wait(timeout=18)
        except subprocess.TimeoutExpired:
            self.process.wait(timeout=5)
        finally:self.error.close()
        text=self.process.stdout.read();self.process.stdout.close()
        path=self.output/'renderer-observations.bin'
        metadata=self.shell('if [ -f '+shlex.quote(self.target)+' ] && [ ! -L '+shlex.quote(self.target)+
            ' ]; then stat -c %a:%u:%s '+shlex.quote(self.target)+'; else echo ABSENT; fi')
        report=dict(returncode=self.process.returncode,stdout=text,file=metadata,pid=self.pid,birth=self.birth)
        (self.output/'renderer-watch-result.json').write_text(json.dumps(report,indent=2)+'\n')
        if metadata!='ABSENT':
            assert re.fullmatch(r'600:0:[0-9]{1,4}',metadata) and int(metadata.split(':')[-1])<=64*96
            self.adb('pull',self.target,path);path.chmod(0o600)
        assert self.process.returncode==0,'Finite renderer recording failed'
        result=json.loads(text)
        assert result['completed'] and type(result['records']) is int and 1<=result['records']<=64
        assert path.stat().st_size==result['records']*96
        result.update(pid=self.pid,birth=self.birth)
        return result,path.read_bytes()


def run_gpu_loss_checks(endpoint,url,shell,inject,work,runtime,owner,session,evidence,capture,scope,
        serial,observer_tool,remote,output,adb,media_probe=None,*,geometry=None):
    from PIL import Image
    q=shlex.quote
    result=dict(verified=False,trigger='Browser.crashGpuProcess',crash_requests=0,
        fault_kind='gpu-process-loss',kernel_fatal_recovery_accepted=False)
    evidence['native_gpu_loss']=result
    geometry=geometry or ProfileGeometry(568,1210,180,(0,568,0,1210))
    controls=SettingsControls(inject,geometry)
    width,height,rotation=geometry.width,geometry.height,geometry.rotation
    viewport=(width,height-geometry.toolbar)
    scanout=(height,width) if rotation in (90,270) else (width,height)
    def wait(predicate,label,seconds=25):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            value=predicate()
            if value:return value
            time.sleep(.1)
        raise AssertionError(label)
    def page():
        pages=[value for value in get_json(endpoint+'/json/list') if value['type']=='page']
        assert len(pages)==1 and pages[0]['url']==url
        client=Client(pages[0]['webSocketDebuggerUrl'])
        try:return client.call('Runtime.evaluate',dict(expression='window.gpuRecovery?.()',returnByValue=True))['result'].get('value')
        finally:client.close()
    def packet():
        assert shell('stat -c %a:%u:%s '+q(work+'/browser-renderer'))=='600:0:96'
        return decode_renderer(bytes.fromhex(shell('od -An -tx1 -v '+q(work+'/browser-renderer'))))
    def joined(mapping):
        def ready():
            record=observe_renderer(shell,work,session,owner,mapping,'gpu')
            return record if record and record['status']=='gpu' else None
        return wait(ready,'No actual MiniApp recovery observation',5)
    def pixels(label,restored):
        assert not (output/(label+'.png')).exists(), 'Retained capture must be fresh'
        canvas=page()['canvas']
        points=recovery_scanout_points(geometry,canvas)
        capture(label)
        image=Image.open(output/(label+'.png')).convert('RGB')
        assert image.size==scanout
        expected=(230,153,51) if restored else (51,153,230)
        values=[image.getpixel(point) for point in points]
        assert all(max(abs(a-b) for a,b in zip(value,expected))<=4 for value in values),'Recovered shader absent from retained frame'
        return dict(points=points,rgb=values,expected=expected,canvas=canvas)
    before=wait(lambda:(value:=page()) and value['frames']>10 and not value['error'] and value,'Initial WebGL not ready')
    controls.open('appearance');controls.row('appearance',1,toggle=True);controls.close()
    controls.tap(*controls.geometry.fixture_write())
    before=wait(lambda:(value:=page()) and value['clicks']==1 and value['trusted'] and value,'No trusted pre-crash input')
    assert before['builds']==1 and before['lost']==before['restored']==0 and 'Mali' in before['renderer']
    assert (before['width'],before['height'])==viewport and before['url']==url and before['token']
    if media_probe:media_probe.before_fault()
    mapping=scope('scoped');initial=joined(mapping)
    assert initial['generation']==initial['presentation_epoch']==1
    result['initial']=dict(page=before,renderer=initial,scope=mapping,pixels=pixels('gpu-loss-before',False))
    browser=[row for row in mapping['processes'] if row['role']=='browser'];gpu=[row for row in mapping['processes'] if row['role']=='gpu']
    assert len(browser)==len(gpu)==1
    assert len([row for row in mapping['processes'] if row['role']=='weston'])==1, 'Missing owned Weston'
    assert str(browser[0]['pid'])==str(initial['browser_pid']) and browser[0]['birth']==initial['browser_birth']
    recorder=RendererRecording(serial,shell,adb,observer_tool,remote,work,session,output)
    try:
        assert shell('cat '+q(work+'/browser-session'))==shell('cat '+q(work+'/browser-ready'))==session
        assert shell('cat '+q(work+'/gpu-profile'))=='gpu'
        assert shell('readlink /proc/'+owner['pid']+'/exe')==runtime+'/browser-supervisor'
        assert stat_identity(shell('cat /proc/'+owner['pid']+'/stat'))['birth']==owner['starttime']
        for role,row in (('browser',browser[0]),('gpu',gpu[0])):
            pid=str(row['pid'])
            assert shell('readlink /proc/'+pid+'/exe')==runtime+'/pen_browser'
            assert stat_identity(shell('cat /proc/'+pid+'/stat'))['birth']==row['birth']
            command=shell("tr '\\000' ' ' < /proc/"+pid+'/cmdline').split()
            assert ('--type=gpu-process' in command)==(role=='gpu')
            if role=='browser':assert '--pen-session='+session in command and '--pen-control-generation=1' in command
            else:
                assert shell("awk '{print $4}' /proc/"+pid+'/stat')==str(browser[0]['pid'])
                assert re.search(r'^Max core file size\s+0\s+',shell('cat /proc/'+pid+'/limits'),re.M),'Core dumps must already be disabled for this fault'
        client=Client(get_json(endpoint+'/json/version')['webSocketDebuggerUrl'])
        try:
            result['crash_requests']+=1
            client.call('Browser.crashGpuProcess')
        finally:client.close()
        recovered=wait(lambda:(value:=page()) and value['restored']==1 and value['frames']>before['frames']+10 and value,'No WebGL context recovery')
        advanced=wait(lambda:(value:=page()) and not value['error'] and value['frames']>recovered['frames']+10 and value,
            'WebGL stopped after its first restored frame')
        result['restored_progress']=dict(before=recovered['frames'],after=advanced['frames'])
        recovered=advanced
        mapping_after=scope('scoped');final=joined(mapping_after)
        result['recovered']=dict(page=recovered,renderer=final,scope=mapping_after,pixels=pixels('gpu-loss-after',True))
        if media_probe:media_probe.after_fault()
        controls.tap(*controls.geometry.fixture_write())
        after=wait(lambda:(value:=page()) and value['clicks']==2 and value,'No post-crash trusted input')
        validate_recovery_page(before,after,viewport)
        result['after_input']=after
        controls.open('appearance');capture('gpu-loss-settings');controls.close()
        assert shell('cat '+q(work+'/input-enabled'))=='1'
        for role in ('browser','weston'):
            assert [(row['pid'],row['birth']) for row in mapping['processes'] if row['role']==role]==[
                (row['pid'],row['birth']) for row in mapping_after['processes'] if row['role']==role],role+' was restarted'
        new_gpu=[row for row in mapping_after['processes'] if row['role']=='gpu'];assert len(new_gpu)==1
        assert (new_gpu[0]['pid'],new_gpu[0]['birth'])!=(gpu[0]['pid'],gpu[0]['birth'])
        pid=str(new_gpu[0]['pid'])
        assert shell('readlink /proc/'+pid+'/exe')==runtime+'/pen_browser'
        assert stat_identity(shell('cat /proc/'+pid+'/stat'))['birth']==new_gpu[0]['birth']
        assert '--type=gpu-process' in shell("tr '\\000' ' ' < /proc/"+pid+'/cmdline').split()
        assert shell("awk '{print $4}' /proc/"+pid+'/stat')==str(browser[0]['pid'])
        old=shell('cat /proc/'+str(gpu[0]['pid'])+'/stat 2>/dev/null || true')
        assert not old or stat_identity(old)['birth']!=gpu[0]['birth']
        assert shell('cat '+q(work+'/gpu-profile'))=='gpu'
        assert shell('cat '+q(work+'/browser-session'))==shell('cat '+q(work+'/browser-ready'))==session
        assert shell('readlink /proc/'+owner['pid']+'/exe')==runtime+'/browser-supervisor'
        assert stat_identity(shell('cat /proc/'+owner['pid']+'/stat'))['birth']==owner['starttime']
    finally:
        result['recording'],raw=recorder.close()
    final_raw=packet()
    assert all(final_raw[key]==result['recovered']['renderer'][key] for key in final_raw)
    result['observations']=validate_loss_records(raw,{key:initial[key] for key in final_raw},final_raw)
    result['verified']=True
