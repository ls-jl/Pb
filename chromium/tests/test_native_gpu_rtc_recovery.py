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
import queue
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock,patch
from native_gpu_rtc_recovery import validate_continuity,GpuRtcRecovery


class ContinuityTests(unittest.TestCase):
    def test_actual_close_stops_host_before_peer_and_retains_terminal_events(self):
        for failed in (False,True):
            with self.subTest(failed=failed):
                order=[];probe=GpuRtcRecovery.__new__(GpuRtcRecovery)
                probe.result=dict(verified=not failed);probe.shell=Mock();probe.client=Mock()
                def evaluate(expression):
                    order.append('probe' if 'Probe' in expression else 'peer-close')
                    return {} if 'Probe' in expression else True
                probe.evaluate=evaluate;probe.scope=Mock(return_value={'processes':[dict(role='gpu',pid=4,birth='5')]})
                events=queue.Queue();events.put(dict(event='stopping',frames=123))
                if failed:events.put(dict(event='error',reason='bounded source failure'))
                probe.sender=SimpleNamespace(identity={'exit_code':int(failed)},latest={},events=events,reader=None,
                    process=SimpleNamespace(poll=lambda:int(failed)),close=lambda:order.append('sender-close'))
                with patch('native_gpu_rtc_recovery.device_fd_present',return_value=False):probe.close()
                self.assertEqual(order,['probe','sender-close','peer-close'])
                self.assertTrue(probe.result['mpp_device_closed']);self.assertTrue(probe.result['host_sender_closed'])
                self.assertEqual(probe.result['sender_terminal_events'][0]['event'],'stopping')
                probe.client.close.assert_called_once()

    def test_success_claim_rejects_nonzero_sender_exit_after_cleanup(self):
        probe=GpuRtcRecovery.__new__(GpuRtcRecovery);probe.result={'verified':True};probe.shell=Mock();probe.client=Mock()
        probe.evaluate=Mock(return_value=True);probe.scope=Mock(return_value={'processes':[dict(role='gpu',pid=4,birth='5')]})
        probe.sender=SimpleNamespace(identity={'exit_code':1},latest={},events=queue.Queue(),reader=None,
            process=SimpleNamespace(poll=lambda:1),close=Mock())
        with patch('native_gpu_rtc_recovery.device_fd_present',return_value=False),self.assertRaisesRegex(AssertionError,'unclean'):
            probe.close()
        self.assertTrue(probe.result['mpp_device_closed']);probe.client.close.assert_called_once()

    def states(self):
        before=dict(session='a'*32,started=True,stopped=False,error='',peers=1,offers=1,connection='connected',
            backwards=0,invalid=0,video=dict(codec='video/H264',width=640,height=360),
            audio=dict(codec='audio/opus',packets=100),audioContext='running',heldAudioSource=True,
            frames=120,presented=100,time=8000000,audioFrames=100000,audioEnergy=1,received=8,
            tracks=[dict(kind='audio',id='a'),dict(kind='video',id='v')])
        after=copy.deepcopy(before);after.update(frames=250,presented=220,time=16000000,
            audioFrames=500000,audioEnergy=2,received=16);after['audio']['packets']=300
        return before,after

    def test_valid_same_peer_media_audio_and_data_advance(self):
        validate_continuity(*self.states())

    def test_peer_restart_stalled_audio_or_video_never_pass(self):
        for key,value in (('session','b'*32),('peers',2),('offers',2),('tracks',[]),('frames',121),
                ('presented',100),('time',8000000),('audioEnergy',1),('audioFrames',100000),
                ('received',8),('error','decode'),('backwards',1),('heldAudioSource',False),('stopped',True)):
            before,after=self.states();after[key]=value
            with self.subTest(key=key),self.assertRaises(AssertionError):validate_continuity(before,after)

    def test_incomplete_foreign_or_combined_trials_are_refused_before_adb(self):
        import second_sku_platform_trial as actor
        cases=[['--gpu-loss-rtc-host-tools','missing'],
            ['--gpu-loss-rtc-fixture','missing'],
            ['--gpu-loss-actions','--gpu-actions','--gpu-loss-rtc-host-tools','missing','--gpu-loss-rtc-fixture','missing'],
            ['--gpu-loss-actions','--gpu-actions','--gpu-loss-media','h264','--gpu-loss-media-fixture','missing',
                '--gpu-loss-rtc-host-tools','missing','--gpu-loss-rtc-fixture','missing']]
        for extra in cases:
            argv=['actor','--serial','foreign','--archive','missing.amr','--injector','missing',
                '--output','unused',*extra]
            with self.subTest(extra=extra),patch.object(sys,'argv',argv),patch.object(actor.subprocess,'check_output') as adb:
                with self.assertRaises(AssertionError):actor.main()
                adb.assert_not_called()


if __name__=='__main__':unittest.main()
