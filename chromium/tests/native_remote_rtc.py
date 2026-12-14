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
"""Owned host sender and bounded in-memory signaling, never device capture."""
import hashlib
import json
import math
from pathlib import Path
import re
import signal
import subprocess
import tempfile
import threading
import time
from urllib.parse import urlparse, urlunparse, urlencode
import uuid

from cdp_client import Client, get_json


class RTCSignaling:
    def __init__(self):
        self.lock=threading.Lock()
        self.session=None
        self.values={}

    def begin(self):
        with self.lock:
            self.session=uuid.uuid4().hex
            self.values={}
            return self.session

    def handle(self,request):
        path=urlparse(request.path).path
        if not path.startswith('/_rtc/'):return False
        match=re.fullmatch(r'/_rtc/([0-9a-f]{32})/(offer|answer|sender|sender_ice|receiver_ice)',path)
        with self.lock:
            if not match or match[1]!=self.session:
                request.send_error(404);return True
            name=match[2]
            if request.command=='POST':
                length=request.headers.get('Content-Length','')
                if (not length.isascii() or not length.isdecimal() or not 0<int(length)<=98304 or
                    request.headers.get('Content-Type')!='application/json' or request.headers.get('Transfer-Encoding')):
                    request.send_error(400);return True
                try:
                    request.connection.settimeout(3)
                    value=json.loads(request.rfile.read(int(length)))
                    if name in ('offer','answer'):
                        assert isinstance(value,dict) and set(value)=={'type','sdp'}
                        assert value['type']==name and isinstance(value['sdp'],str) and value['sdp'].startswith('v=0\r\n')
                        assert name not in self.values or self.values[name]==value
                    elif name.endswith('_ice'):
                        assert isinstance(value,list) and len(value)<=64
                        previous=self.values.get(name,[])
                        assert value[:len(previous)]==previous
                        for candidate in value:
                            if candidate is None:continue
                            assert isinstance(candidate,dict) and set(candidate)<= {'candidate','sdpMid','sdpMLineIndex','usernameFragment'}
                            assert isinstance(candidate.get('candidate'),str) and len(candidate['candidate'])<=8192
                            assert candidate.get('sdpMid') is None or isinstance(candidate['sdpMid'],str) and len(candidate['sdpMid'])<=64
                            assert candidate.get('sdpMLineIndex') is None or type(candidate['sdpMLineIndex']) is int and 0<=candidate['sdpMLineIndex']<=32
                            assert candidate.get('usernameFragment') is None or isinstance(candidate['usernameFragment'],str) and len(candidate['usernameFragment'])<=256
                    else:
                        assert isinstance(value,dict) and value.get('role')=='sender' and value.get('mode')=='webrtc'
                    self.values[name]=value
                    result={'accepted':True}
                except (ValueError,AssertionError,TypeError,OSError):
                    request.send_error(400);return True
            elif request.command in ('GET','HEAD'):
                result={'ready':name in self.values,'value':self.values.get(name)}
            else:
                request.send_error(405);return True
        body=json.dumps(result).encode()
        request.send_response(200)
        request.send_header('Content-Type','application/json')
        request.send_header('Cache-Control','no-store')
        request.send_header('Content-Length',str(len(body)));request.end_headers()
        if request.command!='HEAD':request.wfile.write(body)
        return True


class HostRTCSender:
    def __init__(self,url,signaling,output,chrome):
        self.url=url
        self.signaling=signaling
        self.output=Path(output)
        self.chrome=Path(chrome).resolve(strict=True)
        self.process=None
        self.client=None
        self.profile=None
        self.log=None
        self.identity={}

    def start(self):
        self.profile=tempfile.TemporaryDirectory(prefix='remote-rtc-',dir=self.output)
        self.log=(self.output/'host-rtc-chrome.log').open('xb')
        self.identity={'executable':str(self.chrome),'sha256':hashlib.sha256(self.chrome.read_bytes()).hexdigest(),
            'version':subprocess.check_output([str(self.chrome),'--version'],text=True,timeout=10).strip()}
        self.process=subprocess.Popen([str(self.chrome),'--headless=new','--disable-gpu','--no-first-run',
            '--no-default-browser-check','--disable-extensions','--disable-background-networking',
            '--disable-component-update','--no-proxy-server','--autoplay-policy=no-user-gesture-required',
            '--disable-features=WebRtcHideLocalIpsWithMdns','--remote-debugging-address=127.0.0.1',
            '--remote-debugging-port=0','--user-data-dir='+self.profile.name,'about:blank'],
            stdin=subprocess.DEVNULL,stdout=self.log,stderr=subprocess.STDOUT,start_new_session=True)
        self.identity['pid']=self.process.pid
        port=Path(self.profile.name)/'DevToolsActivePort';deadline=time.monotonic()+15
        while time.monotonic()<deadline:
            assert self.process.poll() is None,'Owned host Chrome exited'
            if port.is_file():
                lines=port.read_text().splitlines()
                if len(lines)==2 and lines[0].isdigit():break
            time.sleep(.1)
        else:raise AssertionError('Owned host Chrome did not expose its private CDP endpoint')
        endpoint='http://127.0.0.1:'+lines[0]
        self.identity['browser']=get_json(endpoint+'/json/version')['Browser']
        pages=[item for item in get_json(endpoint+'/json/list') if item['type']=='page']
        assert len(pages)==1,'Owned sender must have exactly one page'
        self.client=Client(pages[0]['webSocketDebuggerUrl'])

    def prepare(self):
        session=self.signaling.begin()
        url=urlunparse(urlparse(self.url)._replace(path='/remote-rtc-seat.html',
            query=urlencode({'role':'sender','session':session}),fragment=''))
        self.client.call('Page.navigate',{'url':url})
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            state=self.observe()
            if state and state.get('started') and state.get('width')==1280:
                assert not state['error'],state
                return session
            if state and state.get('error'):raise AssertionError(state)
            time.sleep(.1)
        raise AssertionError('Host sender did not start its 720p video source')

    def observe(self):
        return self.client.call('Runtime.evaluate',{'expression':'window.mediaResult?.()',
            'returnByValue':True})['result'].get('value')

    def verify(self):
        state=self.observe()
        assert state and not state['error'] and not state['finished'],state
        assert state['role']=='sender' and state['connection']=='connected',state
        assert (state['width'],state['height'],state['sentWidth'],state['sentHeight'])==(1280,720,1280,720),state
        assert state['videoCodec'].lower()=='video/h264' and state['encoded']>=120,state
        assert state['audioCodec'].lower()=='audio/opus' and state['audioPackets']>100,state
        assert state['received']==state['echoed']==8,state
        return {'identity':self.identity,'state':state,'independent_host_sender':True,
            'capture_devices_used':False}

    def close(self):
        if self.client:
            try:self.client.call('Runtime.evaluate',{'expression':'window.stopRemoteMedia?.()'})
            except Exception:pass
            self.client.close();self.client=None
        if self.process:
            if self.process.poll() is None:
                import os
                os.killpg(self.process.pid,signal.SIGTERM)
                try:self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(self.process.pid,signal.SIGKILL);self.process.wait(timeout=5)
            self.identity['exit_code']=self.process.returncode
        if self.log:self.log.close()
        if self.profile:self.profile.cleanup()


class HostRTCReceiver(HostRTCSender):
    """Independent owned host receives only synthetic Pen Browser media."""
    capture_source=False
    recovery_source=False
    soak_seconds=0
    software_source=False
    def start(self):
        super().start()
        executable=(Path('/proc')/str(self.process.pid)/'exe').resolve(strict=True)
        self.identity['actual_executable']=str(executable)
        self.identity['actual_executable_sha256']=hashlib.sha256(executable.read_bytes()).hexdigest()

    def prepare(self):
        session=self.signaling.begin()
        query={'role':'receiver','producer':'pen','session':session}
        if self.capture_source:query['source']='capture'
        if self.recovery_source:
            assert self.capture_source
            query['gpu_loss']='1'
        if self.soak_seconds:
            assert self.recovery_source and self.soak_seconds==900
            query['soak']='900'
        if self.software_source:
            assert self.capture_source and not self.recovery_source
            query['encoder']='software'
        url=urlunparse(urlparse(self.url)._replace(path='/remote-rtc-seat.html',query=urlencode(query),fragment=''))
        self.client.call('Page.navigate',{'url':url})
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            state=self.observe()
            if state and state.get('ready'):break
            time.sleep(.1)
        else:raise AssertionError('Owned host receiver page did not become ready')
        for kind in ('mousePressed','mouseReleased'):
            self.client.call('Input.dispatchMouseEvent',{'type':kind,'x':180,'y':100,'button':'left','clickCount':1})
        return session

    def verify(self):
        state=self.observe()
        assert state and not state['error'] and not state['finished'],state
        assert state['role']=='receiver' and state['producer']=='pen' and state['trusted'],state
        assert state['connection']==state['remoteConnection']=='connected',state
        assert (state['width'],state['height'])==(640,480) and state['videoCodec'].lower()=='video/h264',state
        assert state['decoded']>=120 and state['markerUnique']>=8 and len(set(state['markerIndices']))>=8,state
        assert state['markerIndices']==sorted(set(state['markerIndices'])),state
        assert state['audioCodec'].lower()=='audio/opus' and state['audioPackets']>100 and state['audioRms']>.001,state
        assert state['received']==state['echoed']==8,state
        return {'identity':self.identity,'state':state,'independent_host_receiver':True,'capture_devices_used':False}


class FixedRTCSession:
    def __init__(self,token):
        assert type(token) is str and re.fullmatch('[0-9a-f]{32}',token)
        self.token,self.used=token,False

    def begin(self):
        assert not self.used,'Do not reuse a physical-source signaling session'
        self.used=True
        return self.token


def validate_capture_frame_order(state):
    assert state['frameOrderPolicy']=='rtp-presentation-v1','Unqualified live frame-order policy'
    assert type(state['mediaTimeRegressions']) is int and state['mediaTimeRegressions']>=0
    rows=state['frameTimestamps'];assert isinstance(rows,list) and 8<=len(rows)<=16
    advancing=0
    for index,row in enumerate(rows):
        for key in ('callbackTime','presentationTime','mediaTime'):
            assert type(row[key]) in (int,float) and math.isfinite(row[key]),'Invalid received frame timestamp'
        assert row['callbackTime']>=0 and row['presentationTime']>=0
        assert type(row['rtpTimestamp']) is int and 0<=row['rtpTimestamp']<=0xffffffff
        assert type(row['presentedFrames']) is int and 1<=row['presentedFrames']<=0xffffffff
        if index:
            before=rows[index-1]
            delta=(row['rtpTimestamp']-before['rtpTimestamp'])&0xffffffff
            assert delta<0x80000000,'Received RTP frames went backwards'
            assert row['presentedFrames']>before['presentedFrames'],'Presentation counter did not advance'
            assert row['presentationTime']>=before['presentationTime'] and row['callbackTime']>=before['callbackTime'], \
                'Actual presentation time went backwards'
            advancing+=bool(delta)
    assert advancing>0,'Retained received frames have no RTP progress'
    assert state['frameMediaTime']==rows[-1]['mediaTime'],'Frame summary does not match the retained callback'
    return dict(policy=state['frameOrderPolicy'],retained_frames=len(rows),rtp_advances=advancing,
        media_time_regressions=state['mediaTimeRegressions'],scope='RTP/presentation order, not optical quality or sender-clock accuracy')


class HostCaptureReceiver(HostRTCReceiver):
    """Independent host decodes real authorized sources; never saves raw media."""
    capture_source=True

    def verify(self,expected_echoes=8):
        assert type(expected_echoes) is int and (expected_echoes==8 or self.recovery_source and
            9<=expected_echoes<=(256 if self.soak_seconds==900 else 9))
        state=self.observe()
        assert state and not state['error'] and not state['finished'] and state['trusted'],state
        assert state['role']=='receiver' and state['producer']=='pen' and state['captureSource'] is True,state
        assert state['connection']==state['remoteConnection']=='connected',state
        assert (state['width'],state['height'])==(640,480) and state['videoCodec'].lower()=='video/h264',state
        assert state['decoded']>=120 and state['advancingFrames']>=8 and state['frameMediaTime']>0,state
        order=validate_capture_frame_order(state)
        assert 8<=len(state['frameChecksums'])<=16 and all(type(value) is int and 0<=value<=0xffffffff for value in state['frameChecksums']),state
        assert state['audioCodec'].lower()=='audio/opus' and state['audioPackets']>100 and state['decodedAudioFrames']>=4800,state
        assert state['received']==state['echoed']==expected_echoes,state
        return {'identity':self.identity,'state':state,'independent_host_receiver':True,
            'host_capture_devices_used':False,'real_pen_sources_received':True,'raw_media_saved':False,
            'audio_quality_accepted':False,'camera_scene_quality_accepted':False,'frame_order':order}


class HostCaptureRecoveryReceiver(HostCaptureReceiver):
    recovery_source=True

    def ping(self,expected=9):
        assert type(expected) is int and 9<=expected<=(256 if self.soak_seconds==900 else 9)
        value=self.client.call('Runtime.evaluate',dict(expression='window.pingRemoteCapture()',returnByValue=True))['result'].get('value')
        assert value==expected,'No fresh post-fault DataChannel message'
        return value


class HostCaptureSoakReceiver(HostCaptureRecoveryReceiver):
    soak_seconds=900


class HostSoftwareCaptureReceiver(HostCaptureReceiver):
    software_source=True
