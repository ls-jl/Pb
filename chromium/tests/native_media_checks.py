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
"""Bounded read-only media checks inside the actual native MiniApp session."""
import hashlib
import http.server
import json
import os
import re
import threading
import time
import urllib.request
from urllib.parse import urlparse

def validate_audio_route(rows,runtime,library_profile='bundled'):
    assert library_profile in ('bundled','firmware')
    def provider_matches(row):
        libraries=[name for name in row['libraries'] if '/libasound.so' in name]
        if library_profile=='bundled':
            return bool(libraries) and all(name.startswith(runtime+'/lib/libasound.so') for name in libraries)
        return bool(libraries) and all(re.fullmatch(r'/usr/lib/libasound\.so\.2(?:\.\d+)*',name) for name in libraries) and \
            all(flag in row.get('command',[]) for flag in (
                '--pen-runtime','--type=utility','--utility-sub-type=audio.mojom.AudioService',
                '--alsa-output-device=default','--pen-audio-library=firmware'))
    matched=[row['pid'] for row in rows if row['playback_nodes'] and
        provider_matches(row) and
        any(library.endswith('/libasound_module_pcm_rockaa.so') for library in row['libraries'])]
    assert matched,'No single owned AudioService retains the requested ALSA provider, firmware effects and playback PCM'
    return matched


def validate_gpu_mpp_output(log,codec='h264'):
    assert codec in ('h264','hevc')
    count=log.count('PenMppVideoDecoder initialized codec='+('HEVC' if codec=='hevc' else 'H264'))
    modes=re.findall(r'PenMppVideoDecoder initialized[^\n]*output=(\w+) cacheable_requested=([01])',log)
    assert count and len(modes)==count and set(modes)=={('dmabuf','0')},'GPU decode must not silently use the CPU-copy experiment'
    return {'output':'dmabuf','cacheable_requested':False,'initializations':count}


def validate_mpp(events, samples, log, runtime, mode='local', backend='legacy'):
    assert backend in ('legacy','direct')
    direct=backend=='direct'
    expected_decoder='PenMppVideoDecoder' if direct else 'V4L2VideoDecoder'
    properties={}
    for event in events:
        for item in event.get('params',{}).get('properties',[]):
            properties[item['name']]=item['value']
    if mode in ('local','mse'):
        assert properties.get('kVideoDecoderName')==expected_decoder,properties
        assert properties.get('kIsPlatformVideoDecoder')=='true',properties
        decoder=expected_decoder
    else:
        assert mode=='webrtc'
        final=samples[-1]['page']
        decoder=final['videoDecoder']
        assert final['videoCodec'].lower()=='video/h264' and final['decoded']>30,final
        # M150 exposes these fingerprinting fields only while real device
        # capture is active. Do not grant capture to certify receive-only RTC.
        if decoder:assert ('PenMpp' if direct else 'V4L2') in decoder,final
        if final['powerEfficientDecoder'] is not None:assert final['powerEfficientDecoder'] is True,final
        if not decoder:decoder='MPP native evidence; webpage hardware stats redacted'
    active=[]
    active_samples=[]
    for sample in samples:
        sample_active=[]
        for gpu in sample['native'].get('gpu_decode',[]):
            libraries=gpu['libraries']
            if direct:assert not any('libv4l-rkmpp.so' in name for name in libraries),'Legacy plugin loaded in direct MPP trial'
            required_library=runtime+('/lib/libpen_mpp.so.1' if direct else '/lib/libv4l/plugins/libv4l-rkmpp.so')
            if (required_library in libraries and
                any(name.startswith(runtime+'/lib/librockchip_mpp.so') for name in libraries) and
                '/dev/mpp_service' in gpu['nodes']):
                active.append(gpu['pid']);sample_active.append(gpu['pid'])
        active_samples.append(sample_active)
    assert active,'No owned GPU decoder mapped MPP/plugin and opened the actual MPP device'
    assert all(active_samples[-3:]),'MPP device/library evidence disappeared in final samples'
    if mode=='mse':
        assert all(active_samples),'MPP evidence disappeared during adaptive playback'
    assert len(set(active))==1,'GPU decoder restarted during this bounded trial'
    pattern=r'PenMppVideoDecoder frames=(\d+)' if direct else r'DEC FPS:\s*[\d.]+\s*\|\| Frames:\s*(\d+)'
    frames=[int(value) for value in re.findall(pattern,log)]
    assert frames and max(frames)>=30,'MPP initialization is not decoded-frame progress'
    if direct and mode=='webrtc':
        delays=re.findall(r'PenMppVideoDecoder initialized codec=H264[^\n]*low_delay=([01])',log)
        assert delays and set(delays)=={'1'},'Receive-only RTC did not retain its requested low-delay mode'
    return {'mode':mode,'backend':backend,'decoder':decoder,'platform':True,'gpu_pids':sorted(set(active)),
            'mpp_frame_reports':frames,'verified':True}

def start_fixture_server(directory, url, files=('media-seat.html','test-720p30.mp4'), signaling=None):
    parsed=urlparse(url)
    assert parsed.scheme=='http' and parsed.hostname and parsed.port is not None
    assert files and (len(files)<=2 or files in (
        ('mse-seat.html','mse-720.mp4','mse-360.mp4'),
        ('rotation-seat.html','rotation-webgl.js','compare-scroll.html'),
        ('rotation-seat.html','rotation-webgl.js','dialog-seat.html'),
        ('rotation-seat.html','rotation-webgl.js','native-webgl-performance.html'),
        ('rotation-seat.html','rotation-webgl.js','media-seat.html','test-720p30.mp4'),
        ('rotation-seat.html','rotation-webgl.js','mse-seat.html','mse-720.mp4','mse-360.mp4'),
        ('rotation-seat.html','rotation-webgl.js','remote-rtc-seat.html','test-720p30.mp4')))
    if signaling is not None:
        from native_remote_rtc import RTCSignaling
        assert isinstance(signaling,RTCSignaling) and 'remote-rtc-seat.html' in files
    assert all('/' not in name and name not in ('.','..') for name in files)
    assert all((directory/name).is_file() for name in files)
    paths={'/'+name for name in files}
    class Handler(http.server.SimpleHTTPRequestHandler):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,directory=str(directory),**kwargs)
        def send_head(self):
            path=urlparse(self.path).path
            self.remaining=None
            if path not in paths:
                self.send_error(404)
                return None
            if path.endswith('.mp4'):
                stream=(directory/path[1:]).open('rb')
                size=os.fstat(stream.fileno()).st_size
                start,end=0,size-1
                requested=self.headers.get('Range','')
                match=re.fullmatch(r'bytes=([0-9]{0,20})-([0-9]{0,20})',requested)
                partial=bool(match and any(match.groups()))
                if partial:
                    first,last=match.groups()
                    if first:
                        start=int(first);end=min(int(last),size-1) if last else size-1
                    else:start=max(0,size-int(last))
                    if start>=size or start>end:
                        stream.close();self.send_response(416)
                        self.send_header('Content-Range',f'bytes */{size}')
                        self.send_header('Content-Length','0');self.end_headers();return None
                self.send_response(206 if partial else 200)
                self.send_header('Content-Type','video/mp4');self.send_header('Accept-Ranges','bytes')
                self.remaining=max(0,end-start+1)
                self.send_header('Content-Length',str(self.remaining))
                if partial:
                    self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
                    with self.server.range_lock:
                        self.server.range_count+=1
                        if len(self.server.range_requests)<32:self.server.range_requests.append({'method':self.command,'start':start,'end':end})
                self.end_headers();stream.seek(start);return stream
            return super().send_head()
        def copyfile(self,source,output):
            if self.remaining is None:return super().copyfile(source,output)
            try:
                while self.remaining:
                    chunk=source.read(min(65536,self.remaining))
                    if not chunk:break
                    output.write(chunk);self.remaining-=len(chunk)
            except (BrokenPipeError,ConnectionResetError):pass
        def do_GET(self):
            if signaling is not None and signaling.handle(self):return
            parsed=urlparse(self.path)
            if '/settings-seat.html' in paths and parsed.path=='/settings-seat.html' and parsed.query=='probe=headers':
                body=json.dumps({'language':self.headers.get('Accept-Language',''),
                    'ua':self.headers.get('User-Agent','')}).encode()
                self.send_response(200);self.send_header('Content-Type','application/json')
                self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(body)))
                self.end_headers();self.wfile.write(body)
                return
            super().do_GET()
        def do_HEAD(self):
            if signaling is not None and signaling.handle(self):return
            super().do_HEAD()
        def do_POST(self):
            if signaling is not None and signaling.handle(self):return
            self.send_error(405)
        def log_message(self,*_):pass
    server=http.server.ThreadingHTTPServer((parsed.hostname,parsed.port),Handler)
    server.range_lock=threading.Lock();server.range_count=0;server.range_requests=[]
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    return server,thread


def run_media_checks(endpoint, mode, accelerated, tap, native_sample, evidence, color=False, volume=None, transitions=False):
    from cdp_client import Client, get_json
    browser = Client(get_json(endpoint + '/json/version')['webSocketDebuggerUrl'])
    pages=[item for item in get_json(endpoint + '/json/list') if item['type']=='page']
    assert len(pages)==1,'Media trial requires one actual active page'
    target=pages[0]
    page = Client(target['webSocketDebuggerUrl'])
    result = {'mode': mode, 'samples': [], 'media_events': [], 'verified': False}
    evidence['media_checks'] = result
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(target['url'],timeout=5) as response:
            body = response.read(131073)
            assert len(body)<=131072 and response.headers.get_content_type()=='text/html'
            result['served_fixture_sha256']=hashlib.sha256(body).hexdigest()
        page.call('Media.enable')
        deadline = time.monotonic() + 10
        ready = None
        while time.monotonic() < deadline:
            ready = page.call('Runtime.evaluate', {
                'expression': 'window.mediaResult?.()', 'returnByValue': True})['result'].get('value')
            if ready and ready.get('ready'): break
            time.sleep(.1)
        assert ready and ready['mode'] == mode, ready
        tap()
        if transitions:
            from native_media_transitions import run_transitions
            run_transitions(page,result)
        for index in range(12):
            time.sleep(1)
            value = page.call('Runtime.evaluate', {
                'expression': 'window.mediaResult()', 'returnByValue': True})['result']['value']
            result['samples'].append({'page': value, 'native': native_sample()})
            assert not value.get('error'), value
            assert not value.get('finished'), 'Fixture stopped before sustained media sampling completed'
            if index==3 and volume:
                def observe():
                    return page.call('Runtime.evaluate',{'expression':'window.mediaResult()','returnByValue':True})['result']['value']
                volume(observe)
        result['gpu'] = browser.call('SystemInfo.getInfo')['gpu']
        assert result['gpu']['featureStatus']['gpu_compositing'] == ('enabled' if accelerated else 'disabled_software'), result['gpu']
        values = [sample['page'] for sample in result['samples']]
        assert all(value['trusted'] for value in values), 'Playback was not started by a physical trusted click'
        final = values[-1]
        result['progress']={key:final.get(key) for key in
            ('phase','frames','decoded','connection','remoteConnection','received','echoed','width','height','rtc')}
        assert final['frames'] > values[0]['frames'] + 30, \
            'No sustained presented video frames: '+json.dumps(result['progress'],sort_keys=True)
        if mode == 'local':
            assert final['width'] == 1280 and final['height'] == 720, final
        else:
            assert final['connection'] == final['remoteConnection'] == 'connected', final
            assert final['received'] == final['echoed'] == 8, final
            assert final['videoCodec'].lower() == 'video/h264' and final['decoded'] > 30, final
            assert final['audioCodec'].lower() == 'audio/opus' and final['audioPackets'] > 50, final
            assert all(value['audioContext']=='running' for value in values), 'Audio context stopped during playback'
            assert final['audioPackets']>values[0]['audioPackets']+50, 'Audio packets did not continue arriving'
            assert all(value['audioRms']>.001 for value in values[-3:]), 'Decoded audio did not continue through the output graph'
            assert all('state: RUNNING' in sample['native']['alsa'] for sample in result['samples'][-3:]), 'Native audio playback stopped'
        if color:
            result['color']=page.call('Runtime.evaluate',{
                'expression':'window.mediaColorSample()','awaitPromise':True,'returnByValue':True})['result'].get('value')
            assert result['color'],'No diagnostic source/decoded color sample'
            colors=result['color']
            assert len(colors['source'])==len(colors['decoded'])==4
            colors['max_channel_error']=max(abs(a-b) for a,b in zip(colors['source'][:3],colors['decoded'][:3]))
            colors['verified']=colors['max_channel_error']<=8 and colors['decoded'][3]==255
            assert colors['verified'],'Source/decoded color mismatch: '+str({key:colors[key]
                for key in ('source','decoded','max_channel_error')})
            if mode=='local':
                result['frame_intervals']=page.call('Runtime.evaluate',{'expression':'window.mediaFrameIntervals()',
                    'returnByValue':True})['result'].get('value')
                intervals=result['frame_intervals']
                assert intervals and not intervals['overflow'] and len(intervals['intervals_ms'])>=120
        result['verified'] = True
    finally:
        result['media_events'] = page.events
        page.close()
        browser.close()
