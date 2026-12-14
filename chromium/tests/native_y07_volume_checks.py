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
"""Measured Y07 GUI/ALSA route; diagnostic only, never a firmware volume API."""
import hashlib
import re
import time

from native_process_sample import stat_identity
from native_volume_checks import volume_values

ASOUND_SHA256 = 'c7711badd7d018eff2f15889ea708a9c728514aa811a5fa74af6cc6cc067927d'


def sample_y07_output(shell, runtime):
    """Follow the live kernel playback owner, not a guessed process name/FD."""
    status = shell('cat /proc/asound/card0/pcm0p/sub0/status')
    owner = re.search(r'^owner_pid\s*:\s*(\d+)$', status, re.M)
    assert 'state: RUNNING' in status and owner, 'No running playback owner'
    tid = int(owner[1])
    assert tid > 1
    identity = shell('cat /proc/' + str(tid) + '/status')
    tgid = re.search(r'^Tgid:\s*(\d+)$', identity, re.M)
    assert tgid and int(tgid[1]) > 1, 'Missing playback process identity'
    pid = tgid[1]
    assert shell('readlink /proc/' + pid + '/exe') == runtime + '/pen_browser', 'Foreign playback owner'
    before = stat_identity(shell('cat /proc/' + pid + '/stat'))
    # Chromium may replace argv with one space-separated process title.
    command = shell("tr '\\000' ' ' < /proc/" + pid + '/cmdline').replace('\0', ' ').split()
    assert '--type=utility' in command and '--utility-sub-type=audio.mojom.AudioService' in command, 'Not the owned AudioService'
    libraries = sorted({line.split()[-1] for line in shell('cat /proc/' + pid + '/maps').splitlines()
                        if '/libasound.so' in line})
    assert libraries and all(re.fullmatch(r'/usr/lib/libasound\.so\.2(?:\.\d+)*',name) for name in libraries), 'Matching firmware ALSA missing/mixed'
    assert '--pen-runtime' in command and '--pen-audio-library=firmware' in command, 'Not the firmware ALSA launch profile'
    fds = re.findall(r'\s(\d+) -> /dev/snd/pcmC0D0p$', shell('ls -l /proc/' + pid + '/fd'), re.M)
    assert len(fds) == 1, 'Expected one owned physical playback FD'
    after = stat_identity(shell('cat /proc/' + pid + '/stat'))
    assert before['birth'] == after['birth'] and after['state'] not in ('T', 't', 'Z'), 'AudioService changed'
    final = shell('cat /proc/asound/card0/pcm0p/sub0/status')
    final_owner = re.search(r'^owner_pid\s*:\s*(\d+)$', final, re.M)
    assert 'state: RUNNING' in final and final_owner and int(final_owner[1]) == tid, 'Playback ownership changed'
    return {'pid': int(pid), 'birth': after['birth'], 'playback_tid': tid,
            'physical_pcm_fds': 1, 'libraries': libraries, 'pcm_running': True}


def system_volume_trial_y07(shell, observe, evidence, touch, scene, permission, effective_gate, runtime):
    """GUI-only decrease/restore, session-owned scene authority and live playback."""
    configuration = shell('cat /etc/asound.conf')
    assert hashlib.sha256(configuration.encode()).hexdigest() == ASOUND_SHA256, 'Unverified Y07 ALSA route'
    before = volume_values(shell)
    assert before == (134, 134), 'Y07 slider requires its measured original state'
    baseline = observe()
    assert baseline['inputAudit'] and baseline['inputEvents'] > 0, 'No trusted input-audit positive control'
    assert baseline['audioContext'] == 'running' and not baseline['finished']
    origin = scene()
    assert origin['state'] == 1 and permission() == '1' and effective_gate() == '1', 'Host not ready before control center'
    owner = sample_y07_output(shell, runtime)
    result = {'before': before, 'steps': [], 'restored': False, 'closed': False,
              'asound_sha256': ASOUND_SHA256, 'audio_before': owner,
              'before_media': baseline, 'before_scene': origin, 'acoustic_measurement': False}
    evidence['system_volume'] = result
    opened = False

    def wait_scene(state, previous):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            value = scene()
            # input-enabled is the MiniApp Page visibility request, not the
            # effective gate: same-page system panels need not emit onHide.
            if value['state'] == state and value['observed_us'] > previous['observed_us'] and effective_gate() == str(state):
                value['effective_input_gate'] = str(state)
                value['page_visibility_request'] = permission()
                return value
            time.sleep(.1)
        raise AssertionError('Host did not publish the expected control-center state')

    def slider(y, expected):
        touch('tap', (352, y))
        deadline = time.monotonic() + 2
        while time.monotonic() < deadline:
            values = volume_values(shell)
            if values == expected:
                result['steps'].append({'y': y, 'control_values': values})
                return
            time.sleep(.1)
        raise AssertionError('Measured system volume position changed')

    def check_media():
        value = observe()
        assert value['audioContext'] == 'running' and not value['finished'] and not value['error']
        assert value['audioPackets'] > baseline['audioPackets'] and value['frames'] > baseline['frames']
        assert value['inputEvents'] == baseline['inputEvents'], 'System UI touch leaked to the webpage'
        output = sample_y07_output(shell, runtime)
        assert (output['pid'], output['birth']) == (owner['pid'], owner['birth']), 'AudioService restarted'
        return value, output

    try:
        # Set cleanup responsibility before sending a gesture that may partly work.
        opened = True
        touch('swipe', (284, 5), (284, 430))
        blocked = wait_scene(0, origin)
        result['blocked_scene'] = blocked
        time.sleep(1.2)  # UI animation settling, not input-authority evidence.
        slider(883, (109, 109))
        value, output = check_media()
        result['lower_media'], result['lower_audio'] = value, output
        slider(859, before)
        value, output = check_media()
        result['restored_media'], result['restored_audio'] = value, output
    finally:
        if opened:
            try:
                if volume_values(shell) != before:
                    try:
                        slider(859, before)
                    except Exception as error:
                        # Original-only emergency restoration is a failed GUI gate.
                        result['gui_restore_error'] = str(error)
                        shell('amixer -D hw:0 cset name="Master Playback Volume" 134,134')
                        result['emergency_mixer_restore'] = True
                result['after'] = volume_values(shell)
                result['restored'] = result['after'] == before
            finally:
                touch('swipe', (284, 1208), (284, 400))
                result['returned_scene'] = wait_scene(1, result.get('blocked_scene', origin))
                result['closed'] = True
    assert result['restored'] and not result.get('emergency_mixer_restore'), 'GUI volume was not restored'
    result['after_media'], result['audio_after'] = check_media()
    result['input_arbitration_verified'] = True
    result['firmware_default_route_verified'] = True
    return result
