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
"""Explicit real AudioContext operations on the owned synthetic RTC fixture."""
import json
import time
from pathlib import Path
from audio_clock_trace import AudioClockTrace


def verify_closed_clock(active, closed):
    stage = 'WebRtcAudioDeviceImpl::RenderData'
    assert active['stages'][stage]['starts'] > 0, 'No same-build active clock control'
    assert closed['stages'][stage]['starts'] == 0, 'Closed AudioContext retains a WebRTC decoder clock'
    assert closed['stages']['MediaStreamAudioSourceHandler::Process']['starts'] == 0, 'Closed context still processes WebAudio'


def verify_resumed_clock(active, resumed):
    for stage in ('WebRtcAudioDeviceImpl::RenderData','PeerConnectionRemoteAudioSource::OnData',
                  'MediaStreamAudioSourceHandler::Process'):
        assert resumed['stages'][stage]['starts'] > 0, 'Resumed audio clock or source did not run'
        assert resumed['stages'][stage]['by_pid'].keys() == active['stages'][stage]['by_pid'].keys(), \
            'Resume changed the measured renderer cohort'


def run_context_close(evaluate, read, browser_factory, output, session, result, cycle=False):
    state = {'completed': False, 'operation': 'retain-source-and-close', 'no_forced_gc': True}
    result['audio_context_close'] = state
    def control(action):
        return evaluate('window.controlHEVCAudio('+json.dumps(session)+','+json.dumps(action)+')')
    held = control('retain')
    assert held == dict(context='running', held=True, track='live'), held
    if cycle:
        state['suspended'] = control('suspend')
        assert state['suspended'] == dict(context='suspended', held=True, track='live')
        trace = AudioClockTrace(browser_factory(), Path(output)/'audio-clock-suspended.json')
        try:
            start = time.monotonic()
            while time.monotonic()-start < 2:
                value = read()
                assert value['audioContext'] == 'suspended' and value['heldSource'] and not value['error']
                time.sleep(.1)
            state['suspend_trace'] = trace.finish()
            verify_closed_clock(result['audio_clock_trace'], state['suspend_trace'])
        finally:
            trace.close()
        before_resume = read()
        state['resumed'] = control('resume')
        assert state['resumed'] == dict(context='running', held=True, track='live')
        deadline = time.monotonic()+3
        while time.monotonic() < deadline:
            value = read()
            if value['audioEnergy'] > before_resume['audioEnergy'] and value['decodedAudioFrames'] > before_resume['decodedAudioFrames']:
                break
            time.sleep(.1)
        else:
            raise AssertionError('Resumed context did not receive real audio')
        state['resumed_audio'] = dict(frames=value['decodedAudioFrames'],energy=value['audioEnergy'])
        trace = AudioClockTrace(browser_factory(), Path(output)/'audio-clock-resumed.json')
        try:
            start = time.monotonic()
            while time.monotonic()-start < 2:
                value = read()
                assert value['audioContext'] == 'running' and value['heldSource'] and not value['error']
                time.sleep(.1)
            state['resume_trace'] = trace.finish()
            verify_resumed_clock(result['audio_clock_trace'], state['resume_trace'])
        finally:
            trace.close()
    state['closed'] = control('close')
    assert state['closed'] == dict(context='closed', held=True, track='live'), state['closed']
    before = read()
    trace = AudioClockTrace(browser_factory(), Path(output)/'audio-clock-closed.json')
    try:
        start = time.monotonic()
        while time.monotonic()-start < 2:
            value = read()
            assert value and value['audioContext'] == 'closed' and value['heldSource'] and not value['error']
            time.sleep(.1)
        state['trace'] = trace.finish()
        state['after'] = read()
        assert state['after']['rtcFrames'] > before['rtcFrames'], 'Closing audio destroyed the live video receiver'
        verify_closed_clock(result['audio_clock_trace'], state['trace'])
        state['completed'] = True
    finally:
        trace.close()
