#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Bounded native host WebRTC sender; coded fixture input, never device capture.

Uses documented Gst appsrc, RTP payloader and webrtcbin APIs. Host diagnostic only.
The original HEVC case stays unchanged; H264 is an explicit recovery fixture.
"""
import argparse
import base64
import json
import os
from pathlib import Path
import re
import signal
import struct
import sys
import threading
import time
import gi
gi.require_version('Gst','1.0');gi.require_version('GstWebRTC','1.0');gi.require_version('GstSdp','1.0')
from gi.repository import Gst,GstWebRTC,GstSdp,GLib


class Sender:
    def __init__(self,session,packets):
        self.session=session;self.frames=packets['frames'];self.live=True;self.failed=False;self.offered=False;self.answered=False
        h264=packets.get('codec')=='h264-annexb'
        self.fps=15 if h264 else 10;self.frame_limit=900 if h264 else 300;self.lifetime=70 if h264 else 45
        self.channel_prefix='pen-h264-' if h264 else 'pen-hevc-'
        self.sent=0
        self.pending_ice=[];self.count=0;self.echoes=0;self.input=bytearray();self.lock=threading.Lock();self.began=time.monotonic()
        self.audio_energy=0.0;self.audio_buffers=0
        self.loop=GLib.MainLoop()
        codec='h264' if h264 else 'h265';encoding='H264' if h264 else 'H265'
        size='640,height=360,framerate=15/1' if h264 else '320,height=240,framerate=10/1'
        self.pipeline=Gst.parse_launch('webrtcbin name=rtc bundle-policy=max-bundle '
            'appsrc name=source is-live=true format=time block=true max-bytes=1048576 '
            'caps="video/x-'+codec+',stream-format=byte-stream,alignment=au,width='+size+'" '
            '! '+codec+'parse ! rtp'+codec+'pay pt=96 config-interval=-1 aggregate-mode=zero-latency '
            '! application/x-rtp,media=video,encoding-name='+encoding+',payload=96,clock-rate=90000 ! rtc. '
            'audiotestsrc is-live=true wave=sine freq=440 volume=0.01 ! audioconvert ! audioresample '
            '! audio/x-raw,rate=48000,channels=2 ! opusenc name=encoder bitrate=32000 ! rtpopuspay pt=111 '
            '! application/x-rtp,media=audio,encoding-name=OPUS,payload=111,clock-rate=48000 ! rtc.')
        self.rtc=self.pipeline.get_by_name('rtc');self.source=self.pipeline.get_by_name('source')
        self.pipeline.get_by_name('encoder').get_static_pad('sink').add_probe(Gst.PadProbeType.BUFFER,self.audio_sample)
        for index in range(2):
            transceiver=self.rtc.emit('get-transceiver',index);assert transceiver
            transceiver.set_property('direction',GstWebRTC.WebRTCRTPTransceiverDirection.SENDONLY)
        self.rtc.connect('on-negotiation-needed',lambda *_:GLib.idle_add(self.offer))
        self.rtc.connect('on-ice-candidate',lambda _,index,candidate:self.send('ice',index=index,candidate=candidate))
        self.rtc.connect('notify::connection-state',lambda *_:self.send('connection',state=self.rtc.get_property('connection-state').value_nick))
        self.bus=self.pipeline.get_bus();self.bus.add_signal_watch();self.bus.connect('message',self.message)

    def send(self,event,**fields):
        with self.lock:
            if self.live:print(json.dumps({'session':self.session,'event':event,**fields}),flush=True)

    def fail(self,reason):
        self.failed=True
        self.send('error',reason=reason[:1024]);GLib.idle_add(self.stop);return False

    def offer(self):
        if not self.live or self.offered:return False
        self.offered=True
        def ready(promise,*_):
            reply=promise.get_reply()
            if not reply or not reply.has_field('offer'):self.fail('No native offer');return
            offer=reply.get_value('offer')
            promise=Gst.Promise.new();self.rtc.emit('set-local-description',offer,promise);promise.interrupt()
            self.send('offer',sdp=offer.sdp.as_text())
        self.rtc.emit('create-offer',None,Gst.Promise.new_with_change_func(ready,None,None))
        return False

    def channel_open(self,channel):
        self.sent=8
        for index in range(8):channel.emit('send-string',self.session+':'+str(index))
        self.send('data-open',sent=8)

    def channel_message(self,_,message):
        if message==self.session+':'+str(self.echoes) and self.echoes<getattr(self,'sent',8):self.echoes+=1
        else:self.fail('Unexpected data-channel echo')

    def push(self):
        if not self.live:return False
        if self.count>=self.frame_limit:return self.fail('Coded source frame deadline exceeded')
        row=self.frames[self.count%len(self.frames)];data=base64.b64decode(row['data'],validate=True)
        buffer=Gst.Buffer.new_allocate(None,len(data),None);buffer.fill(0,data)
        buffer.pts=buffer.dts=self.count*Gst.SECOND//self.fps;buffer.duration=Gst.SECOND//self.fps
        if not row['key']:buffer.set_flags(Gst.BufferFlags.DELTA_UNIT)
        flow=self.source.emit('push-buffer',buffer)
        if flow!=Gst.FlowReturn.OK:return self.fail('appsrc flow '+flow.value_nick)
        self.count+=1;return True

    def stats(self):
        if not self.live:return False
        self.send('stats',frames=self.count,echoes=self.echoes,sent=getattr(self,'sent',8),connection=self.rtc.get_property('connection-state').value_nick,
            elapsed=round(time.monotonic()-self.began,3),audio_energy=self.audio_energy,audio_buffers=self.audio_buffers);return True

    def audio_sample(self,pad,probe):
        buffer=probe.get_buffer();ok,mapped=buffer.map(Gst.MapFlags.READ)
        if not ok:self.fail('Cannot map host generated audio');return Gst.PadProbeReturn.REMOVE
        try:
            format=pad.get_current_caps().get_structure(0).get_string('format')
            assert format in ('S16LE','F32LE'),format
            size=2 if format=='S16LE' else 4;code='<h' if size==2 else '<f'
            for offset in range(0,len(mapped.data)-size+1,size*16):
                value=struct.unpack_from(code,mapped.data,offset)[0]/(32768 if size==2 else 1)
                self.audio_energy+=value*value
            self.audio_buffers+=1
        except (AssertionError,TypeError,ValueError,struct.error) as error:
            self.fail('Generated audio validation: '+type(error).__name__)
            return Gst.PadProbeReturn.REMOVE
        finally:buffer.unmap(mapped)
        return Gst.PadProbeReturn.REMOVE if self.audio_buffers>=100 else Gst.PadProbeReturn.OK

    def message(self,_,message):
        if message.type==Gst.MessageType.ERROR:
            error,debug=message.parse_error();self.fail(error.message+' '+str(debug))

    def command(self,value):
        if value.get('session')!=self.session:raise ValueError('Stale host session')
        operation=value.get('op')
        if operation=='stop':self.stop()
        elif operation=='stats':self.stats()
        elif operation=='probe':
            assert getattr(self,'sent',8)==self.echoes==8,'One post-recovery data batch only'
            self.sent=16
            for index in range(8,16):self.channel.emit('send-string',self.session+':'+str(index))
            self.send('data-probe',sent=16)
        elif operation=='answer':
            assert not self.answered and isinstance(value.get('sdp'),str) and 0<len(value['sdp'])<=98304
            status,sdp=GstSdp.SDPMessage.new_from_text(value['sdp']);assert status==GstSdp.SDPResult.OK
            description=GstWebRTC.WebRTCSessionDescription.new(GstWebRTC.WebRTCSDPType.ANSWER,sdp)
            def ready(promise,*_):
                def applied():
                    self.answered=True
                    for index,candidate in self.pending_ice:self.rtc.emit('add-ice-candidate',index,candidate)
                    self.pending_ice.clear();self.send('answer-set');return False
                GLib.idle_add(applied)
            self.rtc.emit('set-remote-description',description,Gst.Promise.new_with_change_func(ready,None,None))
        elif operation=='ice':
            index=value.get('index');candidate=value.get('candidate')
            assert type(index) is int and 0<=index<=32 and isinstance(candidate,str) and 0<len(candidate)<=8192
            if self.answered:self.rtc.emit('add-ice-candidate',index,candidate)
            else:
                assert len(self.pending_ice)<64;self.pending_ice.append((index,candidate))
        else:raise ValueError('Unknown sender command')

    def read(self,fd,condition):
        try:
            data=os.read(fd,65536)
            if not data:self.stop();return False
            self.input.extend(data)
            assert len(self.input)<=196608,'Unbounded host control input'
            while b'\n' in self.input:
                row,_,self.input=self.input.partition(b'\n')
                self.command(json.loads(row))
        except (AssertionError,ValueError,TypeError,OSError) as error:return self.fail(type(error).__name__+': '+str(error))
        return self.live

    def stop(self):
        if not self.live:return False
        self.send('stopping',frames=self.count,echoes=self.echoes)
        self.live=False;self.pipeline.set_state(Gst.State.NULL);self.loop.quit();return False

    def run(self):
        GLib.io_add_watch(sys.stdin.fileno(),GLib.IO_IN|GLib.IO_HUP,self.read)
        for number in (signal.SIGINT,signal.SIGTERM):GLib.unix_signal_add(GLib.PRIORITY_DEFAULT,number,self.stop)
        GLib.timeout_add_seconds(getattr(self,'lifetime',45),lambda:self.fail('Host lifetime deadline exceeded'))
        self.pipeline.set_state(Gst.State.PLAYING)
        channel=self.rtc.emit('create-data-channel',getattr(self,'channel_prefix','pen-hevc-')+self.session,None);assert channel
        channel.connect('on-open',self.channel_open);channel.connect('on-message-string',self.channel_message)
        self.channel=channel
        GLib.timeout_add(1000//getattr(self,'fps',10),self.push);GLib.timeout_add_seconds(2,self.stats)
        self.send('ready',gst=Gst.version(),coded_input=True,capture_devices=False)
        try:self.loop.run()
        finally:self.stop()
        return 1 if self.failed else 0


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--session',required=True);parser.add_argument('--packets',type=Path,required=True)
    args=parser.parse_args();assert re.fullmatch('[0-9a-f]{32}',args.session)
    packets=json.loads(args.packets.read_text())
    assert (packets['codec']=='hev1.1.6.L63.B0' and len(packets['frames'])==12) or (
        packets['codec']=='h264-annexb' and len(packets['frames'])==720 and
        (packets['width'],packets['height'],packets['fps'])==(640,360,15))
    Gst.init(None);return Sender(args.session,packets).run()


if __name__=='__main__':raise SystemExit(main())
