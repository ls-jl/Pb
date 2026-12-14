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
"""Bounded stock-GPU AV orchestration; Home and native ownership belong to main."""
import re
import time

from capture_trial_profile import CaptureTrialProfile, capture_trial_profile
from cdp_client import Client, get_json
from native_capture_av_checks import control_center_command, run_capture_av_checks

ROOT_URL = 'http://127.0.0.1:49153/rotation-seat.html?gpu=1'
CAPTURE_URL = 'http://127.0.0.1:49153/capture-av.html'
MEASURED = {'MEB0400008900794': 'meb', 'MEA2300009007113': 'y02'}


def measured_profile(profile):
    assert isinstance(profile, CaptureTrialProfile) and profile.serial in MEASURED, 'Measured Orange/Y02 profile required'
    assert all(type(values) is tuple and all(type(n) is int for n in values)
        for values in (profile.screen, profile.crop, profile.touch_offsets)) and type(profile.inset) is int, \
        'Capture geometry requires exact integer coordinates'
    expected = capture_trial_profile(MEASURED[profile.serial])
    assert (profile.screen, profile.crop, profile.inset, profile.touch_offsets) == (
        expected.screen, expected.crop, expected.inset, expected.touch_offsets), 'Native capture geometry changed'
    return expected


def validate_raw_command(command, profile, system_close=False):
    """Validate syntax/geometry only, never session or foreground authority."""
    measured_profile(profile)
    assert type(system_close) is bool and type(command) is str, 'Explicit raw command/close mode required'
    close = control_center_command(profile, False)
    if system_close:
        assert command == close, 'System-close exception requires the exact measured close drag'
        return 'system-close'
    if command == control_center_command(profile, True):
        return 'system-open'
    match = re.fullmatch(r'tap (0|[1-9][0-9]{0,4}) (0|[1-9][0-9]{0,4})', command)
    assert match, 'Unapproved raw capture input command'
    x, y = map(int, match.groups())
    xmin, xmax, ymin, ymax = profile.crop
    assert xmin <= x <= xmax and ymin <= y <= ymax, 'Raw capture tap outside measured crop'
    return 'tap'


def pending_home_check(endpoint, expected_final):
    """One fresh read-only witness immediately before Home, never a guard reset."""
    assert type(expected_final) is dict and all(type(expected_final.get(k)) is str and expected_final[k]
        for k in ('target_id', 'frame_id', 'loader')), 'Missing final AV document identity'

    def target():
        pages = [p for p in get_json(endpoint+'/json/list') if p.get('type') == 'page']
        assert len(pages) == 1, 'Pending Home requires exactly one AV page'
        page = pages[0]
        assert page.get('id') == expected_final['target_id'] and page.get('url') == CAPTURE_URL and \
            type(page.get('webSocketDebuggerUrl')) is str and page['webSocketDebuggerUrl'], \
            'Pending Home AV target changed'
        return page

    original = target()
    client = Client(original['webSocketDebuggerUrl'])
    try:
        def call(method, params=None):
            reply = client.call(method, params or {})
            assert type(reply) is dict and not reply.get('exceptionDetails') and not reply.get('errorText'), \
                'Pending Home AV CDP read failed'
            return reply

        def document():
            frame = call('Page.getFrameTree')['frameTree']['frame']
            assert frame.get('id') == expected_final['frame_id'] and frame.get('loaderId') == expected_final['loader'] and \
                frame.get('url') == CAPTURE_URL, 'Pending Home AV document changed'

        document()
        live = call('Runtime.evaluate', {'expression': 'window.captureAVProbe?.()',
            'returnByValue': True})['result'].get('value')
        assert type(live) is dict and live.get('tracks') == {'audio': 'live', 'video': 'live'} and \
            type(live.get('autoStopped')) is int and live['autoStopped'] == 0, 'AV sources ended before actual Home'
        assert type(live.get('audioFrames')) is int and live['audioFrames'] >= 4800 and \
            type(live.get('videoFrames')) is int and live['videoFrames'] >= 5, 'No live AV callback counts before Home'
        document()
        assert target()['webSocketDebuggerUrl'] == original['webSocketDebuggerUrl'], 'Pending Home AV socket changed'
        return dict(target_id=expected_final['target_id'], frame_id=expected_final['frame_id'],
            loader=expected_final['loader'], audio_frames=live['audioFrames'], video_frames=live['videoFrames'],
            auto_stopped=0)
    finally:
        client.close()


def run_checks(endpoint, shell, raw_inject, work, runtime, session, evidence, profile, *, before_home):
    """Verify one known document, reuse the real AV actor, leave both sources live."""
    assert callable(before_home), 'A main-owned before_home callback is required'
    measured_profile(profile)
    assert type(session) is str and re.fullmatch(r'[0-9a-f]{32}', session), 'Invalid current session'
    assert type(evidence) is dict and 'native_stock_capture' not in evidence and 'capture_av' not in evidence, \
        'System AV must run once in a fresh evidence scope'
    result = dict(completed=False, pending_home=False, home_completed=False,
        raw_media_saved=False, media_transmission=False, gpu_verified_by_wrapper=False)
    evidence['native_stock_capture'] = result

    def target(expected=None, *, pending=False):
        pages = [p for p in get_json(endpoint+'/json/list') if p.get('type') == 'page']
        assert len(pages) == 1, 'System AV requires exactly one page target'
        page = pages[0]
        assert all(type(page.get(k)) is str and page[k] for k in ('id', 'webSocketDebuggerUrl')) and \
            type(page.get('url')) is str and (page['url'] or pending and expected is not None), \
            'Incomplete system AV target'
        if expected is not None:
            assert all(page[k] == expected[k] for k in ('id', 'webSocketDebuggerUrl')), 'System AV target replaced'
        return page

    def call(client, method, params=None):
        reply = client.call(method, params or {})
        assert type(reply) is dict and not reply.get('exceptionDetails') and not reply.get('errorText'), \
            'System AV CDP/navigation failed'
        return reply

    def document(client):
        frame = call(client, 'Page.getFrameTree')['frameTree']['frame']
        assert all(type(frame.get(k)) is str and frame[k] for k in ('id', 'loaderId', 'url')), \
            'Incomplete system AV main document'
        return frame

    original = target()
    assert original['url'] == ROOT_URL, 'Unexpected initial system AV page'
    client = Client(original['webSocketDebuggerUrl'])
    try:
        old = document(client)
        assert old['url'] == ROOT_URL, 'Initial system AV frame/target disagree'
        navigation = call(client, 'Page.navigate', {'url': CAPTURE_URL})
        assert navigation.get('frameId') == old['id'] and type(navigation.get('loaderId')) is str and \
            navigation['loaderId'] and navigation['loaderId'] != old['loaderId'], 'No new AV navigation identity'
        deadline = time.monotonic()+10
        consistent = 0
        while time.monotonic() < deadline:
            page, frame = target(original, pending=True), document(client)
            assert frame['id'] == old['id'], 'AV main frame replaced'
            assert page['url'] in ('', ROOT_URL, CAPTURE_URL), 'AV navigation redirected its target'
            if frame['url'] == ROOT_URL:
                assert frame['loaderId'] == old['loaderId'], 'Initial AV document unexpectedly reloaded'
            else:
                assert frame['url'] == CAPTURE_URL and frame['loaderId'] == navigation['loaderId'], \
                    'AV navigation entered an unknown document'
            # Y02 may omit the list URL only while this registered navigation
            # retains a known old/new frame tuple. It is never ready evidence.
            consistent = consistent+1 if page['url'] == frame['url'] == CAPTURE_URL else 0
            if consistent >= 2:
                value = call(client, 'Runtime.evaluate', {'expression':
                    '({url:location.href,ready:document.readyState,probe:typeof window.captureAVProbe,configure:typeof window.configureCaptureAV})',
                    'returnByValue': True})['result'].get('value')
                assert type(value) is dict and value.get('url') == CAPTURE_URL, 'AV evaluation belongs to another document'
                if value.get('ready') in ('interactive', 'complete') and value.get('probe') == value.get('configure') == 'function':
                    break
            time.sleep(.05)
        else:
            raise AssertionError('Exact AV document did not become ready')
        # Once confirmed, even an empty target URL is an identity failure.
        page, frame = target(original), document(client)
        assert page['url'] == frame['url'] == CAPTURE_URL and frame['id'] == old['id'] and \
            frame['loaderId'] == navigation['loaderId'], 'Confirmed AV document changed'
        result['navigation'] = dict(target_id=original['id'], frame_id=old['id'],
            initial_loader=old['loaderId'], loader=navigation['loaderId'], url=CAPTURE_URL)
    finally:
        client.close()

    # The actor keeps its own bound CDP connection and performs its existing
    # same-page reload controls. Main guards each raw touch and shell boundary.
    callback_active, callback_calls, callback_complete, callback_invalid = True, 0, False, False

    def checked_before_home():
        nonlocal callback_calls, callback_complete, callback_invalid
        callback_calls += 1
        if not callback_active or callback_calls != 1:
            callback_invalid = True
            raise AssertionError('before_home must run exactly once inside the AV actor')
        try:
            before_home()
        except BaseException:
            callback_invalid = True
            raise
        callback_complete = True

    try:
        run_capture_av_checks(endpoint, shell, raw_inject, work, runtime, session, evidence, profile,
            system_inject=raw_inject, before_home=checked_before_home)
    finally:
        callback_active = False
    assert callback_calls == 1 and callback_complete and not callback_invalid, \
        'AV actor must complete before_home exactly once before returning'
    actor = evidence.get('capture_av')
    assert type(actor) is dict and actor.get('accepted') is True and actor.get('raw_media_saved') is False and \
        actor.get('media_transmission') is False, 'Combined AV actor did not accept its bounded checks'
    steps = actor.get('steps')
    assert type(steps) is list and steps and steps[-1].get('kind') == 'pending-home', 'AV actor did not leave actual Home pending'
    page = target(original)
    assert page['url'] == CAPTURE_URL, 'AV actor departed its exact fixture'
    client = Client(page['webSocketDebuggerUrl'])
    try:
        frame = document(client)
        assert frame['id'] == old['id'] and frame['url'] == CAPTURE_URL, 'Final AV frame identity changed'
        # Reloads are expected inside the actor; never reuse the pre-actor loader.
        live = call(client, 'Runtime.evaluate', {'expression': 'window.captureAVProbe?.()',
            'returnByValue': True})['result'].get('value')
        assert type(live) is dict and live.get('tracks') == {'audio': 'live', 'video': 'live'} and \
            type(live.get('autoStopped')) is int and live['autoStopped'] == 0, 'AV sources ended before actual Home'
        assert type(live.get('audioFrames')) is int and live['audioFrames'] >= 4800 and \
            type(live.get('videoFrames')) is int and live['videoFrames'] >= 5, 'No final simultaneous AV callbacks'
        result['final'] = dict(target_id=page['id'], frame_id=frame['id'], loader=frame['loaderId'],
            audio_frames=live['audioFrames'], video_frames=live['videoFrames'])
    finally:
        client.close()
    result.update(completed=True, pending_home=True)
    return result
