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
"""Additional single-worker native API observations, not live acceptance tests.

Called only after the actor's unchanged two-phase challenge/bodyproof and its
core management/permissions/sync probe. No new tabs, installation, UI gesture,
DevTools blocking/interception, or replacement chrome bindings. DNR scope is
one temporary session rule and one owned loopback resource, never static/matrix.
"""
import hashlib
import json
from pathlib import Path
import re
import secrets
import time
from urllib.parse import parse_qs, urlsplit, urlunsplit

import extension_runtime_trial as oracle

SCRIPT = Path(__file__).with_suffix('.js')
TITLE = 'Pen MV3 Runtime Acceptance'


class EventSocket:
    """Observe real CDP messages without changing the existing client's pump."""
    methods = frozenset(('Network.requestWillBeSent', 'Network.responseReceived',
                         'Network.loadingFailed', 'Network.requestServedFromCache'))

    def __init__(self, socket):
        self.socket = socket
        self.events = []
        self.bytes = 0

    def __getattr__(self, name):
        return getattr(self.socket, name)

    def recv(self):
        raw = self.socket.recv()
        event = json.loads(raw)
        if event.get('method') in self.methods:
            self.bytes += len(raw.encode() if isinstance(raw, str) else raw)
            oracle.require(len(self.events) < 1024 and self.bytes <= 2 * 1024**2,
                           'Additional native API event capture limit')
            self.events.append(event)
        return raw


def resource_url(page_url):
    parsed = urlsplit(page_url)
    match = re.fullmatch(re.escape(oracle.PREFIX) + r'page/([a-f0-9]{32})', parsed.path)
    query = parse_qs(parsed.query, keep_blank_values=True)
    oracle.require(parsed.scheme == 'http' and parsed.hostname in ('127.0.0.1', 'localhost') and
        parsed.port is not None and 1024 <= parsed.port <= 65535 and
        parsed.netloc == parsed.hostname + ':' + str(parsed.port) and not parsed.fragment and match and
        set(query) == {'run', 'nonce', 'marker'} and
        all(len(value) == 1 and re.fullmatch('[a-f0-9]{32}', value[0]) for value in query.values()) and
        query['nonce'] == [match[1]], 'Exact controlled core page URL required')
    return urlunsplit((parsed.scheme, parsed.netloc, oracle.PREFIX + 'page.js', '', ''))


def expected_rule(config):
    return dict(id=config['ruleId'], priority=1, action=dict(type='block'), condition=dict(
        urlFilter='|' + config['resourceURL'] + '|', resourceTypes=['xmlhttprequest']))


def validate_setup(value, config, main):
    extension_id = config['extensionId']
    oracle.require(isinstance(value, dict) and value.get('identity') == dict(id=extension_id,
        url='chrome-extension://' + extension_id + '/background.js', serviceWorker=True),
        'Additional APIs did not run in the real observed worker')
    oracle.require(value.get('resourceURL') == 'chrome-extension://' + extension_id + '/background.js',
                   'Native runtime.getURL mismatch')
    tab = value.get('tab', {})
    window = value.get('window', {})
    oracle.require(type(tab.get('id')) is int and tab['id'] >= 0 and
        type(tab.get('windowId')) is int and tab['windowId'] >= 0 and
        tab.get('url') == config['pageURL'] and type(tab.get('incognito')) is bool and
        type(window.get('id')) is int and window['id'] == tab['windowId'] and window.get('containsTab') is True,
        'Native tabs query/get/windows.getCurrent disagree with the controlled tab')
    action = value.get('action', {})
    oracle.require(action.get('title') == TITLE and type(action.get('before')) is str and
                   action.get('badge') == config['badge'], 'Native action title/badge mismatch')
    injection = value.get('injection')
    oracle.require(isinstance(injection, list) and len(injection) == 1 and
        type(injection[0].get('frameId')) is int and injection[0]['frameId'] == 0 and
        injection[0].get('result') == dict(url=config['pageURL'], extensionId=extension_id,
            marker=config['run'], mainCanaryAbsent=True), 'Scripting did not execute in the controlled isolated top frame')
    oracle.require(main == dict(url=config['pageURL'], marker=config['run'], globalAbsent=True),
                   'Isolated scripting marker missing or leaked into the main world')


def request_rows(events, worker, url):
    rows = {}
    for event in events:
        if event.get('sessionId') != worker:
            continue
        params = event.get('params', {})
        request_id = params.get('requestId')
        method = event.get('method')
        if method == 'Network.requestWillBeSent' and params.get('request', {}).get('url') == url:
            oracle.require(request_id and request_id not in rows and not params.get('redirectResponse'),
                           'Duplicate/redirected native probe request')
            rows[request_id] = dict(request=params['request'], initiator=params.get('initiator', {}))
        elif request_id in rows:
            key = {'Network.responseReceived': 'response', 'Network.loadingFailed': 'failure',
                   'Network.requestServedFromCache': 'cache'}.get(method)
            if key:
                oracle.require(key not in rows[request_id], 'Duplicate native probe network event')
                rows[request_id][key] = params
    return list(rows.values())


def validate_dnr(value, rows, config, expected_body):
    oracle.require(isinstance(value, dict) and not value.get('error') and not value.get('cleanupError') and
        value.get('baseline') == [] and value.get('after') == [] and
        value.get('rule') == expected_rule(config) and value.get('added') == [expected_rule(config)],
        'Native session rule add/read/remove failed or overwrote existing rules')
    oracle.require(len(rows) == 3, 'Expected exactly three independent worker fetch observations')
    for label, row in zip(('control', 'blocked', 'unblocked'), rows):
        result = value.get(label, {})
        oracle.require(row['request'].get('method') == 'GET' and
            row['request'].get('url') == config['resourceURL'] and
            row.get('initiator', {}).get('type') == 'script', 'Wrong worker fetch attribution')
        if label == 'blocked':
            failure = row.get('failure', {})
            oracle.require(result.get('ok') is False and result.get('errorName') == 'TypeError' and
                'response' not in row and 'cache' not in row and
                failure.get('errorText') == 'net::ERR_BLOCKED_BY_CLIENT' and
                failure.get('blockedReason') != 'inspector' and not failure.get('canceled'),
                'Fetch exception is not independent native client blocking')
        else:
            response = row.get('response', {}).get('response', {})
            oracle.require(result.get('ok') is True and result.get('status') == 200 and
                result.get('body') == expected_body and response.get('status') == 200 and
                response.get('url') == config['resourceURL'] and
                response.get('remoteIPAddress') in ('127.0.0.1', '::1') and
                not response.get('fromDiskCache') and not response.get('fromServiceWorker') and
                not response.get('fromPrefetchCache') and 'cache' not in row and 'failure' not in row,
                'Control/unblocked fetch lacks uncached loopback HTTP 200 and body proof')


def validate_cleanup(value, config):
    oracle.require(value == dict(run=config['run'], ruleRestored=True, badgeRestored=True,
                                markerRemoved=True, errors=[]), 'Additional API state was not fully restored')


def probe_native_extended_apis(connection, ledger, deadline, report):
    report.update(status='pending_budget', accepted=False, live_hardware_accepted=False,
        dnr_static_matrix_accepted=False, cross_profile_isolation_accepted=False,
        cleanup_complete=True, remaining_seconds=max(0, deadline - time.monotonic()))
    if deadline - time.monotonic() < 12:
        report['reason'] = 'Less than 12s remain for additional APIs and cleanup; safety deadline unchanged'
        return False
    oracle.require(len(connection['workers']) == 1, 'Expected the already observed single real worker')
    cdp, page = connection['cdp'], connection['page_session']
    worker = next(iter(connection['workers'].values()))
    capture = connection['api_events']
    before = oracle.page_observation(cdp, page)
    page_url = before['url']
    resource = resource_url(page_url)
    nonce = parse_qs(urlsplit(page_url).query)['nonce'][0]
    oracle.assert_website(before, page_url, nonce)
    run = secrets.token_hex(16)
    config = dict(run=run, slot='__penNativeAPI_' + run, attribute='data-pen-native-api-' + run,
        extensionId=ledger.extension_id, pageURL=page_url, resourceURL=resource,
        badge=run[:4], ruleId=secrets.randbelow(1073741823) + 1)
    source = SCRIPT.read_text()
    source_hash = hashlib.sha256(source.encode()).hexdigest()
    report.update(status='running', config=config, script_sha256=source_hash,
        oracle_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        invocation='diagnostic evaluation in real worker; no replacement bindings')
    original_timeout = cdp.timeout
    work_deadline = min(deadline - 3, time.monotonic() + 8)
    initialized = False
    slot = oracle.compact(config['slot'])

    def evaluate(session, expression, cleanup=False):
        cdp.timeout = min(original_timeout, (deadline if cleanup else work_deadline) - time.monotonic())
        oracle.require(cdp.timeout > 0, 'Additional API probe deadline reached')
        return cdp.evaluate(session, expression)

    try:
        cdp.call('Network.enable', session=worker)
        cdp.call('Network.setCacheDisabled', dict(cacheDisabled=True), worker)
        cdp.call('Network.setBypassServiceWorker', dict(bypass=True), worker)
        initialized = True  # A lost diagnostic reply cannot prove setup did not run.
        evaluate(worker, '(()=>{if(Object.hasOwn(globalThis,' + slot + '))throw Error("Probe slot exists");'
            'globalThis[' + slot + ']=' + source + '(' + oracle.compact(config) + ');return true;})()')
        setup = evaluate(worker, 'globalThis[' + slot + '].setup()')
        report['setup'] = setup
        main = evaluate(page, '({url:location.href,marker:document.documentElement.getAttribute(' +
            oracle.compact(config['attribute']) + '),globalAbsent:typeof globalThis[' + slot + ']==="undefined"})')
        report['main_world'] = main
        validate_setup(setup, config, main)
        start = len(capture.events)
        dnr = evaluate(worker, 'globalThis[' + slot + '].dnr()')
        report['dnr'] = dnr
        rows = request_rows(capture.events[start:], worker, resource)
        while time.monotonic() < work_deadline and (len(rows) < 3 or not
                all('failure' in row or 'response' in row for row in rows)):
            evaluate(worker, 'location.href')
            rows = request_rows(capture.events[start:], worker, resource)
        report['network'] = rows
        validate_dnr(dnr, rows, config, (oracle.FIXTURES / 'site/page.js').read_text())
        oracle.require(hashlib.sha256(SCRIPT.read_bytes()).hexdigest() == source_hash, 'Probe script changed')
        report.update(status='observed_native_apis_single_worker', accepted=True)
    except Exception as error:
        report.update(status='failed', error=str(error))
        raise
    finally:
        try:
            if initialized:
                report['cleanup_complete'] = False
                restored = evaluate(worker, '(async()=>{const state=globalThis[' + slot + '];'
                    'if(!state)throw Error("Probe state unavailable");const result=await state.cleanup();'
                    'if(result.errors.length===0)delete globalThis[' + slot + '];return result;})()', cleanup=True)
                report['cleanup'] = restored
                validate_cleanup(restored, config)
                main_after = evaluate(page, '({marker:document.documentElement.hasAttribute(' +
                    oracle.compact(config['attribute']) + '),globalAbsent:typeof globalThis[' + slot + ']==="undefined"})', cleanup=True)
                oracle.require(main_after == dict(marker=False, globalAbsent=True), 'Marker was not removed from the page')
                after = oracle.page_observation(cdp, page)
                oracle.assert_website(after, page_url, nonce)
                report['ordinary_page_after'] = after
                report['cleanup_complete'] = True
        except Exception as error:
            report.update(status='cleanup_pending', accepted=False, cleanup_complete=False, cleanup_error=str(error))
        finally:
            cdp.timeout = original_timeout
    return report['accepted'] and report['cleanup_complete']
