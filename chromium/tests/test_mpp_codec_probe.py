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
"""Real probe parser/layout helpers under sanitizers, not hardware acceptance."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from native_mpp_codec_trial import classify_case, read_encoder_sessions


class CodecProbeLogicTests(unittest.TestCase):
    def test_unreadable_encoder_state_is_not_treated_as_idle(self):
        def shell(command):
            self.assertEqual(command,'cat /proc/mpp_service/rkvenc0/sessions-info')
            raise subprocess.CalledProcessError(2,['adb','shell','<redacted>'])
        with self.assertRaises(subprocess.CalledProcessError):read_encoder_sessions(shell)
        self.assertEqual(read_encoder_sessions(lambda command:''),'')

    def test_only_identified_rk3562_hevc_init_rejection_is_expected(self):
        row={'kind':'native-official-mpp-codec-probe','browser_accepted':False,
            'codec':'h265','mode':'encode-decode','passed':False,'stage':'encoder-init',
            'code':-1,'encoded':0,'decoded':0,'bytes':0,'encoder_eos':False,'decoder_eos':False}
        args=(['rockchip,rk3562'], 'RKVENC HW_ID:0x50603313',
            'b29e4b798d28a5d0709bff87479d17f247645bc8')
        self.assertEqual(classify_case(row,'h265',1,*args),
            'unsupported-by-pinned-rk3562-capabilities')
        for bad in (dict(row,stage='encode-input'),dict(row,encoded=1),dict(row,mode='decode-only')):
            with self.assertRaises(AssertionError):classify_case(bad,'h265',1,*args)
        with self.assertRaises(AssertionError):classify_case(row,'h265',1,['rockchip,rk3568'],*args[1:])
        with self.assertRaises(AssertionError):classify_case(row,'h265',124,*args)
        with self.assertRaises(AssertionError):classify_case(row,'h265',1,*args[:2],'unverified-revision')

    def test_decode_only_success_is_not_encoder_acceptance(self):
        row={'kind':'native-official-mpp-codec-probe','browser_accepted':False,
            'codec':'h265','mode':'decode-only','passed':True,'code':0,'decoded':12,
            'encoded':0,'decoder_eos':True,'encoder_eos':False,'pixel_markers':True}
        self.assertEqual(classify_case(row,'decode-h265',0,[], '', ''),'verified-native')
        for bad in (dict(row,decoded=11),dict(row,encoder_eos=True),dict(row,pixel_markers=False),dict(row,code=-1)):
            with self.assertRaises(AssertionError):classify_case(bad,'decode-h265',0,[], '', '')

    def test_annex_b_and_marker_layout_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as temporary:
            binary=Path(temporary)/'codec-probe-tests'
            subprocess.run(['c++','-std=c++17','-O1','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',
                str(Path(__file__).with_name('mpp_codec_probe_logic_test.cc')),'-o',str(binary)],check=True,timeout=30)
            subprocess.run([str(binary)],check=True,timeout=10,env=dict(os.environ,
                ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))


if __name__=='__main__':unittest.main()
