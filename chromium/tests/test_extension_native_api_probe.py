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
"""Host-only oracle negatives and JS parsing. No browser/API emulation or live acceptance."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import Mock, patch

import extension_native_api_probe as probe
import extension_runtime_trial as oracle
import extension_headless_device_trial as actor

RUN = 'a' * 32
NONCE = 'b' * 32
PAGE = 'http://127.0.0.1:49231/__pen_extensions__/page/' + NONCE + '?run=' + RUN + '&nonce=' + NONCE + '&marker=' + RUN
ID = 'lnlpffbmncmjcgjlabomammahcejddhg'
BODY = (oracle.FIXTURES / 'site/page.js').read_text()
# Retain the old untracked-fixture reference; it is not the worker imported
# at a8fc051. Do not rewrite that historical digest or mutate fixture bytes.
PRE_IMPORT_WORKER_SHA256 = 'be9e88a1d351faca804b56cbec06ba36461e2ff3e71df7098e97554e548d1db8'


def config():
    return dict(run=RUN, slot='__penNativeAPI_' + RUN, attribute='data-pen-native-api-' + RUN,
        extensionId=ID, pageURL=PAGE, resourceURL=probe.resource_url(PAGE), badge='aaaa', ruleId=12233)


def setup():
    return dict(identity=dict(id=ID, url='chrome-extension://' + ID + '/background.js', serviceWorker=True),
        resourceURL='chrome-extension://' + ID + '/background.js',
        tab=dict(id=1, windowId=2, url=PAGE, incognito=False), window=dict(id=2, containsTab=True),
        action=dict(title=probe.TITLE, before='', badge='aaaa'),
        injection=[dict(frameId=0, documentId='native-document', result=dict(url=PAGE,
            extensionId=ID, marker=RUN, mainCanaryAbsent=True))])


def dnr():
    rule = probe.expected_rule(config())
    return dict(baseline=[], rule=rule, added=[rule], after=[],
        control=dict(ok=True, status=200, body=BODY), unblocked=dict(ok=True, status=200, body=BODY),
        blocked=dict(ok=False, errorName='TypeError', error='Failed to fetch'))


def network():
    result = []
    for blocked in (False, True, False):
        row = dict(request=dict(method='GET', url=config()['resourceURL']), initiator=dict(type='script'))
        if blocked:
            row['failure'] = dict(errorText='net::ERR_BLOCKED_BY_CLIENT', blockedReason='other', canceled=False)
        else:
            row['response'] = dict(response=dict(status=200, url=config()['resourceURL'],
                remoteIPAddress='127.0.0.1', fromDiskCache=False, fromServiceWorker=False))
        result.append(row)
    return result


class NativeAPIOracleTests(unittest.TestCase):
    def test_positive_oracle_shapes_are_not_hardware_acceptance(self):
        probe.validate_setup(setup(), config(), dict(url=PAGE, marker=RUN, globalAbsent=True))
        probe.validate_dnr(dnr(), network(), config(), BODY)
        probe.validate_cleanup(dict(run=RUN, ruleRestored=True, badgeRestored=True, markerRemoved=True, errors=[]), config())

    def test_wrong_worker_world_tab_or_window_fails(self):
        for mutate in (
            lambda value: value['identity'].update(serviceWorker=False),
            lambda value: value['identity'].update(id='a' * 32),
            lambda value: value['tab'].update(url='http://user.invalid/'),
            lambda value: value['tab'].update(id=True),
            lambda value: value['window'].update(id=3),
            lambda value: value['window'].update(containsTab=False),
            lambda value: value['injection'][0].update(frameId=3),
            lambda value: value['injection'][0]['result'].update(mainCanaryAbsent=False),
            lambda value: value['injection'][0]['result'].update(extensionId='a' * 32),
            lambda value: value['action'].update(title='fake'),
            lambda value: value['action'].update(badge='wrong'),
        ):
            value = setup()
            mutate(value)
            with self.assertRaises(ValueError):
                probe.validate_setup(value, config(), dict(url=PAGE, marker=RUN, globalAbsent=True))

    def test_missing_dom_marker_or_main_world_global_leak_fails(self):
        for value in (dict(url=PAGE, marker=None, globalAbsent=True),
                      dict(url=PAGE, marker=RUN, globalAbsent=False)):
            with self.assertRaises(ValueError):
                probe.validate_setup(setup(), config(), value)

    def test_network_outage_generic_exception_and_inspector_blocking_are_not_dnr(self):
        for failure in (dict(errorText='net::ERR_FAILED'),
                        dict(errorText='net::ERR_CONNECTION_REFUSED'),
                        dict(errorText='net::ERR_BLOCKED_BY_CLIENT', blockedReason='inspector'),
                        dict(errorText='net::ERR_BLOCKED_BY_CLIENT', canceled=True), {}):
            rows = network()
            rows[1]['failure'] = failure
            with self.assertRaises(ValueError):
                probe.validate_dnr(dnr(), rows, config(), BODY)

    def test_cache_service_worker_missing_loopback_and_wrong_body_cannot_supply_controls(self):
        for index in (0, 2):
            for field, value in (('fromDiskCache', True), ('fromServiceWorker', True),
                                 ('fromPrefetchCache', True), ('remoteIPAddress', '192.168.1.2'),
                                 ('status', 503), ('url', 'http://foreign.invalid/')):
                rows = network()
                rows[index]['response']['response'][field] = value
                with self.assertRaises(ValueError):
                    probe.validate_dnr(dnr(), rows, config(), BODY)
            rows = network()
            rows[index]['cache'] = {}
            with self.assertRaises(ValueError):
                probe.validate_dnr(dnr(), rows, config(), BODY)
            value = dnr()
            value['control' if index == 0 else 'unblocked']['body'] = 'not the fixed fixture'
            with self.assertRaises(ValueError):
                probe.validate_dnr(value, network(), config(), BODY)

    def test_missing_readback_wrong_rule_and_unrestored_rules_fail(self):
        for field, value in (('baseline', [dict(id=4)]), ('after', [dict(id=12233)]),
                             ('added', []), ('rule', dict(id=123)),
                             ('error', 'native error'), ('cleanupError', 'still present')):
            observation = dnr()
            observation[field] = value
            with self.assertRaises(ValueError):
                probe.validate_dnr(observation, network(), config(), BODY)

    def test_blocked_response_duplicate_or_missing_request_cannot_pass(self):
        rows = network()
        rows[1]['response'] = copy.deepcopy(rows[0]['response'])
        for value in (rows, network()[:2], network() + network()[:1]):
            with self.assertRaises(ValueError):
                probe.validate_dnr(dnr(), value, config(), BODY)

    def test_partial_cleanup_cannot_pass(self):
        expected = dict(run=RUN, ruleRestored=True, badgeRestored=True, markerRemoved=True, errors=[])
        for field in ('ruleRestored', 'badgeRestored', 'markerRemoved'):
            with self.assertRaises(ValueError):
                probe.validate_cleanup(dict(expected, **{field: False}), config())
        with self.assertRaises(ValueError):
            probe.validate_cleanup(dict(expected, errors=['marker ownership changed']), config())

    def test_page_origin_and_rule_are_exactly_scoped(self):
        self.assertEqual('http://127.0.0.1:49231/__pen_extensions__/page.js', config()['resourceURL'])
        self.assertEqual('|' + config()['resourceURL'] + '|', probe.expected_rule(config())['condition']['urlFilter'])
        self.assertEqual(['xmlhttprequest'], probe.expected_rule(config())['condition']['resourceTypes'])
        for invalid in (PAGE.replace('127.0.0.1', '192.168.1.2'), PAGE.replace('http:', 'https:'),
                        PAGE + '&nonce=' + NONCE, PAGE + '#fragment', PAGE.replace(NONCE, 'wrong'),
                        PAGE.replace('127.0.0.1:', 'user:secret@127.0.0.1:')):
            with self.assertRaises(ValueError):
                probe.resource_url(invalid)

    def test_budget_pending_does_not_invoke_any_native_api(self):
        cdp = Mock()
        report = {}
        self.assertFalse(probe.probe_native_extended_apis(dict(cdp=cdp), Mock(), time.monotonic() + 1, report))
        self.assertEqual('pending_budget', report['status'])
        self.assertFalse(report['accepted'])
        self.assertFalse(report['live_hardware_accepted'])
        self.assertFalse(report['dnr_static_matrix_accepted'])
        self.assertEqual([], cdp.mock_calls)

    def test_actor_does_not_report_pass_when_additional_probe_is_pending(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            def operate(args, report, payload):
                report.update(single_context_runtime_observed=True, cleanup_complete=True,
                              native_extended_apis=dict(status='pending_budget', accepted=False))
            with patch.object(actor, 'admit', return_value=dict(evidence={})), \
                 patch.object(actor, 'operate', side_effect=operate), patch.object(actor, 'Device') as device:
                result = actor.main(['--serial', 'MEA2300009007113', '--archive', str(root / 'current.amr'),
                    '--receipt', str(root / 'receipt.json'), '--output', str(root / 'result.json'),
                    '--http-device-port', '49231', '--cdp-device-port', '49232', '--cdp-host-port', '49233',
                    '--http-transport', 'reverse', '--ack-no-sandbox'])
            self.assertEqual(1, result)
            self.assertEqual('pending_extended_apis', json.loads((root / 'result.json').read_text())['status'])
            device.assert_not_called()


class FixtureAndCaptureTests(unittest.TestCase):
    def test_imported_key_content_worker_and_host_origins_remain_fixed(self):
        self.assertEqual(ID, oracle.fixture_id())
        expected = {
            'mv3-runtime/background.js': 'f60b8b137ae127580c4eb3328fd5be5281b5fb14bd1a47523c25a9288557642a',
            'mv3-runtime/content.js': '7f29b0aa5ee3372c60d7052ef72cdcff20cd501447b3bf530f824796d080b56f',
            'site/page.js': '115d79fb73be73fd89d2777b0701d0f9fe7b0e162d97154f8f5b5ab103d5db28',
        }
        for name, digest in expected.items():
            self.assertEqual(digest, hashlib.sha256((oracle.FIXTURES / name).read_bytes()).hexdigest())
        manifest = oracle.strict_json((oracle.FIXTURES / 'mv3-runtime/manifest.json').read_text())
        self.assertEqual(['storage', 'tabs', 'scripting', 'declarativeNetRequest'], manifest['permissions'])
        self.assertEqual(['alarms'], manifest['optional_permissions'])
        self.assertEqual(['http://127.0.0.1/*', 'http://localhost/*'], manifest['host_permissions'])
        self.assertEqual(dict(default_title=probe.TITLE), manifest['action'])
        self.assertNotIn('externally_connectable', manifest)
        self.assertNotIn('web_accessible_resources', manifest)

    def test_real_js_is_syntax_checked_not_executed_with_fake_bindings(self):
        subprocess.run(['node', '--check', str(probe.SCRIPT)], check=True, timeout=3)
        source = probe.SCRIPT.read_text()
        for forbidden in ('chrome =', 'chrome.tabs.create', 'chrome.action.openPopup',
                          'chrome.permissions.request', 'world: \'MAIN\''):
            self.assertNotIn(forbidden, source)
        self.assertIn("world: 'ISOLATED'", source)
        self.assertIn('finally', source)

    def test_capture_preserves_raw_messages_and_observes_failures_without_interception(self):
        events = [dict(method='Network.loadingFailed', sessionId='worker',
                       params=dict(requestId='1', errorText='net::ERR_BLOCKED_BY_CLIENT')),
                  dict(id=7, result={})]
        raw = [json.dumps(value) for value in events]
        socket = Mock()
        socket.recv.side_effect = raw
        capture = probe.EventSocket(socket)
        self.assertEqual(raw[0], capture.recv())
        self.assertEqual(raw[1], capture.recv())
        self.assertEqual(events[:1], capture.events)
        capture.send('unchanged')
        socket.send.assert_called_once_with('unchanged')
        capture.events = [None] * 1024
        socket.recv.side_effect = [raw[0]]
        with self.assertRaisesRegex(ValueError, 'capture limit'):
            capture.recv()

    def test_network_capture_rejects_redirects_and_duplicate_request_ids(self):
        request = dict(method='Network.requestWillBeSent', sessionId='worker', params=dict(
            requestId='1', request=dict(url=config()['resourceURL'], method='GET'), initiator=dict(type='script')))
        with self.assertRaises(ValueError):
            probe.request_rows([request, request], 'worker', config()['resourceURL'])
        redirected = copy.deepcopy(request)
        redirected['params']['redirectResponse'] = dict(status=302)
        with self.assertRaises(ValueError):
            probe.request_rows([redirected], 'worker', config()['resourceURL'])
        self.assertEqual([], probe.request_rows([request], 'other-context', config()['resourceURL']))


if __name__ == '__main__':
    unittest.main()
