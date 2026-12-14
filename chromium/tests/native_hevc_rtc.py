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
"""Independent native sender -> browser HEVC/Opus/SCTP acceptance."""
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import signal
import subprocess
import sys
import threading
import time
import uuid
from host_rtc_tools import verify_host_tools,environment
from miniapp_rotation_trial import raw_point
from native_process_sample import device_fd_present, stat_identity
from native_mse_checks import hevc_presentation_order


class HostHevcSender:
    def __init__(self,tools,packets,output,session):
        self.tools=Path(tools).resolve();self.packets=Path(packets).resolve();self.output=Path(output);self.session=session
        verify_host_tools(self.tools)
        self.process=None;self.reader=None;self.log=None;self.events=queue.Queue(maxsize=512)
        self.latest={};self.ice=[];self.identity={};self.closed=False

    def start(self):
        source=Path(__file__).with_name('gst_hevc_sender.py')
        payload=source.read_bytes();snapshot=self.output/'host-hevc-sender.py'
        with snapshot.open('xb') as stream:stream.write(payload)
        self.identity={'kind':'independent-native-host-webrtc','sender_source_sha256':hashlib.sha256(payload).hexdigest(),
            'source_snapshot':snapshot.name,
            'tools_manifest_sha256':hashlib.sha256((self.tools/'host-tools.json').read_bytes()).hexdigest(),
            'packets_sha256':hashlib.sha256(self.packets.read_bytes()).hexdigest(),'capture_devices_used':False,'source_encoding_on_host_only':True}
        self.log=(self.output/'host-hevc-rtc.log').open('xb')
        self.process=subprocess.Popen(['/usr/bin/python3',str(snapshot),'--session',self.session,'--packets',str(self.packets)],
            env=environment(self.tools),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.log,
            text=True,start_new_session=True)
        self.identity['pid']=self.process.pid
        def read():
            try:
                for line in self.process.stdout:
                    assert len(line)<=131072,'Unbounded host reply'
                    value=json.loads(line);assert value.get('session')==self.session
                    self.events.put_nowait(value)
            except Exception as error:
                self.events.put_nowait({'session':self.session,'event':'error','reason':type(error).__name__})
        self.reader=threading.Thread(target=read,daemon=True);self.reader.start()
        self.wait('ready',10)

    def poll(self):
        while True:
            try:value=self.events.get_nowait()
            except queue.Empty:break
            if value['event']=='error':raise AssertionError(('Native sender error',value))
            self.latest[value['event']]=value
            if value['event']=='ice':
                assert len(self.ice)<64;self.ice.append(value)
        assert self.process and self.process.poll() is None,('Native sender exited',self.process.returncode if self.process else None)
        return self.latest

    def wait(self,event,seconds=10):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            self.poll()
            if event in self.latest:return self.latest[event]
            time.sleep(.05)
        raise AssertionError('No native sender event: '+event)

    def send(self,op,**fields):
        assert self.process and self.process.poll() is None
        self.process.stdin.write(json.dumps({'session':self.session,'op':op,**fields})+'\n');self.process.stdin.flush()

    def close(self):
        if self.closed:return
        self.closed=True
        if self.process:
            if self.process.poll() is None:
                try:self.send('stop')
                except (BrokenPipeError,OSError):pass
                try:self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(self.process.pid,signal.SIGTERM)
                    try:self.process.wait(timeout=3)
                    except subprocess.TimeoutExpired:
                        os.killpg(self.process.pid,signal.SIGKILL);self.process.wait(timeout=5)
            if self.reader:self.reader.join(timeout=3)
            self.process.stdin.close();self.process.stdout.close()
            self.identity['exit_code']=self.process.returncode
        if self.log:self.log.close()


def run_hevc_rtc(endpoint,shell,inject,work,runtime,serial,evidence,profile,accelerated,tools,directory,output,audio_graph='element',audio_trace=False,audio_close=False,audio_cycle=False):
    from cdp_client import Client,get_json
    from native_hevc_checks import verify_fixture
    import shlex
    verify_fixture(directory)
    session=uuid.uuid4().hex
    sender=HostHevcSender(tools,Path(directory)/'hevc-packets.json',output,session)
    result={'completed':False,'same_browser_loopback':False,'capture_devices_used':False,'audio_graph':audio_graph}
    evidence['hevc_rtc']=result
    trace=None;trace_started=None;trace_done=False
    presentation_samples=0
    page=next(page for page in get_json(endpoint+'/json/list') if page['type']=='page')
    client=Client(page['webSocketDebuggerUrl'])
    def read():return client.call('Runtime.evaluate',{'expression':'window.hevcProbe?.()','returnByValue':True})['result'].get('value')
    def evaluate(expression):return client.call('Runtime.evaluate',{'expression':expression,'awaitPromise':True,'returnByValue':True})['result'].get('value')
    def finish_trace():
        nonlocal trace,trace_done
        current=trace;trace=None;trace_done=True
        result['audio_clock_window']['elapsed_seconds']=round(time.monotonic()-trace_started,3)
        result['audio_clock_trace']=current.finish()
    def wait(check,label,seconds=10):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            state=read();assert not state or not state['error'],state
            if check(state):return state
            time.sleep(.1)
        raise AssertionError((label,read()))
    try:
        client.call('Page.reload',{});wait(lambda value:value and value['phase']=='idle','No fresh RTC fixture')
        assert evaluate('window.configureHEVC("rtc",'+json.dumps(session)+','+json.dumps(audio_graph)+')') is True
        button=read()['button']
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            rows=shell('cat '+shlex.quote(work+'/weston.log'))
            gates=re.findall(r'Pen diagnostic touch gate: (enabled|blocked) reason=([^\s]+)',rows)
            if gates and gates[-1]==('enabled','clear'):break
            time.sleep(.1)
        else:raise AssertionError('RTC native input admission did not clear')
        x,y=raw_point(button['x']+button['width']/2,profile.inset+button['y']+button['height']/2,*profile.screen,profile.crop)
        inject(f'tap {x} {y}')
        wait(lambda value:value and value['phase']=='waiting-offer' and value['trusted'],'RTC receiver was not physically started')
        before=shell('cat '+shlex.quote(work+'/chromium.log'))
        if audio_trace:
            result['trace_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                for name in ('audio_clock_trace.py','native_hevc_rtc.py','memory_trace.py','cdp_client.py')}
        sender.start();offer=sender.wait('offer')
        result['offer_sha256']=hashlib.sha256(offer['sdp'].encode()).hexdigest()
        assert 'h265/90000' in offer['sdp'].lower() and 'opus/48000' in offer['sdp'].lower(),'Offer codec mismatch'
        answer=evaluate('window.applyHEVCOffer('+json.dumps(session)+','+json.dumps(offer['sdp'])+')')
        assert answer and answer['type']=='answer' and 'h265/90000' in answer['sdp'].lower(),'Answer codec mismatch'
        result['answer_sha256']=hashlib.sha256(answer['sdp'].encode()).hexdigest()
        sender.send('answer',sdp=answer['sdp'])
        host_index=remote_index=0;deadline=time.monotonic()+24
        while time.monotonic()<deadline:
            sender.poll()
            for candidate in sender.ice[host_index:]:
                assert evaluate('window.addHEVCHostIce('+json.dumps(session)+','+json.dumps(candidate['index'])+','+json.dumps(candidate['candidate'])+')') is True
            host_index=len(sender.ice)
            state=read();assert state and not state['error'],state
            presentation_samples=hevc_presentation_order(state,presentation_samples)['samples']
            if audio_trace and not trace_done:
                if trace and time.monotonic()-trace_started>=2:
                    finish_trace()
                elif not trace and state.get('connection')=='connected' and state.get('rtcAudio',{}).get('packets',0)>100 and state.get('rtcVideo',{}).get('decoded',0)>=20:
                    from audio_clock_trace import AudioClockTrace
                    browser=Client(get_json(endpoint+'/json/version')['webSocketDebuggerUrl'])
                    trace=AudioClockTrace(browser,Path(output)/'audio-clock.json');trace_started=time.monotonic()
                    result['audio_clock_window']=dict(target_seconds=2,started_connected=True,
                        start_audio_packets=state['rtcAudio']['packets'],start_video_decoded=state['rtcVideo']['decoded'])
            for candidate in state.get('ice',[])[remote_index:]:
                sender.send('ice',index=candidate['sdpMLineIndex'],candidate=candidate['candidate'])
            remote_index=len(state.get('ice',[]))
            if (state.get('connection')=='connected' and state.get('rtcVideo',{}).get('decoded',0)>=125 and
                state.get('rtcFrames',0)>=120 and state.get('decodedAudioFrames',0)>=48000 and
                state.get('rtcAudio',{}).get('packets',0)>100 and state.get('audioEnergy',0)>1e-10 and
                state.get('received')==8 and sender.latest.get('stats',{}).get('echoes')==8):break
            time.sleep(.1)
        else:raise AssertionError(('No actual independent HEVC/Opus/data progress',state,{key:value for key,value in sender.latest.items() if key not in ('offer','ice')}))
        assert state['rtcVideo']['codec'].lower()=='video/h265' and state['rtcAudio']['codec'].lower()=='audio/opus',state
        assert state['rtcVideo']['width']==320 and state['rtcVideo']['height']==240,state
        assert presentation_samples==state['rtcFrames'] and presentation_samples>=120,'Unobserved RTC decoded frame'
        assert len({sample['marker'] for sample in state['rtcPixels']})>=6,state
        segment=shell('cat '+shlex.quote(work+'/chromium.log'))[len(before):]
        assert re.search(r'PenMppVideoDecoder initialized codec=HEVC[^\n]*low_delay=1[^\n]*output='+('dmabuf' if accelerated else 'shm'),segment),segment
        reports=[int(value) for value in re.findall(r'PenMppVideoDecoder frames=(\d+)',segment)]
        assert reports and max(reports)>=120 and 'PenMppVideoDecoder failed' not in segment,segment
        assert sender.latest['stats']['audio_energy']>1e-8 and sender.latest['stats']['audio_buffers']>0,sender.latest['stats']
        scope=json.loads(subprocess.check_output([sys.executable,str(Path(__file__).with_name('collect_gpu_scope.py')),
            '--serial',serial,'--runtime',runtime,'--scope','scoped' if accelerated else 'cpu-vpu'],text=True,stdin=subprocess.DEVNULL,timeout=45))
        gpu=next(row for row in scope['processes'] if row['role']=='gpu')
        owner=stat_identity(shell('cat /proc/'+str(gpu['pid'])+'/stat'))
        assert owner['birth']==gpu['birth'],'Decoder process changed during scope collection'
        assert device_fd_present(shell,gpu['pid'],owner['birth'],'/dev/mpp_service'), 'No active MPP device during RTC'
        assert stat_identity(shell('cat /proc/'+str(gpu['pid'])+'/stat'))['birth']==owner['birth']
        if trace:
            finish_trace()
        if audio_close:
            from native_webaudio_context_checks import run_context_close
            result['context_check_source_sha256']=hashlib.sha256(Path(__file__).with_name('native_webaudio_context_checks.py').read_bytes()).hexdigest()
            run_context_close(evaluate,read,lambda:Client(get_json(endpoint+'/json/version')['webSocketDebuggerUrl']),output,session,result,audio_cycle)
        result.update(completed=True,final=state,sender=sender.identity,sender_stats=sender.latest.get('stats'),scope=scope,
            native_log=segment,mpp_device=True,host_ice_count=host_index,receiver_ice_count=remote_index,pending_home=True,
            presentation=hevc_presentation_order(state,presentation_samples))
        return sender
    except BaseException:
        try:result['failure_state']=read()
        except Exception as error:result['failure_read_error']=type(error).__name__
        result['sender_events']={key:value for key,value in sender.latest.items() if key not in ('offer','ice')}
        if trace:
            try:finish_trace()
            except Exception as error:
                result['audio_clock_trace_error']=dict(type=type(error).__name__,reason=str(error)[:160])
        sender.close();raise
    finally:
        if trace:trace.close()
        client.close()
