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
"""Independent host RTP receiver across one owned GPU-service loss."""
import base64
import hashlib
import json
from pathlib import Path
import queue
import re
import shlex
import shutil
import subprocess
import time
from cdp_client import Client,get_json
from generate_gpu_rtc_packets import access_units
from native_gpu_media_recovery import verify_fixture
from native_hevc_rtc import HostHevcSender
from native_media_checks import validate_gpu_mpp_output
from native_media_resources import sample_media_memory
from native_process_sample import device_fd_present
from miniapp_rotation_trial import scanout_point


def verify_rtc_fixture(directory):
    directory=Path(directory).resolve(strict=True);fixture=verify_fixture(directory)
    assert (directory/'gpu-recovery-rtc.js').read_bytes()==Path(__file__).with_name('fixtures').joinpath('gpu-recovery-rtc.js').read_bytes()
    path=directory/'gpu-rtc-packets.json';assert not path.is_symlink() and 0<path.stat().st_size<1048576
    packets=json.loads(path.read_text())
    assert packets['codec']=='h264-annexb' and packets['host_encoding_only'] is True
    assert (packets['width'],packets['height'],packets['fps'])==(640,360,15) and len(packets['frames'])==720
    assert packets['generator_sha256']==hashlib.sha256(Path(__file__).with_name('generate_gpu_rtc_packets.py').read_bytes()).hexdigest()
    assert packets['fixture_manifest_sha256']==hashlib.sha256((directory/'gpu-media-fixture.json').read_bytes()).hexdigest()
    assert packets['video_sha256']==fixture['files']['gpu-recovery-h264.mp4']
    command=[str(Path(shutil.which('ffmpeg')).resolve(strict=True)),'-hide_banner','-loglevel','error',
        '-i',str(directory/'gpu-recovery-h264.mp4'),'-an','-c:v','copy','-bsf:v',
        'h264_mp4toannexb,h264_metadata=aud=insert','-f','h264','pipe:1']
    assert packets['command']==command
    units=access_units(subprocess.check_output(command,timeout=30));assert len(units)==720
    for index,(row,(payload,key)) in enumerate(zip(packets['frames'],units)):
        assert row['timestamp']==round(index*1000000/15) and type(row['key']) is bool and row['key']==key
        assert base64.b64decode(row['data'],validate=True)==payload
    return fixture


def validate_continuity(before,after):
    for value in (before,after):
        assert value['started'] and not value['stopped'] and not value['error']
        assert value['peers']==value['offers']==1 and value['connection']=='connected'
        assert value['backwards']==value['invalid']==0
        assert value['video']['codec'].lower()=='video/h264' and value['audio']['codec'].lower()=='audio/opus'
        assert (value['video']['width'],value['video']['height'])==(640,360)
        assert value['audioContext']=='running' and value['heldAudioSource']
    assert before['session']==after['session'] and before['tracks']==after['tracks']
    assert len(before['tracks'])==2 and {row['kind'] for row in before['tracks']}=={'audio','video'}
    assert after['frames']>before['frames']+15 and after['presented']>before['presented']+10
    assert after['time']>before['time'] and after['audioFrames']>before['audioFrames']+48000
    assert after['audioEnergy']>before['audioEnergy']>0
    assert after['audio']['packets']>before['audio']['packets']
    assert (before['received'],after['received'])==(8,16)


class GpuRtcRecovery:
    def __init__(self,endpoint,shell,work,runtime,scope,capture,output,fixture,directory,tools,session,evidence):
        self.shell,self.work,self.runtime,self.scope,self.capture,self.output=shell,work,runtime,scope,capture,output
        self.fixture,self.session=fixture,session;self.before=None;self.host_ice=self.remote_ice=0
        self.result=dict(verified=False,phases=[],capture_devices_used=False,peer_rebuilt=False)
        evidence['gpu_rtc_recovery']=self.result
        pages=[row for row in get_json(endpoint+'/json/list') if row['type']=='page'];assert len(pages)==1
        self.sender=HostHevcSender(tools,Path(directory)/'gpu-rtc-packets.json',output,session)
        self.client=Client(pages[0]['webSocketDebuggerUrl'])

    def evaluate(self,expression):
        reply=self.client.call('Runtime.evaluate',dict(expression=expression,returnByValue=True,awaitPromise=True))
        assert 'exceptionDetails' not in reply,reply
        return reply['result'].get('value')

    def read(self):
        value=self.evaluate('window.gpuRtcProbe?.()')
        if value:
            self.result['last_receiver']=value
            assert value['session']==self.session and not value['error'],value
            assert value['started'] and not value['stopped'] and value['peers']==1
            assert value['backwards']==value['invalid']==0,value
        return value

    def pump(self):
        self.sender.poll()
        for row in self.sender.ice[self.host_ice:]:
            assert self.evaluate('window.addGpuRtcIce('+','.join(map(json.dumps,(self.session,row['index'],row['candidate'])))+')') is True
        self.host_ice=len(self.sender.ice)
        value=self.read()
        if value:
            for row in value['ice'][self.remote_ice:]:self.sender.send('ice',index=row['sdpMLineIndex'],candidate=row['candidate'])
            self.remote_ice=len(value['ice'])
        self.result['ice_counts']=dict(host=self.host_ice,receiver=self.remote_ice)
        self.result['sender_stats']=self.sender.latest.get('stats',{})
        return value

    def phase(self,name):
        from PIL import Image
        mapping=self.scope('scoped');gpu=next(row for row in mapping['processes'] if row['role']=='gpu')
        pid=gpu['pid'];deadline=time.monotonic()+20;q=shlex.quote
        while True:
            value=self.pump();log=self.shell('cat '+q(self.work+'/chromium.log'))
            reports=[int(n) for n in re.findall(r'^\['+str(pid)+r':[0-9]+:[^\n]*PenMppVideoDecoder frames=([0-9]+)',log,re.M)]
            self.result['last_native_reports']=reports
            ready=(value and value['connection']=='connected' and value.get('video',{}).get('decoded',0)>=120
                and value['frames']>=120 and value['presented']>30 and value['audioFrames']>=48000
                and value['audioEnergy']>1e-10 and value.get('audio',{}).get('packets',0)>100
                and value['received']==(16 if self.before else 8)
                and self.sender.latest.get('stats',{}).get('echoes')==(16 if self.before else 8))
            if ready and reports and max(reports)>=120:break
            assert time.monotonic()<deadline,('No independent RTC/new-owner MPP progress',pid,value,self.result['sender_stats'],reports)
            time.sleep(.2)
        assert value['video']['codec'].lower()=='video/h264' and value['audio']['codec'].lower()=='audio/opus'
        live=next(row for row in self.scope('scoped')['processes'] if row['role']=='gpu')
        assert (live['pid'],live['birth'])==(pid,gpu['birth'])
        assert all(any('/'+library in path for path in live['private_video_maps']) for library in ('libpen_mpp.so','librockchip_mpp.so'))
        assert device_fd_present(self.shell,pid,live['birth'],'/dev/mpp_service')
        if self.before:
            assert (pid,live['birth'])!=(self.before['gpu']['pid'],self.before['gpu']['birth'])
            validate_continuity(self.before['page'],value)
        frame=self.evaluate('window.gpuRtcSnapshot()')
        assert (frame['width'],frame['height'])==(640,360) and frame['format'] in ('RGBX','BGRX','RGBA','BGRA')
        palette=sorted({tuple(row['rgb']) for row in self.fixture['oracle']})
        expected=min(palette,key=lambda color:max(abs(a-b) for a,b in zip(color,frame['rgb'])))
        assert len(frame['rgb'])==3 and max(abs(a-b) for a,b in zip(expected,frame['rgb']))<=8
        time.sleep(.2);label='gpu-rtc-'+name;self.capture(label)
        image=Image.open(self.output/(label+'.png')).convert('RGB');assert image.size==(568,1210)
        points=[scanout_point(x,80+y,568,1210,180) for x,y in ((160,430),(180,450),(200,470))]
        pixels=[image.getpixel(point) for point in points]
        assert all(max(abs(a-b) for a,b in zip(pixel,expected))<=8 for pixel in pixels)
        paused=self.read();assert self.evaluate('window.gpuRtcResume()') is True
        while True:
            resumed=self.pump()
            if resumed and not resumed['paused'] and resumed['presented']>paused['presented']+1:break
            assert time.monotonic()<deadline,'RTC did not resume active presentation'
            time.sleep(.1)
        record=dict(name=name,page=value,gpu=live,scope=mapping,native_reports=reports,
            output=validate_gpu_mpp_output(log),snapshot=frame,expected=expected,pixels=pixels,
            source_palette_count=len(palette),resources=sample_media_memory(self.shell,self.runtime))
        self.result['phases'].append(record)
        return record

    def before_fault(self):
        value=self.read();assert value and value['started'] and value['offers']==0
        self.sender.start();offer=self.sender.wait('offer')
        assert 'h264/90000' in offer['sdp'].lower() and 'opus/48000' in offer['sdp'].lower()
        answer=self.evaluate('window.applyGpuRtcOffer('+json.dumps(self.session)+','+json.dumps(offer['sdp'])+')')
        assert answer['type']=='answer' and 'h264/90000' in answer['sdp'].lower()
        self.result.update(offer_sha256=hashlib.sha256(offer['sdp'].encode()).hexdigest(),
            answer_sha256=hashlib.sha256(answer['sdp'].encode()).hexdigest(),
            sdp_summary={name:[line for line in value['sdp'].splitlines() if line.startswith((
                'm=','a=rtpmap:','a=fmtp:','a=group:','a=send','a=recv','a=inactive'))]
                for name,value in (('offer',offer),('answer',answer))})
        self.sender.send('answer',sdp=answer['sdp']);self.before=self.phase('before')

    def after_fault(self):
        self.sender.send('probe');self.phase('after');self.result['verified']=True

    def close(self):
        try:
            try:
                self.result['failure_or_final_receiver']=self.evaluate('window.gpuRtcProbe?.()')
            except Exception as error:
                self.result['terminal_observation_error']=type(error).__name__
            finally:
                # Quiesce the producer before closing its remote transport.
                self.sender.close();self.result['sender']=self.sender.identity
                terminal=[]
                for _ in range(512):
                    try:value=self.sender.events.get_nowait()
                    except queue.Empty:break
                    if value['event'] not in ('offer','ice'):terminal.append(value)
                self.result['sender_terminal_events']=terminal
                self.result['sender_events']={key:value for key,value in self.sender.latest.items() if key not in ('offer','ice')}
                self.result['host_sender_closed']=self.sender.process is None or self.sender.process.poll() is not None
                self.result['host_reader_closed']=self.sender.reader is None or not self.sender.reader.is_alive()
            assert self.evaluate('window.stopGpuRtc?.()') is True
            gpu=next(row for row in self.scope('scoped')['processes'] if row['role']=='gpu')
            deadline=time.monotonic()+5
            while device_fd_present(self.shell,gpu['pid'],gpu['birth'],'/dev/mpp_service'):
                assert time.monotonic()<deadline,'MPP retained after RTC close';time.sleep(.1)
            self.result['mpp_device_closed']=True
            if self.result['verified']:
                assert self.result['host_sender_closed'] and self.result['host_reader_closed']
                assert self.sender.identity.get('exit_code')==0 and not any(value['event']=='error' for value in terminal), \
                    'Verified RTC run has an unclean independent sender exit'
        finally:self.client.close()
