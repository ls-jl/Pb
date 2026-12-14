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
"""Consent-only native UI; even an explicit Allow must not start a device."""
import re
import shlex
import time
from miniapp_rotation_trial import raw_point


def run_capture_consent_checks(endpoint, shell, inject, work, evidence, capture):
    from cdp_client import Client, get_json
    target = next(p for p in get_json(endpoint + '/json/list') if p['type'] == 'page')
    client = Client(target['webSocketDebuggerUrl'])
    result = {'checks': [], 'data_capture_accepted': False, 'verified': False}
    evidence['capture_consent'] = result

    def log():
        return shell('cat ' + shlex.quote(work + '/chromium.log'))

    def read():
        return client.call('Runtime.evaluate', {'expression': 'window.captureConsentProbe?.()',
            'returnByValue': True})['result'].get('value')

    def wait(predicate, label, seconds=8):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            value = predicate()
            if value:
                return value
            time.sleep(.1)
        raise AssertionError(label)

    def tap(x, y):
        x, y = raw_point(x, y, 960, 266, 270, (113, 378, 0, 960))
        inject(f'tap {x} {y}')

    def click(kind, child=False):
        state = read()
        rect = (state['child'] if child else state)['controls'][kind]
        left, top = (state['frame']['x'], state['frame']['y']) if child else (0, 0)
        tap(left + rect['x'] + rect['width'] / 2, 44 + top + rect['y'] + rect['height'] / 2)

    def opened(offset):
        rows = re.findall(r'Pen capture consent opened id=(\d+) audio=([01]) video=([01])', log()[offset:])
        return rows[-1] if rows else None

    def buttons(identifier):
        pattern = r'Pen capture consent layout id=' + re.escape(identifier) + r' allow=([\d,]+) deny=([\d,]+)'
        rows = wait(lambda: re.findall(pattern, log()), 'No native permission button geometry')
        return [tuple(map(int, rect.split(','))) for rect in rows[-1]]

    def choose(identifier, allow):
        x, y, width, height = buttons(identifier)[0 if allow else 1]
        assert width > 0 and height >= 36
        tap(x + width / 2, y + height / 2)

    def finished(count, child=False):
        state = read()
        rows = state['child']['requests'] if child else state['requests']
        if len(rows) == count and rows[-1]['outcome'] != 'pending':
            assert not rows[-1]['granted'], 'Consent-only probe unexpectedly started a device'
            return rows[-1]
        return None

    def admitted():
        return log().count('Pen capture preflight result allowed=1')

    try:
        state = wait(lambda: (value := read()) and value['ready'] and value.get('child') and value,
            'No initial capture fixture/iframe')
        assert state['secure'] and state['origin'] == 'http://127.0.0.1:49153'
        assert state['child']['secure'] and state['child']['origin'] == 'http://localhost:49153'
        # An eligible foreground request needs explicit native consent, not a
        # second short-lived activation token. No physical device is opened.
        first = wait(lambda: opened(0), 'Automatic foreground request did not ask for native consent')
        assert first[1:] == ('1', '0')
        assert state['requests'] == [dict(kind='audio', trusted=False, activated=False,
            outcome='pending', error='', granted=False)]
        choose(first[0], False)
        auto = wait(lambda: finished(1), 'Automatic native refusal did not finish')
        assert not auto['trusted'] and not auto['activated'] and auto['error'] == 'NotAllowedError'
        result['automatic_permission_prompt'] = dict(native_prompt=first[0], granted=False)
        assert 'Pen capture consent probe: device access remains disabled' in log()
        manual = target['url'].split('?', 1)[0] + '?manual=1'

        def fresh_manual(suffix):
            client.call('Page.navigate', {'url': manual + '&case=' + suffix})
            return wait(lambda: (value := read()) and value['ready'] and
                value.get('child') and value['requests'] == [] and value,
                'Fresh manual document/iframe did not settle')

        for allowed in (False, True):
            # A deliberate refusal lasts for its document; replacing that
            # document resets it without granting anything through DevTools.
            fresh_manual('allow' if allowed else 'deny')
            offset = len(log())
            click('audio')
            row = wait(lambda: opened(offset), 'Physical microphone click did not open native consent')
            assert row[1:] == ('1', '0')
            capture('capture-consent-mic-' + str(allowed))
            if not allowed:
                try:
                    client.call('Page.handleJavaScriptDialog', {'accept': True})
                except Exception:
                    pass
                assert read()['requests'][-1]['outcome'] == 'pending', 'JS dialog handler accepted capture permission'
            choose(row[0], allowed)
            value = wait(lambda: finished(1), 'Native microphone permission did not complete')
            assert value['trusted'] and value['activated']
            assert not allowed or admitted() == 1
            assert allowed or (value['error'] == 'NotAllowedError' and admitted() == 0)
            result['checks'].append(dict(kind='main-microphone', allow=allowed, request=value,
                native_prompt=row[0], preflight_admissions=admitted()))
        browser = Client(get_json(endpoint + '/json/version')['webSocketDebuggerUrl'])
        try:
            targets = browser.call('Target.getTargets')['targetInfos']
        finally:
            browser.close()
        frames = [p for p in targets if p['type'] == 'iframe' and
            p['url'] == 'http://localhost:49153/capture-consent.html?child=1']
        assert len(frames) == 1, 'Consent iframe must be an actual OOPIF'
        result['iframe_target'] = frames[0]['targetId']
        offset = len(log())
        click('audio', child=True)
        row = wait(lambda: opened(offset), 'OOPIF inherited another document grant')
        choose(row[0], False)
        value = wait(lambda: finished(1, child=True), 'OOPIF native refusal did not return')
        assert value['trusted'] and value['error'] == 'NotAllowedError' and admitted() == 1
        result['checks'].append(dict(kind='iframe-microphone', allow=False, native_prompt=row[0]))
        offset = len(log())
        click('video', child=True)
        row = wait(lambda: opened(offset), 'No iframe camera prompt')
        capture('capture-consent-iframe-camera')
        assert client.call('Runtime.evaluate', {'expression': 'window.removeCaptureConsentFrame()',
            'returnByValue': True})['result']['value'] is True
        wait(lambda: 'Pen capture consent completed id=' + row[0] + ' accepted=0' in log(),
            'Destroyed iframe retained permission UI')
        assert admitted() == 1
        result['checks'].append(dict(kind='iframe-destroyed', native_prompt=row[0]))
        offset = len(log())
        click('video')
        row = wait(lambda: opened(offset), 'No camera prompt for navigation cancellation')
        client.call('Page.navigate', {'url': manual + '&case=navigated'})
        wait(lambda: 'Pen capture consent completed id=' + row[0] + ' accepted=0' in log(),
            'Navigation retained permission UI')
        wait(lambda: (value := read()) and value['ready'] and value['requests'] == [] and value,
            'Navigation did not replace the document')
        assert admitted() == 1, 'A new document inherited microphone consent'
        result['checks'].append(dict(kind='navigation', native_prompt=row[0]))
        offset = len(log())
        click('audio')
        row = wait(lambda: opened(offset), 'No fresh-document microphone prompt')
        value = wait(lambda: finished(1), 'Permission timeout did not finish', seconds=34)
        assert value['error'] == 'NotAllowedError' and admitted() == 1
        result['checks'].append(dict(kind='timeout', native_prompt=row[0], request=value))
        offset = len(log())
        click('audio')
        row = wait(lambda: opened(offset), 'No final prompt to cancel via Home')
        result['pending_at_home'] = row[0]
        result['ui_checks_completed'] = True
    finally:
        client.close()


def validate_capture_consent_cleanup(result, log):
    assert result.get('ui_checks_completed') is True and result.get('data_capture_accepted') is False
    automatic = result['automatic_permission_prompt']
    assert automatic.get('granted') is False and re.fullmatch('[0-9]+', automatic['native_prompt'])
    assert re.findall(r'Pen capture consent opened id=' + re.escape(automatic['native_prompt']) +
        r' audio=([01]) video=([01])', log) == [('1', '0')]
    assert re.findall(r'Pen capture consent completed id=' + re.escape(automatic['native_prompt']) +
        r' accepted=([01])', log) == ['0']
    assert [row['kind'] for row in result['checks']] == [
        'main-microphone', 'main-microphone', 'iframe-microphone', 'iframe-destroyed', 'navigation', 'timeout']
    assert [row['allow'] for row in result['checks'][:2]] == [False, True]
    identifier = result['pending_at_home']
    assert re.findall(r'Pen capture consent completed id=' + re.escape(identifier) + r' accepted=([01])', log) == ['0']
    assert log.count('Pen capture preflight result allowed=1') == 1
    result['home_cancelled'] = True
    result['verified'] = True
