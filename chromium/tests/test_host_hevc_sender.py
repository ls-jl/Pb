# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exercise the real diagnostic sender methods without importing host GI libs."""
import copy
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch


def load_sender():
    gi=types.ModuleType('gi');gi.require_version=Mock()
    repository=types.ModuleType('gi.repository')
    for name in ('Gst','GstWebRTC','GstSdp','GLib'):setattr(repository,name,Mock())
    repository.GLib.IO_IN=1;repository.GLib.IO_HUP=2
    spec=importlib.util.spec_from_file_location('diagnostic_sender',Path(__file__).with_name('gst_hevc_sender.py'))
    module=importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules,{'gi':gi,'gi.repository':repository}):spec.loader.exec_module(module)
    return module


class SenderProtocolTest(unittest.TestCase):
    def setUp(self):
        self.module=load_sender();self.sender=self.module.Sender.__new__(self.module.Sender)
        self.sender.session='a'*32;self.sender.answered=False;self.sender.pending_ice=[]
        self.sender.rtc=Mock();self.sender.stop=Mock();self.sender.stats=Mock()

    def command(self,op,**fields):
        self.sender.command(dict(session=self.sender.session,op=op,**fields))

    def test_wrong_session_and_unknown_command_cannot_modify_peer(self):
        for value in (dict(session='b'*32,op='stop'),dict(session='a'*32,op='unknown')):
            with self.assertRaises(ValueError):self.sender.command(value)
        self.sender.stop.assert_not_called();self.sender.rtc.emit.assert_not_called()

    def test_ice_bounds_and_pending_to_ready_transition(self):
        for index,candidate in ((True,'ice'),(-1,'ice'),(33,'ice'),(0,''),(0,'x'*8193),(0,None)):
            with self.assertRaises(AssertionError):self.command('ice',index=index,candidate=candidate)
        for index in range(64):self.command('ice',index=0,candidate='candidate:'+str(index))
        before=copy.copy(self.sender.pending_ice)
        with self.assertRaises(AssertionError):self.command('ice',index=0,candidate='overflow')
        self.assertEqual(self.sender.pending_ice,before);self.sender.rtc.emit.assert_not_called()
        self.sender.answered=True;self.command('ice',index=1,candidate='ready')
        self.sender.rtc.emit.assert_called_once_with('add-ice-candidate',1,'ready')

    def test_answer_size_and_repeated_terminal_commands(self):
        for value in (None,42,'','x'*98305):
            with self.assertRaises(AssertionError):self.command('answer',sdp=value)
        self.sender.answered=True
        with self.assertRaises(AssertionError):self.command('answer',sdp='v=0')
        self.command('stop');self.sender.stop.assert_called_once()
        self.command('stats');self.sender.stats.assert_called_once()

    def test_channel_echoes_must_be_ordered_and_session_scoped(self):
        self.sender.echoes=0;self.sender.fail=Mock()
        for index in range(8):self.sender.channel_message(None,'a'*32+':'+str(index))
        self.assertEqual(self.sender.echoes,8);self.sender.fail.assert_not_called()
        self.sender.channel_message(None,'a'*32+':8');self.sender.fail.assert_called_once()
        self.sender.echoes=0;self.sender.fail.reset_mock()
        self.sender.channel_message(None,'b'*32+':0');self.sender.fail.assert_called_once()

    def test_second_batch_is_one_shot_and_requires_the_first_complete_echo(self):
        self.sender.sent=8;self.sender.echoes=7;self.sender.channel=Mock();self.sender.send=Mock()
        with self.assertRaises(AssertionError):self.command('probe')
        self.sender.channel.emit.assert_not_called()
        self.sender.echoes=8;self.command('probe')
        self.assertEqual(self.sender.sent,16)
        self.assertEqual(self.sender.channel.emit.call_args_list,[
            unittest.mock.call('send-string','a'*32+':'+str(index)) for index in range(8,16)])
        self.sender.fail=Mock()
        for index in range(8,16):self.sender.channel_message(None,'a'*32+':'+str(index))
        self.assertEqual(self.sender.echoes,16);self.sender.fail.assert_not_called()
        with self.assertRaises(AssertionError):self.command('probe')

    def test_codec_profiles_change_only_the_explicit_h264_path(self):
        for packets,encoding,dimensions,fps,lifetime in ((dict(codec='hev1.1.6.L63.B0',frames=[]),
                'H265','width=320,height=240',10,45),
                (dict(codec='h264-annexb',frames=[]),'H264','width=640,height=360',15,70)):
            self.module.Gst.parse_launch.reset_mock()
            sender=self.module.Sender('a'*32,packets)
            pipeline=self.module.Gst.parse_launch.call_args.args[0]
            self.assertIn('encoding-name='+encoding,pipeline);self.assertIn(dimensions,pipeline)
            self.assertEqual((sender.fps,sender.lifetime),(fps,lifetime))
            self.assertEqual(sender.channel_prefix,'pen-h264-' if fps==15 else 'pen-hevc-')

    def test_h264_timestamps_use_a_rational_clock(self):
        import base64
        sender=self.sender;sender.live=True;sender.frame_limit=900;sender.count=2;sender.fps=15
        sender.frames=[dict(data=base64.b64encode(b'coded').decode(),key=False)]
        sender.source=Mock();sender.source.emit.return_value=self.module.Gst.FlowReturn.OK
        self.module.Gst.SECOND=1000000000
        self.assertTrue(sender.push())
        buffer=self.module.Gst.Buffer.new_allocate.return_value
        self.assertEqual(buffer.pts,133333333);self.assertEqual(buffer.duration,66666666)
        self.assertEqual(sender.count,3)

    def test_failure_marks_nonzero_exit_and_stop_is_idempotent(self):
        sender=self.sender;sender.live=True;sender.failed=False;sender.count=3;sender.echoes=0
        sender.send=Mock();sender.loop=Mock();sender.pipeline=Mock()
        sender.stop=self.module.Sender.stop.__get__(sender)
        sender.fail('deadline');self.assertTrue(sender.failed)
        sender.send.assert_called_once_with('error',reason='deadline')
        sender.stop();sender.stop()
        sender.pipeline.set_state.assert_called_once_with(self.module.Gst.State.NULL)
        sender.loop.quit.assert_called_once()
        sender.live=True;sender.send.reset_mock()
        self.assertEqual(sender.run(),1)

    def test_normal_run_has_zero_exit(self):
        self.sender.live=True;self.sender.failed=False;self.sender.pipeline=Mock()
        self.sender.loop=Mock();self.sender.send=Mock()
        self.assertEqual(self.sender.run(),0)


if __name__=='__main__':unittest.main()
