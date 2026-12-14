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
"""Collector rejection fixtures, not media/hardware acceptance."""
import unittest
import hashlib
import copy
from pathlib import Path
from unittest.mock import patch
from native_mse_checks import (validate_appends,validate_mse_decode,validate_cpu_mse,verify_mse_header,
    mse_touch_point,hevc_frame_number,hevc_presentation_order,mse_pixel_phase)
from capture_trial_profile import capture_trial_profile


class MseChecks(unittest.TestCase):
    def test_hevc_order_checks_late_cycles_and_rejects_resets_or_missing_counters(self):
        state={'presentation':dict(samples=140,backwards=0,invalid=0,examples=[])}
        self.assertEqual(hevc_presentation_order(state,120),state['presentation'])
        with self.assertRaisesRegex(AssertionError,'regressed'):hevc_presentation_order(state,141)
        for key in ('samples','backwards','invalid'):
            for value in (None,False,0.0,'0',-1):
                bad=copy.deepcopy(state);bad['presentation'][key]=value
                with self.subTest(key=key,value=value),self.assertRaises(AssertionError):hevc_presentation_order(bad)
        for update in ({'backwards':1},{'invalid':1},{'examples':[{'epoch':22,'before':25.2,'after':25.1}]}):
            bad=copy.deepcopy(state);bad['presentation'].update(update)
            with self.assertRaisesRegex(AssertionError,'HEVC presentation order'):hevc_presentation_order(bad)
        for missing in ({},{'presentation':{}},{'presentation':None}):
            with self.assertRaises(AssertionError):hevc_presentation_order(missing)

    def test_every_hevc_resource_cycle_keeps_the_independent_pixel_oracle(self):
        for name in ('initial_high','low','high','back','eos','restart','paused','resumed'):
            self.assertTrue(mse_pixel_phase(name,'h264'));self.assertTrue(mse_pixel_phase(name,'hevc'))
        for name in [*(f'cycle_{i}' for i in range(1,11)),'cycle_final']:
            self.assertTrue(mse_pixel_phase(name,'hevc'));self.assertFalse(mse_pixel_phase(name,'h264'))
        for name in ('cycle_','cycle_0','cycle_11','cycle_01','unknown'):
            self.assertFalse(mse_pixel_phase(name,'hevc'))

    def barcode(self,index,format='BGRX'):
        packed=format!='NV12';width=320 if packed else 640;step=4 if packed else 1
        stride=width*step+16;data=bytearray(8+stride*24+(stride*12 if not packed else 0))
        for y in range(24):
            for x in range(320):
                level=(224 if packed else 208) if index&(1<<(x//32)) else (19 if packed else 32)
                start=8+stride*y+x*step
                data[start:start+step]=bytes([level])*(3 if packed else 1)+(b'\0' if packed else b'')
        planes=[dict(offset=8,stride=stride)]
        if not packed:planes.append(dict(offset=8+stride*24,stride=stride))
        return dict(format=format,width=640,height=360,timestamp=13100000,media_time=13.1,
            header=dict(rect=dict(x=0,y=0,width=width,height=24),planes=planes,bytes=list(data)))

    def test_hevc_barcode_handles_padding_both_outputs_and_rejects_wrong_picture(self):
        for format in ('BGRX','RGBX','RGBA','BGRA','NV12'):
            for index in (0,1,33,255,359):
                with self.subTest(format=format,index=index):
                    self.assertEqual(hevc_frame_number(self.barcode(index,format))['frame_number'],index)
        frame=self.barcode(33);samples={'mse-360.mp4':{'stream':dict(width=640,height=360),'sha256':'fixture'}}
        timeline=dict(presentation_us=[round(i*1000000/30) for i in range(34)],ffmpeg_dts_shift=6000,timescale=90000)
        def check():
            with patch('mse_timeline.verified_timeline',return_value=timeline):
                return verify_mse_header(Path('/fixture'),frame,samples,'hevc')
        self.assertEqual(check()['source_frame'],33)
        frame=self.barcode(32)
        with self.assertRaisesRegex(AssertionError,'different frames'):check()
        frame=self.barcode(33);frame['header']['bytes']=frame['header']['bytes'][:16]
        with self.assertRaisesRegex(AssertionError,'Incomplete'):hevc_frame_number(frame)

    def test_incremental_byte_accounting_is_exact(self):
        samples={'mse-720.mp4':{'bytes':100},'mse-360.mp4':{'bytes':50}}
        state={'appended':[{'url':url,'offset':offset,'bytes':size,'chunks':2} for url,offset,size in
            (('/mse-720.mp4',0,100),('/mse-360.mp4',12,50),('/mse-720.mp4',24,100))],
            'bytes':250,'chunks':6,'buffered':[[.033333,36.033333]]}
        validate_appends(state,samples)
        state['buffered']=[[0,35.999999]];validate_appends(state,samples)
        state['buffered']=[[0,35.99]]
        with self.assertRaises(AssertionError):validate_appends(state,samples)
        state['buffered']=[[0,36]]
        state['bytes']=249
        with self.assertRaises(AssertionError):validate_appends(state,samples)
        state['bytes']=250;state['appended'][1]['offset']=0
        with self.assertRaises(AssertionError):validate_appends(state,samples)

    def test_software_fallback_or_missing_replacement_progress_is_rejected(self):
        event=lambda name:{'params':{'properties':[{'name':'kVideoDecoderName','value':name}]}}
        result={'media_events':[event('PenMppVideoDecoder')]}
        init='PenMppVideoDecoder initialized codec=H264\n'
        log=init*4+'PenMppVideoDecoder flushed frames=123\nPenMppVideoDecoder frames=120\nPenMppVideoDecoder frames=240\n'
        self.assertTrue(validate_mse_decode(log,result)['verified'])
        with self.assertRaisesRegex(AssertionError,'GPU crashed'):
            validate_mse_decode(log+'GPU process exited unexpectedly: exit_code=6\n',result)
        with self.assertRaises(AssertionError):validate_mse_decode(log.replace('frames=240','frames=120'),result)
        with self.assertRaises(AssertionError):validate_mse_decode(init*4+'PenMppVideoDecoder flushed frames=123\nPenMppVideoDecoder frames=720\n',result)
        result['media_events'].append(event('FFmpegVideoDecoder'))
        with self.assertRaises(AssertionError):validate_mse_decode(log,result)

    def test_hevc_requires_actual_hevc_initialization_and_replacement_progress(self):
        result={'media_events':[{'params':{'properties':[{'name':'kVideoDecoderName','value':'PenMppVideoDecoder'}]}}]}
        init='PenMppVideoDecoder initialized codec=HEVC low_delay=0 output=shm\n'
        log=init*4+'PenMppVideoDecoder flushed frames=123\nPenMppVideoDecoder frames=120\nPenMppVideoDecoder frames=240\n'
        self.assertTrue(validate_mse_decode(log,result,'hevc')['verified'])
        with self.assertRaises(AssertionError):validate_mse_decode(log,result,'h264')
        with self.assertRaises(AssertionError):validate_mse_decode(log.replace('HEVC','H264'),result,'hevc')

    def test_source_boundary_not_the_last_adaptive_init_owns_replacement_progress(self):
        init='PenMppVideoDecoder initialized codec=HEVC\n'
        prefix=init*3+'PenMppVideoDecoder flushed frames=200\nPenMppVideoDecoder frames=120\nPenMppVideoDecoder frames=240\n'
        boundary=dict(offset=len(prefix),prefix_sha256=hashlib.sha256(prefix.encode()).hexdigest())
        result={'replacement_native_boundary':boundary,
            'media_events':[{'params':{'properties':[{'name':'kVideoDecoderName','value':'PenMppVideoDecoder'}]}}]}
        replacement=init+'PenMppVideoDecoder frames=120\nPenMppVideoDecoder frames=240\n'+init+'PenMppVideoDecoder frames=360\n'
        self.assertTrue(validate_mse_decode(prefix+replacement,result,'hevc')['verified'])
        for tail in (init,init+'PenMppVideoDecoder frames=360\n',
                init+'PenMppVideoDecoder frames=240\n'+init+'PenMppVideoDecoder frames=120\n'):
            with self.assertRaises(AssertionError):validate_mse_decode(prefix+tail,result,'hevc')
        with self.assertRaisesRegex(AssertionError,'truncated or replaced'):
            validate_mse_decode(prefix.replace('200','201')+replacement,result,'hevc')

    def test_physical_start_uses_the_measured_device_geometry(self):
        rect=dict(x=80,y=70,width=240,height=72)
        self.assertEqual(mse_touch_point(rect,capture_trial_profile('y07')),(368,1024))
        self.assertEqual(mse_touch_point(rect,capture_trial_profile('meb')),(263,760))
        for bad in (None,{},dict(rect,width=0),dict(rect,x=float('nan')),dict(rect,y=1500)):
            with self.assertRaises(AssertionError):mse_touch_point(bad,capture_trial_profile('y07'))

    def test_cpu_mode_requires_shared_frames_and_every_representation_sample(self):
        event={'params':{'properties':[{'name':'kVideoDecoderName','value':'PenMppVideoDecoder'}]}}
        result={'media_events':[event],'gpu':{'featureStatus':{'gpu_compositing':'disabled_software'}},
            'phases':{name:{'decoded_header':{'fixture':True}} for name in ('initial_high','low','high','back','eos','restart')}}
        log='PenMppVideoDecoder initialized codec=H264 low_delay=0 output=shm\n'*4
        log+='PenMppVideoDecoder flushed frames=123\nPenMppVideoDecoder frames=120\nPenMppVideoDecoder frames=240\n'
        self.assertTrue(validate_cpu_mse(log,result)['verified'])
        self.assertEqual(validate_cpu_mse(log.replace('low_delay=0','low_delay=1'),result)['low_delay_requests'],[1])
        for bad in (log.replace('output=shm','output=dmabuf'),log.replace('low_delay=0','low_delay=2')):
            with self.assertRaises(AssertionError):validate_cpu_mse(bad,result)
        del result['phases']['low']['decoded_header']
        with self.assertRaises(AssertionError):validate_cpu_mse(log,result)

    def test_frame_timestamps_pixels_and_geometry_are_independent_requirements(self):
        data=bytes([7])*(640*36)
        frame={'format':'NV12','width':640,'height':360,'timestamp':13066667,'media_time':13.08,
            'header':{'rect':{'x':0,'y':0,'width':640,'height':24},'planes':[
                {'offset':0,'stride':640},{'offset':640*24,'stride':640}],'bytes':list(data)}}
        samples={'mse-360.mp4':{'stream':{'width':640,'height':360},'sha256':'fixture'}}
        timeline={'presentation_us':[1066667],'ffmpeg_dts_shift':3000,'timescale':90000}
        def check():
            with patch('mse_timeline.verified_timeline',return_value=timeline),patch('native_mse_checks.subprocess.check_output',return_value=data):
                return verify_mse_header(Path('/fixture'),frame,samples)
        self.assertEqual(check()['offset_seconds'],12)
        frame['header']['bytes'][10]=70
        with self.assertRaises(AssertionError):check()
        frame['header']['bytes'][10]=7;frame['timestamp']+=33333
        with self.assertRaisesRegex(AssertionError,'source frame'):check()
        frame['timestamp']=13066667;frame['media_time']=15
        with self.assertRaisesRegex(AssertionError,'stale'):check()


if __name__=='__main__':unittest.main()
