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
"""Reject missing transition evidence; these fixtures do not prove playback."""
import unittest
from native_media_transitions import validate_transition_decode


class TransitionTests(unittest.TestCase):
    def test_actual_decode_must_continue_after_replacement(self):
        transitions={'pause':{'seconds':11.2,'after':{'paused':True}},'eos':{'ended':True,'endedEvents':1},'reload':{'sourceEpoch':1}}
        init='PenMppVideoDecoder initialized codec=H264 low_delay=0\n'
        log=init+'PenMppVideoDecoder frames=120\nPenMppVideoDecoder reset held=1\nPenMppVideoDecoder flushed frames=180\n'+init
        with self.assertRaises(AssertionError):validate_transition_decode(log,transitions)
        log+='PenMppVideoDecoder frames=120\n'
        self.assertTrue(validate_transition_decode(log,transitions)['verified'])
        with self.assertRaises(AssertionError):validate_transition_decode(log+'PenMppVideoDecoder failed stage=receive',transitions)
        with self.assertRaises(AssertionError):validate_transition_decode(log.replace('low_delay=0','low_delay=1'),transitions)


if __name__=='__main__':unittest.main()
