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
import ast
import copy
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from native_webaudio_context_checks import verify_closed_clock,verify_resumed_clock,run_context_close
from audio_clock_trace import STAGES


class ContextChecks(unittest.TestCase):
    def test_collector_admits_only_measured_context_lifecycle_paths(self):
        path = Path(__file__).with_name('miniapp_session_trial.py')
        guard = next(node for node in ast.parse(path.read_text()).body
            if isinstance(node, ast.Assert) and isinstance(node.msg, ast.Constant)
            and node.msg.value.startswith('Context close needs'))
        code = compile(ast.Module(body=[guard], type_ignores=[]), str(path), 'exec')
        defaults = dict(hevc_rtc_audio_close=True, hevc_rtc_audio_trace=True,
            hevc_rtc_audio_graph='web-audio', capture_device_profile='meb', gpu_actions=False)
        for profile, gpu in (('meb', False), ('y07', True)):
            with self.subTest(profile=profile, gpu=gpu):
                exec(code, {'args': SimpleNamespace(**dict(defaults,
                    capture_device_profile=profile, gpu_actions=gpu))})
        for changed in (dict(capture_device_profile='y07'), dict(gpu_actions=True),
                dict(capture_device_profile='other'), dict(hevc_rtc_audio_trace=False),
                dict(hevc_rtc_audio_graph='element')):
            with self.subTest(changed=changed), self.assertRaises(AssertionError):
                exec(code, {'args': SimpleNamespace(**dict(defaults, **changed))})
        exec(code, {'args': SimpleNamespace(**dict(defaults,
            hevc_rtc_audio_close=False, capture_device_profile='other'))})

    def test_closed_clock_cannot_pass_without_a_positive_active_control(self):
        active = dict(stages={name: dict(starts=200) for name in STAGES})
        closed = dict(stages={name: dict(starts=0) for name in STAGES})
        verify_closed_clock(active, closed)
        for sample in (dict(stages={name: dict(starts=0) for name in STAGES}),):
            with self.assertRaisesRegex(AssertionError, 'active clock'):
                verify_closed_clock(sample, closed)
        for name in ('WebRtcAudioDeviceImpl::RenderData','MediaStreamAudioSourceHandler::Process'):
            bad = copy.deepcopy(closed);bad['stages'][name]['starts'] = 1
            with self.subTest(name=name), self.assertRaises(AssertionError):
                verify_closed_clock(active, bad)

    def test_actual_close_and_cycle_workflow_keeps_held_node_and_checks_real_resume_progress(self):
        for cycle in (False,True):
            with self.subTest(cycle=cycle):
                context='running';calls=[];ordinal=100;audio=1000;energy=1
                def evaluate(expression):
                    nonlocal context
                    session,action=json.loads('['+expression[len('window.controlHEVCAudio('):-1]+']')
                    self.assertEqual(session,'a'*32);calls.append(action)
                    if action=='suspend':context='suspended'
                    elif action=='resume':context='running'
                    elif action=='close':context='closed'
                    return dict(context=context,held=True,track='live')
                def read():
                    nonlocal ordinal,audio,energy
                    ordinal+=1
                    if context=='running':audio+=480;energy+=.1
                    return dict(audioContext=context,heldSource=True,error='',rtcFrames=ordinal,
                        decodedAudioFrames=audio,audioEnergy=energy)
                now=0
                def clock():
                    nonlocal now
                    now+=1;return now
                empty=dict(stages={name:dict(starts=0,by_pid={}) for name in STAGES})
                active=dict(stages={name:dict(starts=200,by_pid={'17':200}) for name in STAGES})
                result=dict(audio_clock_trace=active)
                with patch('native_webaudio_context_checks.AudioClockTrace') as trace,\
                        patch('native_webaudio_context_checks.time.monotonic',side_effect=clock),\
                        patch('native_webaudio_context_checks.time.sleep'):
                    trace.return_value.finish.side_effect=[empty,active,empty] if cycle else [empty]
                    run_context_close(evaluate,read,Mock(),Path('/unused'),'a'*32,result,cycle)
                self.assertTrue(result['audio_context_close']['completed'])
                self.assertEqual(calls,['retain','suspend','resume','close'] if cycle else ['retain','close'])
                self.assertEqual(trace.return_value.close.call_count,3 if cycle else 1)

    def test_resume_requires_new_native_progress_in_the_original_renderer(self):
        active=dict(stages={name:dict(starts=200,by_pid={'17':200}) for name in STAGES})
        verify_resumed_clock(active,active)
        for change in (dict(starts=0,by_pid={}),dict(starts=200,by_pid={'99':200})):
            bad=copy.deepcopy(active);bad['stages']['PeerConnectionRemoteAudioSource::OnData']=change
            with self.assertRaises(AssertionError):verify_resumed_clock(active,bad)


if __name__ == '__main__':
    unittest.main()
