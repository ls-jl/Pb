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
"""Actual browser continuity across three owned normal kernel-reset requests."""
import shlex
import time

from cdp_client import Client, get_json
from native_renderer_evidence import observe_renderer
from native_settings_controls import SettingsControls


COLORS = ((51, 153, 230), (230, 153, 51), (51, 204, 102), (179, 77, 204))


def validate_reset_actor(record, native_owner, serial):
    """Successful synchronous reset is not a physical-retirement certificate."""
    assert record['kind'] == 'normal-gpu-reset-control-v1'
    assert record['success'] is True and record['phase'] == 'complete' and record['errno'] == 0
    assert record['attempted'] is True and record['write_return'] == 2 and record['write_errno'] == 0
    assert record['owner_pid'] == int(native_owner['pid'])
    for key, source in (('owner_birth', 'birth'), ('boot', 'boot'), ('trial', 'trial')):
        assert record[key] == native_owner[source], 'Reset actor used a stale owner'
    assert record['module_inode'] == native_owner['module2'].split(':')[2]
    assert record['serial_selector'] == serial
    before, after = record['before'], record['after']
    assert type(before) is int and type(after) is int and 0 <= before < after <= 0xffffffff
    assert 2 <= after - before <= 0x7fffffff, 'No valid reset-spanning disjoint change'
    assert record['runtime_pm_before'] == record['runtime_pm_after'] == 'active'
    assert type(record['samples']) is int and 1 <= record['samples'] <= 501
    assert record['counter_source'] == 'monitor-context-disjoint-query'
    assert type(record['monitor_contexts_created']) is int and record['monitor_contexts_created'] == 1
    assert record['monitor_setup_attempted'] is True
    assert record['monitor_closed'] is True and record['monitor_close_errno'] == 0
    assert record['reset_status_checked'] is True and record['reset_status_available'] is False
    assert record['retirement_known'] is False and record['kernel_syscall_may_block'] is True
    return record


def validate_page(value, initial, phase, viewport, minimum_frames):
    assert value['token'] == initial['token'] and value['url'] == initial['url'], 'Page replaced/reloaded'
    assert value['builds'] == 1 and value['lost'] == value['restored'] == 0, 'Retained GL context was replaced'
    assert not value['error'], value['error']
    assert 'Mali' in value['renderer']
    assert (value['width'], value['height']) == viewport
    assert value['phase'] == value['painted'] == phase and value['frames'] >= minimum_frames
    pixel = value['pixel']
    assert len(pixel) == 4 and pixel[3] == 255
    assert all(abs(a - b) <= 2 for a, b in zip(pixel[:3], COLORS[phase])), 'Incorrect GL readback phase'
    assert value['trusted'], 'Unexpected untrusted page input'


def same_processes(before, after):
    for role in ('browser', 'gpu', 'weston'):
        left = [(p['pid'], p['birth']) for p in before['processes'] if p['role'] == role]
        right = [(p['pid'], p['birth']) for p in after['processes'] if p['role'] == role]
        assert len(left) == 1 and left == right, role + ' changed during retained-session reset'


def run_kernel_reset_checks(endpoint, url, shell, inject, work, runtime, owner, session,
                            evidence, capture, scope, guard, geometry, serial, output, reset_once):
    from PIL import Image
    from miniapp_rotation_trial import scanout_point
    result = dict(verified=False, kernel_fatal_recovery_accepted=False,
                  mode='normal-kernel-reset-retained-context', requests=0, rounds=[])
    evidence['native_gpu_kernel_reset'] = result
    controls = SettingsControls(inject, geometry)
    viewport = (geometry.width, geometry.height - geometry.toolbar)

    def wait(predicate, label, seconds=12):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            value = predicate()
            if value:
                return value
            time.sleep(.1)
        raise AssertionError(label)

    def evaluate(expression):
        targets = [p for p in get_json(endpoint + '/json/list') if p['type'] == 'page']
        assert len(targets) == 1 and targets[0]['url'] == url, 'Kernel-reset page changed'
        client = Client(targets[0]['webSocketDebuggerUrl'])
        try:
            response = client.call('Runtime.evaluate', dict(expression=expression, returnByValue=True))
            assert not response.get('exceptionDetails'), 'Fixture evaluation failed'
            return response['result'].get('value')
        finally:
            client.close()

    def page():
        return evaluate('window.kernelResetResult?.()')

    def pixels(phase):
        label = 'kernel-reset-phase-' + str(phase)
        path = output / (label + '.png')
        assert not path.exists(), 'Retained capture must be new'
        capture(label)
        with Image.open(path) as image:
            image = image.convert('RGB')
            size = ((geometry.height, geometry.width) if geometry.rotation in (90, 270)
                    else (geometry.width, geometry.height))
            assert image.size == size
            points = [scanout_point(x, geometry.toolbar + y, geometry.width, geometry.height,
                                   geometry.rotation) for x, y in ((48, 48), (60, 60), (72, 72))]
            values = [image.getpixel(point) for point in points]
        assert all(max(abs(a - b) for a, b in zip(value, COLORS[phase])) <= 4
                   for value in values), 'Retained scanout does not contain the new GPU phase'
        return dict(points=points, rgb=values, expected=COLORS[phase])

    initial = wait(lambda: (v := page()) and (v['error'] or v['frames'] >= 10) and v,
                   'Initial GL workload not ready')
    assert initial['token'] and initial['url'] == url
    controls.open('appearance'); controls.row('appearance', 1, toggle=True); controls.close()
    controls.tap(*geometry.fixture_write())
    initial = wait(lambda: (v := page()) and v['clicks'] == 1 and v, 'No trusted pre-reset input')
    validate_page(initial, initial, 0, viewport, 10)
    guard.verify_active(session, 'native')
    native_owner = guard.journal()
    mapping = scope('scoped')
    same_processes(mapping, mapping)
    record = wait(lambda: observe_renderer(shell, work, session, owner, mapping, 'gpu'),
                  'No actual MiniApp renderer observation')
    result['initial'] = dict(page=initial, renderer=record, scope=mapping, pixels=pixels(0))
    previous = initial
    for phase in (1, 2, 3):
        guard.verify_active(session, 'native')
        assert guard.journal() == native_owner
        assert shell('cat ' + shlex.quote(work + '/browser-session')) == session
        result['requests'] += 1
        actor = reset_once(phase, native_owner)
        result['rounds'].append(dict(actor=actor, verified=False))
        validate_reset_actor(actor, native_owner, serial)
        if phase > 1:
            assert actor['before'] >= result['rounds'][-2]['actor']['after'], 'Stale/replayed reset counters'
        assert evaluate('window.kernelResetPaint(' + str(phase) + ')') is True
        current = wait(lambda: (v := page()) and (v['error'] or
                       v['painted'] == phase) and v,
                       'GPU did not paint a fresh post-reset phase')
        validate_page(current, initial, phase, viewport, previous['frames'] + 1)
        painted = current
        current = wait(lambda: (v := page()) and (v['error'] or
                       v['frames'] >= painted['frames'] + 10) and v,
                       'Rendering stopped after the first post-reset phase')
        validate_page(current, initial, phase, viewport, painted['frames'] + 10)
        assert current['clicks'] == 1, 'Unexpected input during the reset sequence'
        # A phase's first readback is insufficient: drain later asynchronous
        # draws too, inside a new RAF before WebGL's drawing buffer is cleared.
        assert evaluate('window.kernelResetWitness()') is True
        witnessed_after = current['frames']
        current = wait(lambda: (v := page()) and (v['error'] or
                       v['witnesses'] == phase and v['witnessFrame'] > witnessed_after) and v,
                       'No fresh GPU readback after continued drawing')
        validate_page(current, initial, phase, viewport, witnessed_after + 1)
        assert current['witnessFrame'] <= current['frames'], 'GPU witness refers to a future frame'
        after_mapping = scope('scoped')
        same_processes(mapping, after_mapping)
        after_record = wait(lambda: observe_renderer(shell, work, session, owner, after_mapping, 'gpu'),
                            'Lost actual native renderer observation')
        assert all(after_record[k] == record[k] for k in ('session', 'generation', 'browser_pid',
                   'browser_birth', 'supervisor_pid', 'supervisor_birth', 'presentation_epoch'))
        guard.verify_active(session, 'native')
        assert guard.journal() == native_owner
        result['rounds'][-1].update(verified=True, page=current, renderer=after_record,
                                    scope=after_mapping, pixels=pixels(phase))
        previous = current
    controls.tap(*geometry.fixture_write())
    final = wait(lambda: (v := page()) and v['clicks'] == 2 and (v['error'] or
                 v['frames'] >= previous['frames'] + 10) and v, 'No live post-reset input/rendering')
    validate_page(final, initial, 3, viewport, previous['frames'] + 10)
    assert evaluate('window.kernelResetWitness()') is True
    final_anchor = final['frames']
    final = wait(lambda: (v := page()) and (v['error'] or v['witnesses'] == 4 and
                 v['witnessFrame'] > final_anchor) and v, 'No final GPU readback after trusted input')
    validate_page(final, initial, 3, viewport, final_anchor + 1)
    assert final['witnessFrame'] <= final['frames']
    controls.open('appearance'); capture('kernel-reset-settings'); controls.close()
    assert shell('cat ' + shlex.quote(work + '/input-enabled')) == '1'
    assert shell('cat ' + shlex.quote(work + '/gpu-profile')) == 'gpu'
    guard.verify_active(session, 'native')
    assert guard.journal() == native_owner
    result.update(final=final, native_owner_identity={k: native_owner[k] for k in
                  ('boot', 'session', 'generation', 'pid', 'birth')}, native_owner_preserved=True, verified=True)
