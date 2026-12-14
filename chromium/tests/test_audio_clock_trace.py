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
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from audio_clock_trace import AudioClockTrace, STAGES, summarize_audio_clock


class AudioClockTests(unittest.TestCase):
    def test_upstream_slices_keep_process_ownership_and_do_not_double_count(self):
        name = STAGES[1]
        data = json.dumps({'traceEvents': [
            dict(name=name, ph='B', pid=25, ts=1), dict(name=name, ph='E', pid=25, ts=2),
            dict(name=name, ph='X', pid=25, ts=3), dict(name=name, ph='X', pid=26, ts=3),
            dict(name='not a clock', ph='X', pid=25, ts=3)]})
        result = summarize_audio_clock(data)
        self.assertEqual(result['stages'][name], dict(starts=3, by_pid={'25': 2, '26': 1}))
        self.assertEqual(result['stages'][STAGES[0]]['starts'], 0)
        for change in (dict(pid=True), dict(pid=0), dict(ts='1'), dict(ts=-1), dict(ts=float('nan'))):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                summarize_audio_clock(json.dumps({'traceEvents': [dict(name=name, ph='X', pid=25, ts=1) | change]}))

    def test_trace_is_explicit_bounded_and_does_not_change_audio_routing(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'audio.json'
            browser = Mock()
            trace = AudioClockTrace(browser, path)
            method, config = browser.call.call_args.args
            self.assertEqual(method, 'Tracing.start')
            self.assertEqual(config['traceConfig']['traceBufferSizeInKb'], 4096)
            self.assertNotIn('disabled-by-default-memory-infra', config['traceConfig']['includedCategories'])
            data = b'{"traceEvents":[]}'
            with patch('audio_clock_trace.read_trace_stream', return_value=data) as read:
                receipt = trace.finish()
            read.assert_called_once_with(browser, limit=16*1024*1024)
            self.assertEqual(path.read_bytes(), data)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(receipt['stages'][STAGES[0]]['starts'], 0)
            trace.close()
            browser.close.assert_called_once()
            self.assertEqual(browser.call.call_count, 1)

    def test_errors_close_connections_and_cannot_overwrite_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'audio.json'
            browser = Mock()
            trace = AudioClockTrace(browser, path)
            with patch('audio_clock_trace.read_trace_stream', side_effect=RuntimeError('lost')):
                with self.assertRaisesRegex(RuntimeError, 'lost'):
                    trace.finish()
            browser.close.assert_called_once()
            self.assertFalse(path.exists())
            path.write_text('retained')
            second = Mock()
            with self.assertRaises(AssertionError):
                AudioClockTrace(second, path)
            self.assertEqual(path.read_text(), 'retained')
            second.call.assert_not_called()
            second.close.assert_called_once()
            third = Mock()
            active = AudioClockTrace(third, Path(temp)/'other.json')
            active.close();active.close()
            third.call.assert_any_call('Tracing.end')
            self.assertEqual(third.call.call_count, 2)
            third.close.assert_called_once()


if __name__ == '__main__':
    unittest.main()
