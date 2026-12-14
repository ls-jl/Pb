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
"""Real sender/receiver acceptance logic; no fabricated hardware success."""
import copy
import unittest
from unittest.mock import Mock,patch
import sys
import miniapp_rotation_trial
from native_remote_send_checks import validate_send_log
from native_remote_rtc import HostRTCReceiver
from native_rotated_media_checks import run_rotated_media_checks
from synthetic_rtc_host_trial import pair_ready


class SendEvidenceTest(unittest.TestCase):
    def test_host_pair_waits_for_both_independent_statistics_windows(self):
        sender=dict(encoded=119,trusted=True,captureSource=False,connection='connected')
        receiver=dict(decoded=120,markerUnique=12,echoed=8,captureSource=False,
            connection='connected',remoteConnection='connected')
        self.assertFalse(pair_ready(sender,receiver))
        self.assertTrue(pair_ready(dict(sender,encoded=120),receiver))
        for key,value in (('decoded',119),('markerUnique',7),('captureSource',True),('connection','disconnected')):
            self.assertFalse(pair_ready(dict(sender,encoded=130),dict(receiver,**{key:value})))

    def test_sender_cli_rejects_unknown_or_mixed_scope_before_device_access(self):
        for extra in ([],['--media-actions'],['--media-actions','--media-native-only'],
            ['--media-actions','--media-native-only','--remote-media-host','unused','--device-profile','y07'],
            ['--media-actions','--media-native-only','--remote-media-host','unused','--gpu-actions']):
            argv=['trial','--serial','unused','--archive','absent.amr','--output','unused','--remote-send-actions',*extra]
            with self.subTest(extra=extra),patch.object(sys,'argv',argv),patch('miniapp_rotation_trial.subprocess.check_output') as adb:
                with self.assertRaisesRegex(AssertionError,'Independent sender requires native-only measured CPU/X7 media'):
                    miniapp_rotation_trial.main()
                adb.assert_not_called()

    def test_real_media_dispatch_does_not_enter_receive_decoder_checks(self):
        objects=[Mock() for _ in range(8)];shell,current,inject,evidence,receiver,capture,output,directory=objects
        with patch('native_remote_send_checks.run_remote_send_checks',return_value='sent') as send:
            actual=run_rotated_media_checks('serial','endpoint','fixture',False,shell,'runtime','work',current,
                inject,capture,output,directory,evidence,remote_sender=receiver,remote_send=True)
        self.assertEqual(actual,'sent')
        send.assert_called_once_with('endpoint','fixture',shell,'runtime','work',current,inject,evidence,receiver)

    def test_encoder_probe_or_software_output_is_not_native_progress(self):
        good='PenMppVideoEncoder ready codec=H264 format=NV12\nPenMppVideoEncoder output frames=1\nPenMppVideoEncoder output frames=121\n'
        self.assertTrue(validate_send_log(good)['actual_native_output'])
        for bad in (good.replace('121','1'),good.replace('PenMppVideoEncoder ready codec=H264','not ready'),
            good+'PenMppVideoEncoder failed stage=encode\n',good+'Pen capture consent opened\n',good+'Pen capture started id=1\n'):
            with self.subTest(log=bad),self.assertRaises(AssertionError):validate_send_log(bad)

    def test_independent_receiver_requires_pixels_rtp_audio_and_bidirectional_data(self):
        good=dict(role='receiver',producer='pen',trusted=True,error='',finished=False,
            connection='connected',remoteConnection='connected',width=640,height=480,
            videoCodec='video/H264',decoded=150,markerUnique=12,markerIndices=list(range(12)),
            audioCodec='audio/opus',audioPackets=200,audioRms=.01,received=8,echoed=8)
        peer=object.__new__(HostRTCReceiver);peer.identity={'host_only':'fixture'}
        peer.observe=lambda:copy.deepcopy(good)
        self.assertTrue(peer.verify()['independent_host_receiver'])
        for key,value in (('role','sender'),('producer','host'),('trusted',False),('error','bad'),('finished',True),
            ('connection','disconnected'),('width',320),('decoded',119),('markerUnique',1),('markerIndices',[0]*12),
            ('markerIndices',[3,2,1,0,4,5,6,7]),('audioRms',0),('audioPackets',100),('echoed',7)):
            bad=dict(good,**{key:value});peer.observe=lambda:bad
            with self.subTest(key=key,value=value),self.assertRaises(AssertionError):peer.verify()


if __name__=='__main__':unittest.main()
