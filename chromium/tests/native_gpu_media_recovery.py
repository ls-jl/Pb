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
"""Official MPP checks on either side of the single owned GPU-service fault."""
import hashlib
from fractions import Fraction
import json
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import time
from cdp_client import Client,get_json
from native_media_checks import validate_gpu_mpp_output
from native_media_resources import sample_media_memory
from native_process_sample import device_fd_present
from miniapp_rotation_trial import scanout_point


def verify_fixture(directory):
    directory=Path(directory).resolve(strict=True)
    record=json.loads((directory/'gpu-media-fixture.json').read_text())
    assert record['kind']=='gpu-media-recovery-h264-v1' and record['host_encoding_only'] is True
    assert record['generator_sha256']==hashlib.sha256(Path(__file__).with_name('generate_gpu_media_fixture.py').read_bytes()).hexdigest()
    assert (record['width'],record['height'],record['fps'],record['frames'])==(640,360,15,720)
    assert set(record['files'])=={'gpu-recovery.html','gpu-recovery-h264.mp4'}
    for name,digest in record['files'].items():
        path=directory/name;assert not path.is_symlink() and 0<path.stat().st_size<65536
        assert hashlib.sha256(path.read_bytes()).hexdigest()==digest
    assert (directory/'gpu-recovery.html').read_bytes()==Path(__file__).with_name('fixtures').joinpath('gpu-recovery.html').read_bytes()
    assert len(record['oracle'])==720
    ffmpeg=Path(shutil.which('ffmpeg')).resolve(strict=True);ffprobe=Path(shutil.which('ffprobe')).resolve(strict=True)
    for tool in (ffmpeg,ffprobe):assert record['tool_sha256'][str(tool)]==hashlib.sha256(tool.read_bytes()).hexdigest()
    # Recompute, rather than accepting self-declared per-frame reference data.
    metadata=json.loads(subprocess.check_output([str(ffprobe),'-v','error','-select_streams','v:0',
        '-show_entries','stream=time_base:frame=best_effort_timestamp','-of','json',str(directory/'gpu-recovery-h264.mp4')],text=True,timeout=30))
    decoded=subprocess.check_output([str(ffmpeg),'-hide_banner','-loglevel','error','-i',str(directory/'gpu-recovery-h264.mp4'),
        '-vf','crop=2:2:320:180,format=rgb24','-an','-f','rawvideo','pipe:1'],timeout=30)
    assert len(decoded)==720*12 and len(metadata['frames'])==720
    base=Fraction(metadata['streams'][0]['time_base'])
    for index,row in enumerate(metadata['frames']):
        expected=record['oracle'][index]
        assert expected['timestamp_us']==round(int(row['best_effort_timestamp'])*base*1000000)
        rgb=[sum(decoded[index*12+c:(index+1)*12:3])/4 for c in range(3)]
        assert expected['rgb']==rgb,'Host oracle does not describe the encoded source'
    return record


def validate_snapshot(frame,fixture):
    assert (frame['width'],frame['height'])==(fixture['width'],fixture['height']) and frame['format'] in ('RGBX','BGRX','RGBA','BGRA')
    assert type(frame['timestamp']) is int and frame['timestamp']>=0
    distances=[abs(frame['timestamp']-row['timestamp_us']) for row in fixture['oracle']]
    index=min(range(len(distances)),key=distances.__getitem__)
    assert distances[index]<=2,'VideoFrame timestamp is not an encoded frame'
    rgb=frame['rgb'];assert len(rgb)==3 and all(type(value) in (float,int) and 0<=value<=255 for value in rgb)
    expected=fixture['oracle'][index]['rgb']
    assert max(abs(a-b) for a,b in zip(rgb,expected))<=8,'Decoded texture differs from the host oracle'
    return dict(frame_index=index,timestamp_us=frame['timestamp'],expected=expected,observed=rgb)


class GpuMediaRecovery:
    def __init__(self,endpoint,shell,work,runtime,scope,capture,output,fixture,evidence):
        self.shell,self.work,self.runtime,self.scope,self.capture,self.output=shell,work,runtime,scope,capture,output
        self.fixture=fixture;self.result=dict(verified=False,phases=[]);evidence['gpu_media_recovery']=self.result
        pages=[row for row in get_json(endpoint+'/json/list') if row['type']=='page'];assert len(pages)==1
        self.client=Client(pages[0]['webSocketDebuggerUrl']);self.client.call('Media.enable')
        self.before=None

    def evaluate(self,expression):
        reply=self.client.call('Runtime.evaluate',dict(expression=expression,returnByValue=True,awaitPromise=True))
        assert 'exceptionDetails' not in reply,reply
        return reply['result'].get('value')

    def read(self):
        value=self.evaluate('window.gpuMediaResult?.()')
        if value:
            self.result['last_media']=value
            assert not value['error'],'Media pipeline error: '+value['error']
            assert value['loads']==1 and value['started'] and not value['stopped']
            assert value['backwards']==value['invalid']==0,'Non-monotonic media presentation'
        return value

    def phase(self,name):
        from PIL import Image
        deadline=time.monotonic()+20
        mapping=self.scope('scoped');gpus=[row for row in mapping['processes'] if row['role']=='gpu'];assert len(gpus)==1
        gpu=gpus[0];pid=gpu['pid'];q=shlex.quote
        while True:
            value=self.read();log=self.shell('cat '+q(self.work+'/chromium.log'))
            reports=[int(count) for count in re.findall(r'^\['+str(pid)+r':[0-9]+:[^\n]*PenMppVideoDecoder frames=([0-9]+)',log,re.M)]
            if value and value['frames']>15 and reports and max(reports)>=120:break
            assert time.monotonic()<deadline,'No actual new-owner MPP progress: '+str(pid)
            time.sleep(.2)
        mapping=self.scope('scoped');live=next(row for row in mapping['processes'] if row['role']=='gpu')
        assert (live['pid'],live['birth'])==(pid,gpu['birth']),'Decoder owner changed while observing progress'
        gpu=live
        assert all(any('/'+library in path for path in gpu['private_video_maps']) for library in ('libpen_mpp.so','librockchip_mpp.so'))
        assert device_fd_present(self.shell,pid,gpu['birth'],'/dev/mpp_service')
        if self.before:
            assert value['frames']>self.before['page']['frames']+10 and value['currentTime']>self.before['page']['currentTime']+.5
            assert (pid,gpu['birth'])!=(self.before['gpu']['pid'],self.before['gpu']['birth'])
        decoder_names=[item['value'] for event in self.client.events for item in event.get('params',{}).get('properties',[]) if item['name']=='kVideoDecoderName']
        assert decoder_names and set(decoder_names)=={'PenMppVideoDecoder'},decoder_names
        properties={item['name']:item['value'] for event in self.client.events for item in event.get('params',{}).get('properties',[])}
        assert properties.get('kIsStreaming')=='false' and properties.get('kIsRangeHeaderSupported')=='true','Fault recovery needs a seekable source, never rewind a live stream'
        frame=self.evaluate('window.gpuMediaSnapshot()');oracle=validate_snapshot(frame,self.fixture)
        time.sleep(.2)
        label='gpu-media-'+name;self.capture(label)
        image=Image.open(self.output/(label+'.png')).convert('RGB');assert image.size==(568,1210)
        points=[scanout_point(x,80+y,568,1210,180) for x,y in ((160,430),(180,450),(200,470))]
        pixels=[image.getpixel(point) for point in points]
        assert all(max(abs(a-b) for a,b in zip(pixel,oracle['expected']))<=8 for pixel in pixels),'Media scanout differs from paused decoded texture'
        paused_frames=self.read()['frames']
        self.evaluate('window.gpuMediaResume().then(()=>true)')
        while True:
            resumed=self.read()
            if resumed and not resumed['paused'] and resumed['frames']>paused_frames+1:break
            assert time.monotonic()<deadline,'Video did not actively resume before the GPU fault'
            time.sleep(.1)
        output=validate_gpu_mpp_output(log)
        record=dict(name=name,page=value,gpu=gpu,scope=mapping,native_reports=reports,decoder_names=decoder_names,
            output=output,frame=frame,oracle=oracle,pixels=pixels,points=points,media_properties=properties,
            resume_progress=dict(before=paused_frames,after=resumed['frames']),
            resources=sample_media_memory(self.shell,self.runtime))
        self.result['phases'].append(record)
        return record

    def before_fault(self):
        # Wait for the trusted first click's asynchronous media initialization.
        deadline=time.monotonic()+10
        while True:
            value=self.read()
            if value and value['frames']>15:break
            assert time.monotonic()<deadline,'No trusted H264 playback'
            time.sleep(.2)
        self.before=self.phase('before')

    def after_fault(self):
        self.phase('after');self.result['verified']=True

    def close(self):
        try:
            self.evaluate('window.stopGpuMedia?.()')
            mapping=self.scope('scoped');gpu=next(row for row in mapping['processes'] if row['role']=='gpu')
            deadline=time.monotonic()+5
            while device_fd_present(self.shell,gpu['pid'],gpu['birth'],'/dev/mpp_service'):
                assert time.monotonic()<deadline,'MPP device retained after explicit media stop'
                time.sleep(.1)
            self.result['released']=dict(gpu=gpu,mpp_device_closed=True)
        finally:
            self.result['media_events']=self.client.events
            self.client.close()
