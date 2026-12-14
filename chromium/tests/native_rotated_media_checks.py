# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Physical playback and retained-scanout checks, without changing browser code."""
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time
from urllib.parse import urlparse, urlunparse

from cdp_client import Client, get_json
from collect_gpu_scope import checked_mappings
from native_media_checks import run_media_checks, validate_gpu_mpp_output, validate_mpp
from native_media_resources import sample_media_resources
from native_fd_snapshot import snapshot_fds
from native_process_sample import stat_identity


def media_scanout_points(width, height, toolbar, video_width, video_height):
    assert 0 < toolbar < height and width > 0 and video_width > 0 and video_height > 0
    scale = min(width / video_width, (height - toolbar) / video_height)
    drawn_width, drawn_height = video_width * scale, video_height * scale
    cx, cy = width / 2, toolbar + (height - toolbar) / 2
    inside = [(round(cx + dx * drawn_width), round(cy + dy * drawn_height))
              for dx, dy in ((0, 0), (-.25, -.25), (.25, .25))]
    outside = (5, round(cy)) if drawn_width < width - 10 else (round(cx), toolbar + 5)
    assert drawn_width < width - 10 or drawn_height < height - toolbar - 10, 'Fixture needs a measurable letterbox'
    return inside, outside


def validate_cpu_output(log,codec='h264'):
    assert codec in ('h264','hevc')
    count = log.count('PenMppVideoDecoder initialized codec='+('HEVC' if codec=='hevc' else 'H264'))
    modes = re.findall(r'PenMppVideoDecoder initialized[^\n]*output=(\w+) cacheable_requested=([01])', log)
    assert count and len(modes) == count and set(modes) == {('shm', '1')}, 'CPU trial requires the explicit cached SHM output'
    return {'output': 'shm', 'cacheable_requested': True, 'initializations': count}


def local_frame_evidence(directory, frame, accelerated):
    if not accelerated:
        from native_cpu_vpu_checks import verify_header
        assert frame['format'] == 'NV12', 'CPU/VPU test requires original NV12 output'
        return {'raw_nv12_verified': True, **verify_header(directory, frame)}
    # VideoFrame(video) exposes a converted texture on this GPU build, not
    # the decoder's original NV12 bytes. Do not call it byte-exact validation.
    assert frame['format'] == 'BGRX' and frame['coded'] == [1280,720]
    rect = frame['visible']
    assert (rect['x'],rect['y'],rect['width'],rect['height']) == (0,0,1280,720)
    timestamp = frame['timestamp']
    assert isinstance(timestamp,int) and 0 <= timestamp < 30000000
    index = round(timestamp * 30 / 1000000)
    assert 0 <= index < 900 and abs(timestamp - round(index * 1000000 / 30)) <= 2
    return {'format': 'BGRX', 'timestamp_us': timestamp, 'frame_index': index,
            'raw_nv12_verified': False, 'limit': 'GPU texture readback; RGB and retained scanout are checked separately.'}


def validate_media_scanout(image, current, video, source):
    from miniapp_rotation_trial import scanout_point
    width, height, toolbar = current['width'], current['height'], current['toolbar']
    rotation = current['rotation']
    expected = (height, width) if rotation in (90, 270) else (width, height)
    assert image.size == expected, 'Captured framebuffer does not match rotated panel'
    assert len(source) == 4 and source[3] == 255
    inside, outside = media_scanout_points(width, height, toolbar, video['width'], video['height'])
    pixels = []
    for point in inside:
        pixel = image.getpixel(scanout_point(*point, width, height, rotation))
        assert max(abs(a - b) for a, b in zip(pixel, source[:3])) <= 8, (point, pixel)
        pixels.append(pixel)
    black = image.getpixel(scanout_point(*outside, width, height, rotation))
    assert max(abs(a - b) for a, b in zip(black, (32, 33, 36))) <= 3, (outside, black)
    return {'inside': pixels, 'letterbox': black, 'verified': True}


def hevc_scanout_points(current,frame):
    from miniapp_rotation_trial import scanout_point
    w,h,t=current['width'],current['height'],current['toolbar']
    vw,vh=frame['width'],frame['height']
    assert (vw,vh) in ((1280,720),(640,360)) and 0<t<h and w>0
    scale=min(w/vw,(h-t)/vh)
    left=(w-vw*scale)/2;top=t+(h-t-vh*scale)/2
    centers=[(round(left+(32*i+16)*scale),round(top+12*scale)) for i in range(10)]
    _,outside=media_scanout_points(w,h,t,vw,vh)
    assert all(1<=x<w-1 and t+1<=y<h-1 for x,y in centers)
    return [scanout_point(x,y,w,h,current['rotation']) for x,y in centers], \
        scanout_point(*outside,w,h,current['rotation'])


def validate_hevc_scanout(image,current,frame,source_frame):
    assert type(source_frame) is int and 0<=source_frame<360
    w,h=current['width'],current['height']
    assert image.size==((h,w) if current['rotation'] in (90,270) else (w,h))
    centers,outside=hevc_scanout_points(current,frame)
    number=0;levels=[]
    for i,(x,y) in enumerate(centers):
        pixels=[image.getpixel((x+dx,y+dy))[:3] for dx in (-1,0,1) for dy in (-1,0,1)]
        assert all(max(p)-min(p)<=8 for p in pixels),'Non-neutral scanout barcode cell'
        level=sum(sum(p) for p in pixels)/27
        assert level<80 or level>175,'Unrecognizable scanout barcode cell'
        levels.append(level)
        if level>175:number|=1<<i
    assert number==source_frame,('Decoded frame and retained DRM barcode differ',number,source_frame)
    black=image.getpixel(outside)[:3]
    assert max(abs(a-b) for a,b in zip(black,(32,33,36)))<=3,('HEVC letterbox',outside,black)
    return dict(verified=True,frame_number=number,levels=levels,centers=centers,letterbox=black)


def run_rotated_media_checks(serial, endpoint, fixture_url, accelerated, shell, runtime,
                             work, current, inject, capture, output, fixture_directory, evidence, volume_trial=None,
                             remote_sender=None,remote_send=False,device_probe=None,hevc_mse=False,active_home=None):
    if remote_send:
        from native_remote_send_checks import run_remote_send_checks
        return run_remote_send_checks(endpoint,fixture_url,shell,runtime,work,current,inject,evidence,remote_sender)
    assert device_probe and device_probe.startswith('/userdisk/pen-'),'Owned native media FD probe required'
    from PIL import Image
    q = shlex.quote
    width, height, toolbar = current['width'], current['height'], current['toolbar']
    row = evidence.setdefault('media', {})

    def navigate(url):
        target = next(item for item in get_json(endpoint + '/json/list') if item['type'] == 'page')
        client = Client(target['webSocketDebuggerUrl'])
        try: client.call('Page.navigate', {'url': url})
        finally: client.close()
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            pages = [item for item in get_json(endpoint + '/json/list') if item['type'] == 'page']
            assert len(pages) == 1, 'Media rotation retained hidden WebContents'
            client = Client(pages[0]['webSocketDebuggerUrl'])
            try:
                ready = client.call('Runtime.evaluate', {'expression':
                    '({url:location.href,ready:document.readyState==="complete"})', 'returnByValue': True})['result'].get('value')
            finally: client.close()
            if ready and ready['url'] == url and ready['ready']: return
            time.sleep(.1)
        raise AssertionError('Rotated media navigation did not finish')

    def sample():
        resources = sample_media_resources(shell, runtime,
            lambda pid,birth,executable:snapshot_fds(shell,device_probe,pid,birth,executable))
        gpu = resources['gpu']; pid = gpu['pid']
        mappings = checked_mappings(shell('cat /proc/' + pid + '/maps'))
        libraries = sorted({line.split()[-1] for line in mappings
            if any('/' + name in line for name in ('libpen_mpp.so', 'librockchip_mpp.so', 'libv4l-rkmpp.so'))})
        nodes = ['/dev/mpp_service'] if gpu['mpp_fds'] else []
        after = stat_identity(shell('cat /proc/' + pid + '/stat'))
        assert after['birth'] == gpu['birth'] and after['state'] not in ('T', 't', 'Z')
        return {'gpu_decode': [{'pid': int(pid), 'birth': gpu['birth'], 'libraries': libraries, 'nodes': nodes,
                'fd_snapshot':dict(gpu)}],
                'alsa': shell('cat /proc/asound/card*/pcm*p/sub*/status 2>/dev/null || true'),
                'resources': resources}

    if hevc_mse:
        from native_mse_checks import (describe_mse_samples,run_mse_checks,verify_mse_header,
            validate_mse_decode,hevc_presentation_order)
        assert not remote_sender and not volume_trial
        prefix=shell('cat '+q(work+'/chromium.log'))
        url=urlunparse(urlparse(fixture_url)._replace(path='/mse-seat.html',query='mse=1&codec=hevc',fragment=''))
        navigate(url)
        result=row.setdefault('hevc_mse',{})
        result['mse_samples']=describe_mse_samples(fixture_directory,'hevc')
        run_mse_checks(endpoint,lambda r:inject('tap',(r['x']+r['width']/2,toolbar+r['y']+r['height']/2)),
            sample,result,accelerated=accelerated,codec='hevc',
            frame_verify=lambda f:verify_mse_header(fixture_directory,f,result['mse_samples'],'hevc'),
            decoder_log=lambda:shell('cat '+q(work+'/chromium.log')))
        checks=result['media_checks']
        target=next(p for p in get_json(endpoint+'/json/list') if p['type']=='page')
        client=Client(target['webSocketDebuggerUrl'])
        name=current['mode']+'-hevc-mse'
        result['scanouts']={}
        order_samples=checks['presentation_order']['samples']
        def observe():
            nonlocal order_samples
            state=client.call('Runtime.evaluate',{'expression':'({url:location.href,w:innerWidth,h:innerHeight,result:window.mseResult()})','returnByValue':True})['result']['value']
            assert state['url']==url and (state['w'],state['h'])==(width,height-toolbar)
            page=state['result'];assert not page['error'] and not page['finished']
            order_samples=hevc_presentation_order(page,order_samples)['samples']
            return page
        def action(command):
            assert client.call('Runtime.evaluate',{'expression':'window.mseAction('+json.dumps(command)+')','returnByValue':True})['result']['value'] is True
        try:
            for label,size,position in (('low',(640,360),13),('high',(1280,720),25)):
                before=observe();action(label);action('resume')
                deadline=time.monotonic()+12
                while time.monotonic()<deadline:
                    state=observe()
                    if (state['width'],state['height'])==size and not state['seeking'] and \
                        position+.5<state['time']<position+4 and state['frames']>before['frames']+15 and \
                        state['seekedEvents']>before['seekedEvents']:break
                    time.sleep(.05)
                else:raise AssertionError('No progressing HEVC representation before scanout: '+label)
                action('pause');deadline=time.monotonic()+5
                while time.monotonic()<deadline:
                    state=observe()
                    if state['paused']:break
                    time.sleep(.05)
                assert state['paused'],'HEVC pause did not settle before scanout capture'
                time.sleep(.15)
                frame=client.call('Runtime.evaluate',{'expression':'window.mseFrameSample()','awaitPromise':True,'returnByValue':True})['result']['value']
                assert (frame['width'],frame['height'])==size,'Snapshot belongs to the previous representation'
                ref=verify_mse_header(fixture_directory,frame,result['mse_samples'],'hevc')
                record={'paused_header':frame,'pixel_check':ref,'capture':capture(name+'-'+label)}
                record['scanout']=validate_hevc_scanout(Image.open(output/(name+'-'+label+'.png')).convert('RGB'),
                    current,frame,ref['source_frame'])
                record['native']=sample()
                result['scanouts'][label]=record
            result['scanout_presentation_order']=hevc_presentation_order(observe(),order_samples)
        finally:client.close()
        log=shell('cat '+q(work+'/chromium.log'));assert log.startswith(prefix)
        result['mpp']=validate_mpp(checks['media_events'],checks['samples'],log[len(prefix):],runtime,'mse','direct')
        result['mpp_output']=(validate_gpu_mpp_output if accelerated else validate_cpu_output)(log[len(prefix):],'hevc')
        result['decode']=validate_mse_decode(log,checks,'hevc')
        if not accelerated:
            from native_mse_checks import validate_cpu_mse
            result['cpu_path']=validate_cpu_mse(log,checks,'hevc')
        result['scope']=json.loads(subprocess.check_output([sys.executable,
            str(Path(__file__).with_name('collect_gpu_scope.py')),'--serial',serial,'--runtime',runtime,
            '--scope','scoped' if accelerated else 'cpu-vpu','--observation-file',str(output/(name+'-scope-observation.json'))],
            stdin=subprocess.DEVNULL,text=True,timeout=45))
        (output/(name+'-chromium.log')).write_text(log)
        assert shell('cat '+q(work+'/browser-session')).strip()==current['session']
        navigate(fixture_url);result['returned_to_fixture']=True
        result['released_resources']=sample()['resources']
        before_gpu=next(p for p in result['scope']['processes'] if p['role']=='gpu')
        after_gpu=result['released_resources']['gpu']
        assert (str(before_gpu['pid']),str(before_gpu['birth']))==(str(after_gpu['pid']),str(after_gpu['birth'])), \
            'GPU restarted while releasing adaptive media'
        return

    for mode in (('webrtc',) if remote_sender else ('local', 'webrtc')):
        prefix = shell('cat ' + q(work + '/chromium.log'))
        query = 'mode=' + mode + '&color=1'
        if active_home and mode=='webrtc':query+='&home=1'
        if volume_trial and mode == 'webrtc':query += '&audio=mix&inputaudit=1'
        path='/media-seat.html'
        if remote_sender:
            path='/remote-rtc-seat.html'
            query='role=receiver&session='+remote_sender.prepare()
        url = urlunparse(urlparse(fixture_url)._replace(path=path, query=query, fragment=''))
        navigate(url)
        result = row.setdefault(mode, {})
        run_media_checks(endpoint, mode, accelerated,
            lambda: inject('tap', (min(200, width - 20), toolbar + 106)), sample, result, color=True,
            volume=(lambda observe: volume_trial(observe,result)) if volume_trial and mode == 'webrtc' else None)
        log = shell('cat ' + q(work + '/chromium.log'))
        assert log.startswith(prefix), 'Chromium log replaced during media test'
        fresh = log[len(prefix):]
        checks = result['media_checks']
        if remote_sender:
            result['remote_sender']=remote_sender.verify()
            final=checks['samples'][-1]['page']
            assert (final['width'],final['height'])==(1280,720),final
            assert final['role']=='receiver' and final['sent']==8,final
        if mode == 'local':
            result['local_frame'] = local_frame_evidence(fixture_directory,checks['color']['frame'],accelerated)
        result['mpp'] = validate_mpp(checks['media_events'], checks['samples'], fresh, runtime, mode, 'direct')
        if accelerated:
            result['mpp_output'] = validate_gpu_mpp_output(fresh)
        else:
            result['mpp_output'] = validate_cpu_output(fresh)
        name = current['mode'] + '-' + mode
        result['scope_observation_file'] = name + '-scope-observation.json'
        result['scope'] = json.loads(subprocess.check_output([sys.executable,
            str(Path(__file__).with_name('collect_gpu_scope.py')), '--serial', serial,
            '--runtime', runtime, '--scope', 'scoped' if accelerated else 'cpu-vpu',
            '--observation-file',str(output / result['scope_observation_file'])],
            stdin=subprocess.DEVNULL, text=True, timeout=45))
        result['capture'] = capture(name)
        image = Image.open(output / (name + '.png')).convert('RGB')
        result['scanout'] = validate_media_scanout(image,current,checks['samples'][-1]['page'],checks['color']['source'])
        (output / (name + '-chromium.log')).write_text(log)
        assert shell('cat ' + q(work + '/browser-session')).strip() == current['session']
    if active_home:
        row['active_home']={}
        active_home(url,row['active_home'])
    else:navigate(fixture_url)
