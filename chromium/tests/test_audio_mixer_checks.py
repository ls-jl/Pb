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
import copy
import unittest
from native_audio_mixer_checks import validate_audio_mixer

class AudioMixerChecks(unittest.TestCase):
    def test_partial_audio_evidence_is_not_a_pass(self):
        runtime='/owned/runtime'
        log='Pen audio mixer: backend=ALSA single_output=1\nPen audio mixer: rate=48000 frames=960 channels=2\nPen audio mixer: joined_streams=2 shared_pcm=1\n'
        owner={'pid':42,'birth':'15','playback_nodes':['/dev/snd/pcmC0D0p'],'playback_fd_count':1,
            'libraries':[runtime+'/lib/libasound.so.2','/usr/lib/alsa-lib/libasound_module_pcm_rockaa.so']}
        media={'samples':[{'native':{'alsa':'state: RUNNING','audio_output':[owner]},
            'page':{'audioRms':.01,'audioMixerTrial':True,'limitMs':90000}}]}
        volume={'before':[0,0],'after':[0,0],'restored':True,
            'steps':[{'control_values':[33,33]},{'control_values':[0,0]}]}
        self.assertTrue(validate_audio_mixer(log,media,volume,runtime)['shared_output_verified'])
        for bad in ('PcmOpen: default busy','Failed to open stream','MixableOutputStream: error','Audio service crashed','firmware ALSA binding unavailable'):
            with self.assertRaises(AssertionError):validate_audio_mixer(log+bad,media,volume,runtime)
        for key,value in (('playback_fd_count',2),('playback_nodes',[]),('libraries',[])):
            changed=copy.deepcopy(media);changed['samples'][0]['native']['audio_output'][0][key]=value
            with self.assertRaises(AssertionError):validate_audio_mixer(log,changed,volume,runtime)
        changed=copy.deepcopy(media);changed['samples'].append(copy.deepcopy(changed['samples'][0]))
        changed['samples'][-1]['native']['audio_output'][0]['birth']='16'
        with self.assertRaises(AssertionError):validate_audio_mixer(log,changed,volume,runtime)
        changed=copy.deepcopy(volume);changed['restored']=False
        with self.assertRaises(AssertionError):validate_audio_mixer(log,media,changed,runtime)
        for key,value in (('finished',True),('limitMs',40000),('audioMixerTrial',False)):
            changed=copy.deepcopy(media);changed['samples'][0]['page'][key]=value
            with self.assertRaises(AssertionError):validate_audio_mixer(log,changed,volume,runtime)

if __name__=='__main__':unittest.main()
