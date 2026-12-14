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
import unittest
from unittest.mock import patch
from native_volume_checks import system_volume_trial,volume_values
from native_media_checks import validate_audio_route

class VolumeTest(unittest.TestCase):
    def test_firmware_audio_provider_is_explicit_and_not_mixed(self):
        runtime='/owned/runtime'
        flags=['--pen-runtime','--type=utility','--utility-sub-type=audio.mojom.AudioService',
            '--alsa-output-device=default','--pen-audio-library=firmware']
        row={'pid':7,'libraries':['/usr/lib/libasound.so.2.0.0',
            '/usr/lib/alsa-lib/libasound_module_pcm_rockaa.so'],
            'playback_nodes':['/dev/snd/pcmC0D0p'],'command':flags}
        self.assertEqual(validate_audio_route([row],runtime,'firmware'),[7])
        for command in ([],flags[:-1],flags[1:]):
            with self.assertRaises(AssertionError):
                validate_audio_route([dict(row,command=command)],runtime,'firmware')
        for libraries in (row['libraries']+[runtime+'/lib/libasound.so.2'],
                          [runtime+'/lib/libasound.so.2',row['libraries'][1]],
                          ['/tmp/libasound.so.2',row['libraries'][1]]):
            with self.assertRaises(AssertionError):
                validate_audio_route([dict(row,libraries=libraries)],runtime,'firmware')
        with self.assertRaises(AssertionError):validate_audio_route([row],runtime)

    def test_audio_route_must_belong_to_one_actual_service(self):
        runtime='/owned/runtime'
        row={'pid':7,'libraries':[runtime+'/lib/libasound.so.2','/usr/lib/alsa-lib/libasound_module_pcm_rockaa.so'],
            'playback_nodes':['/dev/snd/pcmC0D0p']}
        self.assertEqual(validate_audio_route([row],runtime),[7])
        split=[dict(row,libraries=[row['libraries'][0]]),dict(row,pid=8,libraries=[row['libraries'][1]])]
        with self.assertRaises(AssertionError):validate_audio_route(split,runtime)
        with self.assertRaises(AssertionError):validate_audio_route([dict(row,playback_nodes=[])],runtime)
        with self.assertRaises(AssertionError):validate_audio_route([row],'/wrong/runtime')
    def test_restores_system_control_on_media_failure(self):
        state={'volume':0,'volume_touch':False,'y':0};commands=[]
        def shell(command):
            commands.append(command)
            if command.startswith('amixer '):return 'min=0,max=255\n: values='+str(state['volume'])+','+str(state['volume'])
            words=command.split()
            if words[:3]==['send_event','touch','press']:
                state['volume_touch']=int(words[3])==203
                state['y']=int(words[4])
            elif words[:3]==['send_event','touch','slip'] and state['volume_touch']:state['y']=int(words[4])
            elif words[:3]==['send_event','touch','release'] and state['volume_touch']:
                state['volume']=0 if state['y']>=300 else 17
                state['volume_touch']=False
            return ''
        calls=0
        def observe():
            nonlocal calls
            calls+=1
            if calls>1:raise RuntimeError('Fixture media failed')
            return {'audioContext':'running','frames':1,'audioPackets':1}
        evidence={}
        with patch('native_volume_checks.time.sleep'),self.assertRaises(RuntimeError):
            system_volume_trial(shell,observe,evidence)
        self.assertEqual(state['volume'],0)
        self.assertTrue(evidence['system_volume']['restored'])
        self.assertTrue(any('touch press 376 480' in command for command in commands))

    def test_missing_control_is_not_zero(self):
        with self.assertRaises(AssertionError):volume_values(lambda _: 'missing control')

if __name__=='__main__':unittest.main()
