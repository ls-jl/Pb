#!/usr/bin/env python3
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
"""Collector rejection tests; these never stand in for browser hardware decode."""
import copy
import unittest
from native_media_checks import validate_mpp,validate_gpu_mpp_output


class EvidenceTest(unittest.TestCase):
    def test_gpu_output_does_not_accidentally_enable_cpu_copy_or_cached_allocator(self):
        init='PenMppVideoDecoder initialized codec=H264 low_delay=1 output=dmabuf cacheable_requested=0\n'
        self.assertEqual(validate_gpu_mpp_output(init*2)['initializations'],2)
        self.assertEqual(validate_gpu_mpp_output(init.replace('H264','HEVC'),'hevc')['initializations'],1)
        with self.assertRaises(AssertionError):validate_gpu_mpp_output(init,'hevc')
        for log in ('',init.replace('dmabuf','shm'),init.replace('requested=0','requested=1'),
                    init+'PenMppVideoDecoder initialized codec=H264\n'):
            with self.assertRaises(AssertionError):validate_gpu_mpp_output(log)

    def setUp(self):
        self.runtime='/userdisk/test/assets/browser-runtime'
        self.events=[{'params':{'properties':[
            {'name':'kVideoDecoderName','value':'V4L2VideoDecoder'},
            {'name':'kIsPlatformVideoDecoder','value':'true'}]}}]
        self.samples=[{'native':{'gpu_decode':[{'pid':42,'libraries':[
            self.runtime+'/lib/libv4l/plugins/libv4l-rkmpp.so',
            self.runtime+'/lib/librockchip_mpp.so.1'],'nodes':['/dev/mpp_service']}]}}]
        self.log='DEC FPS: 30.0 || Frames: 100\nDEC FPS: 30.0 || Frames: 200\n'

    def test_complete_evidence(self):
        result=validate_mpp(self.events,self.samples,self.log,self.runtime)
        self.assertTrue(result['verified'])
        self.assertEqual(result['mpp_frame_reports'],[100,200])

    def test_direct_backend_requires_its_actual_decoder_and_libraries(self):
        events=copy.deepcopy(self.events);samples=copy.deepcopy(self.samples)
        events[0]['params']['properties'][0]['value']='PenMppVideoDecoder'
        libraries=samples[0]['native']['gpu_decode'][0]['libraries']
        libraries[0]=self.runtime+'/lib/libpen_mpp.so.1'
        log='PenMppVideoDecoder frames=120 held=2\n'
        self.assertTrue(validate_mpp(events,samples,log,self.runtime,backend='direct')['verified'])
        for wrong in (self.log,'PenMppVideoDecoder initialized codec=H264'):
            with self.assertRaises(AssertionError):validate_mpp(events,samples,wrong,self.runtime,backend='direct')
        with self.assertRaises(AssertionError):validate_mpp(self.events,samples,log,self.runtime,backend='direct')
        libraries.append(self.runtime+'/lib/libv4l/plugins/libv4l-rkmpp.so')
        with self.assertRaises(AssertionError):validate_mpp(events,samples,log,self.runtime,backend='direct')

    def test_software_or_nonplatform(self):
        for index,value in ((0,'FFmpegVideoDecoder'),(1,'false')):
            events=copy.deepcopy(self.events)
            events[0]['params']['properties'][index]['value']=value
            with self.assertRaises(AssertionError):validate_mpp(events,self.samples,self.log,self.runtime)

    def test_initialization_and_foreign_libraries_are_not_decode(self):
        missing=copy.deepcopy(self.samples)
        missing[0]['native'].pop('gpu_decode')
        with self.assertRaisesRegex(AssertionError,'actual MPP device'):
            validate_mpp(self.events,missing,self.log,self.runtime)
        for log in ('libv4l-rkmpp initialized','DEC FPS: 0.0 || Frames: 0\n'):
            with self.assertRaises(AssertionError):validate_mpp(self.events,self.samples,log,self.runtime)
        for field in ('nodes','libraries'):
            samples=copy.deepcopy(self.samples)
            samples[0]['native']['gpu_decode'][0][field]=[]
            with self.assertRaises(AssertionError):validate_mpp(self.events,samples,self.log,self.runtime)
        samples=copy.deepcopy(self.samples)
        samples[0]['native']['gpu_decode'][0]['libraries']=[name.replace(self.runtime,'/external') for name in samples[0]['native']['gpu_decode'][0]['libraries']]
        with self.assertRaises(AssertionError):validate_mpp(self.events,samples,self.log,self.runtime)
        samples=[copy.deepcopy(self.samples[0]) for _ in range(4)]
        samples[-1]['native']['gpu_decode'][0]['nodes']=[]
        with self.assertRaises(AssertionError):validate_mpp(self.events,samples,self.log,self.runtime)
        samples=[copy.deepcopy(self.samples[0]) for _ in range(4)]
        samples[-1]['native']['gpu_decode'][0]['pid']=43
        with self.assertRaises(AssertionError):validate_mpp(self.events,samples,self.log,self.runtime)

    def test_mse_cannot_hide_a_temporary_software_fallback(self):
        samples=[copy.deepcopy(self.samples[0]) for _ in range(5)]
        samples[1]['native']['gpu_decode'][0]['libraries']=[]
        with self.assertRaisesRegex(AssertionError,'adaptive playback'):
            validate_mpp(self.events,samples,self.log,self.runtime,mode='mse')

    def test_webrtc_reports_actual_platform_decoder(self):
        samples=copy.deepcopy(self.samples)
        samples[0]['page']={'videoDecoder':'ExternalDecoder (V4L2)','videoCodec':'video/H264',
                            'decoded':180,'powerEfficientDecoder':True}
        self.assertTrue(validate_mpp([],samples,self.log,self.runtime,'webrtc')['verified'])
        redacted=copy.deepcopy(samples)
        redacted[0]['page'].update(videoDecoder='',powerEfficientDecoder=None)
        self.assertTrue(validate_mpp([],redacted,self.log,self.runtime,'webrtc')['verified'])
        for key,value in (('videoDecoder','FFmpeg'),('powerEfficientDecoder',False),('decoded',0)):
            invalid=copy.deepcopy(samples);invalid[0]['page'][key]=value
            with self.assertRaises(AssertionError):validate_mpp([],invalid,self.log,self.runtime,'webrtc')

    def test_direct_webrtc_cannot_discard_the_low_delay_request(self):
        samples=copy.deepcopy(self.samples)
        samples[0]['native']['gpu_decode'][0]['libraries'][0]=self.runtime+'/lib/libpen_mpp.so.1'
        samples[0]['page']={'videoDecoder':'','videoCodec':'video/H264',
            'decoded':180,'powerEfficientDecoder':None}
        progress='PenMppVideoDecoder frames=120\n'
        for initialization in ('','PenMppVideoDecoder initialized codec=H264 low_delay=0\n'):
            with self.assertRaisesRegex(AssertionError,'low-delay'):
                validate_mpp([],samples,initialization+progress,self.runtime,'webrtc','direct')
        self.assertTrue(validate_mpp([],samples,'PenMppVideoDecoder initialized codec=H264 low_delay=1\n'+
            progress,self.runtime,'webrtc','direct')['verified'])


if __name__=='__main__':unittest.main()
