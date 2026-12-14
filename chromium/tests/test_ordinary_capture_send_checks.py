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
"""Real-source evidence validators, not fabricated camera/MPP acceptance."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import ordinary_package_trial
from ordinary_capture_send_checks import decode_send_title,validate_capture_encoder,capture_audio_health,read_decoder_only_devices,validate_software_encoder
from native_remote_rtc import FixedRTCSession,HostCaptureReceiver,validate_capture_frame_order
from test_ordinary_package_trial import write_preflight_archive
from launch_archive_fixture import update_launch_fixture, synthetic_mpp_receipts


class RealSendTests(unittest.TestCase):
    def test_decoder_only_control_requires_a_complete_known_catalogue(self):
        catalogue='---- SUPPORT DEVICES ----\nDEVICE[ 9]:RKVDEC    HW_ID:0x72bb0f01\nDEVICE[13]:RKJPEGD   HW_ID:0xdb1f0005'
        self.assertFalse(read_decoder_only_devices(lambda command:catalogue)['encoder_registered'])
        for raw in ('',catalogue.splitlines()[0],catalogue+'\nDEVICE[ 4]:RKVENC HW_ID:0x50603313',
                catalogue.replace('0x72bb0f01','0x00000000'),catalogue+'\npermission denied',
                catalogue+'\n'+catalogue.splitlines()[-1]):
            with self.subTest(raw=raw),self.assertRaises(AssertionError):read_decoder_only_devices(lambda command:raw)
        with self.assertRaises(PermissionError):read_decoder_only_devices(lambda command:(_ for _ in ()).throw(PermissionError()))

    def test_native_and_software_results_cannot_be_relabelled(self):
        state=dict(softwareEncoderTrial=True,videoEncoder='OpenH264',powerEfficientEncoder=False)
        log='Pen capture consent opened id=1\nPen capture permission result granted=1 mask=3\nPen capture started id=1\n'
        self.assertFalse(validate_software_encoder(state,log)['hardware_encode'])
        for change in (dict(softwareEncoderTrial=False),dict(videoEncoder='PenMppVideoEncoder'),dict(powerEfficientEncoder=True),dict(powerEfficientEncoder=None)):
            with self.subTest(change=change),self.assertRaises(AssertionError):validate_software_encoder(dict(state,**change),log)
        with self.assertRaises(AssertionError):validate_software_encoder(state,log+'PenMppVideoEncoder ready\n')
        with self.assertRaises(AssertionError):validate_capture_encoder(log)

    def test_software_sender_scope_refuses_before_archive_or_device_access(self):
        base=['trial','--serial','MEB0400008900794','--archive','unused','--output','unused','--capture-send-software-actions']
        for extra in ([],['--capture-send-actions','--serial','7G12000010905426'],
                ['--capture-send-actions','--gpu-actions'],['--capture-send-actions','--browser-mode','rotate90']):
            with self.subTest(extra=extra),patch.object(sys,'argv',base+extra),\
                    patch('ordinary_package_trial.verify_ordinary_launch_archive') as archive,\
                    patch('ordinary_package_trial.subprocess.check_output') as device:
                with self.assertRaisesRegex(AssertionError,'Software send control'):ordinary_package_trial.main()
                archive.assert_not_called();device.assert_not_called()

    def test_encoder_admission_uses_the_actual_receipt_and_runtime_schema(self):
        project=Path(__file__).resolve().parents[2]
        metadata=dict(capture_policy='system-ask',mpp_encoder_inputs=synthetic_mpp_receipts(project)[1],
            embedder_inputs={'pen_browser/pen_web_dialog_state.h':hashlib.sha256((project/'chromium/embedder/pen_web_dialog_state.h').read_bytes()).hexdigest()})
        for enabled in (True,False):
            with self.subTest(enabled=enabled),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);archive=write_preflight_archive(root)
                update_launch_fixture(archive,{'mpp_encoder':enabled},metadata)
                argv=['trial','--serial','MEB0400008900794','--archive',str(archive),'--output',str(root/'output'),
                    '--capture-actions','--capture-send-actions','--remote-media-host','unused','--fixture-directory',str(root)]
                with patch.object(sys,'argv',argv),\
                        patch('ordinary_package_trial.require_image_module',side_effect=RuntimeError('host decoder stop')),\
                        patch('ordinary_package_trial.subprocess.check_output') as adb:
                    with self.assertRaisesRegex(RuntimeError if enabled else AssertionError,
                            'host decoder stop' if enabled else 'packaged native encoder'):
                        ordinary_package_trial.main()
                    adb.assert_not_called()

    def state(self):
        return dict(v=1,s='a'*32,n=1,role='sender',producer='pen',captureSource=True,secure=True,
            error='',stopReason='',started=False,finished=False,trusted=False,generatedFrames=0,
            frames=0,encoded=0,audioPackets=0,received=0,echoed=0,sentWidth=0,sentHeight=0,
            view=[960,222],button=[80,70,240,72],captureTracks=[])

    def test_actual_title_decoder_rejects_untrusted_stale_synthetic_or_guard_output(self):
        def read(state,last=0):return decode_send_title('PENSEND1:'+json.dumps(state),'a'*32,last)
        self.assertIsNone(decode_send_title('not loaded','a'*32,0))
        self.assertEqual(read(self.state(),1),self.state())
        for key,value in (('v',True),('s','foreign'),('n',0),('n',True),('captureSource',False),('secure',False),
                ('error','CaptureGuardTimeout'),('stopReason','timeout'),('generatedFrames',1),('generatedFrames',False),
                ('encoded',True),('button',[0,0,1000,72]),('frames',-1),('view',[True,222]),
                ('captureTracks',[dict(kind='screen',state='live')])):
            state=self.state();state[key]=value
            with self.subTest(key=key),self.assertRaises(AssertionError):read(state)
        with self.assertRaises(AssertionError):read(self.state(),2)
        with self.assertRaises(AssertionError):decode_send_title('PENSEND1:'+' '*4096,'a'*32,0)

    def test_title_sequence_extension_is_bounded_and_explicit(self):
        for limit,soak in ((256,0),(2048,900)):
            state=self.state();state.update(n=limit,gpuSoakSeconds=soak)
            title=lambda:'PENSEND1:'+json.dumps(state)
            self.assertEqual(decode_send_title(title(),'a'*32,0)['n'],limit)
            state['n']+=1
            with self.assertRaises(AssertionError):decode_send_title(title(),'a'*32,0)

    def test_native_output_without_real_consent_or_progress_is_not_accepted(self):
        good='Pen capture consent opened id=1\nPen capture permission result granted=1 mask=3\nPen capture started id=1\nPenMppVideoEncoder ready codec=H264\nPenMppVideoEncoder output frames=121\n'
        self.assertTrue(validate_capture_encoder(good)['real_capture'])
        for bad in (good.replace('121','1'),good.replace('mask=3','mask=1'),good.replace('granted=1','granted=0'),
                good.replace('Pen capture started id=1','no source'),good+'Pen capture consent opened id=2\n',
                good+'PenMppVideoEncoder failed stage=encode\n'):
            with self.assertRaises(AssertionError):validate_capture_encoder(bad)

    def test_real_path_progress_must_not_clear_alsa_stability_warnings(self):
        self.assertTrue(capture_audio_health('normal')['audio_input_stability_accepted'])
        warning='PcmReadi failed with error Broken pipe. Successfully recovered.\n'
        health=capture_audio_health(warning+'PcmReadi failed with error Resource temporarily unavailable. Unsuccessfully recovered.\n')
        self.assertEqual((health['recovered_read_errors'],health['unrecovered_read_errors']),(1,1))
        self.assertFalse(health['audio_input_stability_accepted'])
        for log,key in (('PcmAvailUpdate failed with error Broken pipe. Successfully recovered.','recovered_read_errors'),
                ('[warning] PcmRecover: Input/output error','fatal_read_errors'),
                ('PcmReadi returning less than expected frames: 2 vs. 4. Dropping this buffer.','short_reads_dropped')):
            health=capture_audio_health(log)
            self.assertEqual(health[key],1);self.assertFalse(health['audio_input_stability_accepted'])

    def test_real_receiver_requires_decoded_media_but_does_not_fake_ambient_audio_quality(self):
        state=dict(error='',finished=False,trusted=True,role='receiver',producer='pen',captureSource=True,
            connection='connected',remoteConnection='connected',width=640,height=480,videoCodec='video/H264',
            decoded=150,advancingFrames=30,frameMediaTime=2,frameChecksums=list(range(8)),
            audioCodec='audio/opus',audioPackets=200,decodedAudioFrames=96000,audioRms=0,received=8,echoed=8)
        state.update(frameOrderPolicy='rtp-presentation-v1',mediaTimeRegressions=0,
            frameTimestamps=[dict(mediaTime=(i+1)/4,callbackTime=i*66,presentationTime=i*66,
                rtpTimestamp=1000+i*6000,presentedFrames=i+1) for i in range(8)])
        peer=object.__new__(HostCaptureReceiver);peer.identity={'unit':'not hardware'};peer.observe=lambda:copy.deepcopy(state)
        self.assertFalse(peer.verify()['audio_quality_accepted'])
        for key,value in (('captureSource',False),('decoded',119),('frameChecksums',[1]),('frameChecksums',[True]*8),
                ('advancingFrames',0),('frameMediaTime',0),('decodedAudioFrames',0),('audioPackets',100),('echoed',7)):
            bad=dict(state,**{key:value});peer.observe=lambda:bad
            with self.subTest(key=key),self.assertRaises(AssertionError):peer.verify()
        for token in ('bad','A'*32):
            with self.assertRaises(AssertionError):FixedRTCSession(token)
        fixed=FixedRTCSession('a'*32);self.assertEqual(fixed.begin(),'a'*32)
        with self.assertRaises(AssertionError):fixed.begin()

    def test_actual_received_frame_order_checks_rtp_wrap_and_presentation_not_render_target(self):
        rows=[dict(mediaTime=i/10,callbackTime=i*66,presentationTime=i*66,
            rtpTimestamp=(0xfffff000+i*6000)&0xffffffff,presentedFrames=i+1) for i in range(8)]
        rows[-1]['mediaTime']=.59
        state=dict(frameOrderPolicy='rtp-presentation-v1',mediaTimeRegressions=1,frameTimestamps=rows,frameMediaTime=.59)
        self.assertEqual(validate_capture_frame_order(state)['rtp_advances'],7)
        for key,value in (('rtpTimestamp',(rows[-2]['rtpTimestamp']-1)&0xffffffff),
                ('rtpTimestamp',0x100000000),('rtpTimestamp',None),('presentedFrames',7),
                ('presentationTime',-1),('presentationTime',rows[-2]['presentationTime']-1),
                ('callbackTime',float('nan')),('mediaTime',float('inf'))):
            bad=copy.deepcopy(state);bad['frameTimestamps'][-1][key]=value
            with self.subTest(key=key,value=value),self.assertRaises(AssertionError):validate_capture_frame_order(bad)
        for value in ([],rows[:7],rows*3):
            with self.assertRaises(AssertionError):validate_capture_frame_order(dict(state,frameTimestamps=value))
        repeated=copy.deepcopy(state)
        for row in repeated['frameTimestamps']:row['rtpTimestamp']=10
        with self.assertRaisesRegex(AssertionError,'no RTP progress'):validate_capture_frame_order(repeated)
        with self.assertRaises(AssertionError):validate_capture_frame_order(dict(state,frameOrderPolicy='unqualified'))

    def test_wrong_serial_or_mixed_workloads_refuse_before_device_or_archive_access(self):
        for serial,extra in (('never-use-a-device',['--capture-actions','--remote-media-host','unused']),
            ('MEB0400008900794',[]),('MEB0400008900794',['--capture-actions']),
            ('MEB0400008900794',['--capture-actions','--remote-media-host','unused','--gpu-actions']),
            ('MEB0400008900794',['--capture-actions','--remote-media-host','unused','--capture-frame-actions']),
            ('MEB0400008900794',['--capture-actions','--remote-media-host','unused','--browser-mode','rotate90'])):
            with self.subTest(serial=serial,extra=extra),tempfile.TemporaryDirectory() as temporary:
                root=Path(temporary)
                done=subprocess.run([sys.executable,str(Path(__file__).with_name('ordinary_package_trial.py')),
                    '--serial',serial,'--archive',str(root/'absent'),'--output',str(root/'new'),
                    '--capture-send-actions',*extra],text=True,capture_output=True,timeout=10)
                self.assertNotEqual(done.returncode,0);self.assertIn('Real-source sender requires',done.stderr)
                self.assertEqual(list(root.iterdir()),[])


if __name__=='__main__':unittest.main()
