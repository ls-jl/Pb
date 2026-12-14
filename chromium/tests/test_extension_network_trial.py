#!/usr/bin/env python3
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
"""Host-only tests of the network trial's evidence oracle, not a DNR backend.

The separate extension_network_trial.py requires an actual preloaded native
browser. No fake chrome.* implementation is supplied by these tests.
"""

import copy
import json
import re
import threading
import unittest
import urllib.error
import urllib.request

import extension_network_trial as trial


def evidence(static_blocked=True, session_blocked=True):
    ledger = trial.Ledger()
    nonce = ledger.issue('http://127.0.0.1:12345')
    receipts = ledger.snapshot(nonce)
    observation = dict(complete=True, namespaces={name: 'undefined' for name in
        ('runtime', 'storage', 'scripting', 'management', 'declarativeNetRequest')}, requests={})
    network = {}
    for kind, entry in receipts.items():
        blocked = {'control': False, 'static-block': static_blocked,
                   'session-block': session_blocked}[kind]
        row = dict(url=entry['url'], method='GET', type='Fetch')
        if blocked:
            observation['requests'][kind] = dict(url=entry['url'], ok=False, error='TypeError')
            row['failure'] = dict(errorText='net::ERR_BLOCKED_BY_CLIENT')
        else:
            entry['hits'] = 1
            observation['requests'][kind] = dict(url=entry['url'], ok=True, status=200, body=entry['body'])
            row['response'] = dict(response=dict(status=200, fromDiskCache=False, fromServiceWorker=False))
        network[kind] = row
    private = 'chrome-extension://' + trial.fixture_id() + '/private.html'
    observation['requests']['private'] = dict(url=private, ok=False, error='TypeError')
    network['private-frame'] = dict(url=private, method='GET', type='Document',
                                   failure=dict(errorText='net::ERR_BLOCKED_BY_CLIENT'))
    return observation, receipts, network


class EvidenceOracleTest(unittest.TestCase):
    def test_all_three_native_trial_phase_shapes(self):
        for static, session in ((True, False), (True, True), (False, False)):
            with self.subTest(static=static, session=session):
                trial.check_phase(*evidence(static, session), static, session)

    def test_blocked_request_must_not_reach_server(self):
        observation, receipts, network = evidence()
        receipts['static-block']['hits'] = 1
        with self.assertRaisesRegex(ValueError, 'reached the server'):
            trial.check_phase(observation, receipts, network, True, True)

    def test_network_outage_is_not_dnr(self):
        observation, receipts, network = evidence()
        network['static-block']['failure']['errorText'] = 'net::ERR_CONNECTION_REFUSED'
        with self.assertRaisesRegex(ValueError, 'native client blocking'):
            trial.check_phase(observation, receipts, network, True, True)

    def test_devtools_blocking_is_not_dnr(self):
        observation, receipts, network = evidence()
        network['static-block']['failure']['blockedReason'] = 'inspector'
        with self.assertRaisesRegex(ValueError, 'DevTools interception'):
            trial.check_phase(observation, receipts, network, True, True)

    def test_missing_http_receipt_or_wrong_token_fails(self):
        for field, value in (('hits', 0), ('body', 'not-the-server-token')):
            observation, receipts, network = evidence()
            receipts['control'][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                trial.check_phase(observation, receipts, network, True, True)

    def test_cache_and_service_worker_cannot_supply_positive_control(self):
        for field in ('fromDiskCache', 'fromServiceWorker'):
            observation, receipts, network = evidence()
            network['control']['response']['response'][field] = True
            with self.subTest(field=field), self.assertRaises(ValueError):
                trial.check_phase(observation, receipts, network, True, True)

    def test_website_cannot_have_extension_namespaces(self):
        for name in evidence()[0]['namespaces']:
            observation, receipts, network = evidence()
            observation['namespaces'][name] = 'object'
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'privileged'):
                trial.check_phase(observation, receipts, network, True, True)

    def test_website_private_resource_access_fails(self):
        observation, receipts, network = evidence()
        observation['requests']['private'] = dict(url=observation['requests']['private']['url'],
                                                  ok=True, status=200, body='private')
        with self.assertRaisesRegex(ValueError, 'non-web-accessible'):
            trial.check_phase(observation, receipts, network, True, True)

    def test_iframe_requires_independent_failure(self):
        observation, receipts, network = evidence()
        del network['private-frame']
        with self.assertRaisesRegex(ValueError, 'iframe navigation evidence'):
            trial.check_phase(observation, receipts, network, True, True)

    def test_duplicate_network_records_are_rejected(self):
        observation, receipts, network = evidence()
        network['duplicate'] = copy.deepcopy(network['static-block'])
        with self.assertRaisesRegex(ValueError, 'Ambiguous'):
            trial.check_phase(observation, receipts, network, True, True)


class FixtureProtocolTest(unittest.TestCase):
    def test_manifest_uses_real_static_rules_and_no_website_bridge(self):
        manifest = json.loads((trial.EXTENSION / 'manifest.json').read_text())
        base = json.loads((trial.FIXTURES / 'mv3-runtime/manifest.json').read_text())
        self.assertNotEqual(manifest['key'], base['key'])
        self.assertRegex(trial.fixture_id(), r'^[a-p]{32}$')
        self.assertEqual(manifest['permissions'], ['declarativeNetRequest'])
        for key in ('externally_connectable', 'web_accessible_resources', 'content_scripts'):
            self.assertNotIn(key, manifest)
        resource = manifest['declarative_net_request']['rule_resources']
        self.assertEqual(resource, [dict(id=trial.STATIC_RULESET, enabled=True, path='rules.json')])
        rules = json.loads((trial.EXTENSION / resource[0]['path']).read_text())
        self.assertEqual(rules[0]['action'], dict(type='block'))
        pattern = re.compile(rules[0]['condition']['regexFilter'])
        self.assertTrue(pattern.search('http://127.0.0.1:12345' + trial.PREFIX + 'static-block/run/phase'))
        self.assertFalse(pattern.search('http://example.com' + trial.PREFIX + 'static-block/run/phase'))
        self.assertFalse(pattern.search('http://localhost:12345' + trial.PREFIX + 'control/run/phase'))

    def test_loopback_endpoint_restriction(self):
        self.assertEqual(trial.loopback_origin('http://127.0.0.1:9222/'), 'http://127.0.0.1:9222')
        for value in ('https://example.com', 'http://user@localhost:9222',
                      'http://localhost:9222/path', 'http://localhost:9222?token=secret'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                trial.loopback_origin(value)

    def test_controlled_server_never_fakes_blocking(self):
        ledger = trial.Ledger()
        server = trial.server_for(ledger, 0)
        origin = 'http://127.0.0.1:' + str(server.server_port)
        nonce = ledger.issue(origin)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            before = ledger.snapshot(nonce)
            for kind in trial.KINDS:
                with opener.open(before[kind]['url'], timeout=3) as response:
                    self.assertEqual(response.status, 200)
                    self.assertEqual(response.read().decode(), before[kind]['body'])
            self.assertTrue(all(row['hits'] == 1 for row in ledger.snapshot(nonce).values()))
            with self.assertRaises(urllib.error.HTTPError) as error:
                opener.open(origin + trial.PREFIX + 'static-block/' + 'a' * 32 + '/' + nonce, timeout=3)
            self.assertEqual(error.exception.code, 404)
            error.exception.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)


if __name__ == '__main__':
    unittest.main()
