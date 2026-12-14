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
"""Opt-in native DNR trial on an explicitly supplied disposable Pen Browser tab.

Preload fixtures/extensions/mv3-network using the trusted native owner. This
runner never launches a browser, installs an extension, runs adb, intercepts
requests with DevTools, or changes Halley's MV3 fixture/harness. A diagnostic
worker connection invokes real DNR APIs; ordinary website JS performs probes.
Run test_extension_network_trial.py for host-only checks (not runtime acceptance).
"""

import argparse
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import secrets
import threading
import time
from urllib.parse import parse_qs, urlencode, urlsplit, urlunsplit

from cdp_client import Client, get_json

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).with_name('fixtures') / 'extensions'
EXTENSION = FIXTURES / 'mv3-network'
SITE = FIXTURES / 'network-site'
PREFIX = '/__pen_extension_network__/'
SESSION_RULE = 910001
STATIC_RULESET = 'network_static'
KINDS = ('control', 'static-block', 'session-block')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def compact(value):
    return json.dumps(value, separators=(',', ':'), ensure_ascii=True)


def fixture_id():
    manifest = json.loads((EXTENSION / 'manifest.json').read_text())
    digest = hashlib.sha256(base64.b64decode(manifest['key'], validate=True)).hexdigest()[:32]
    return ''.join(chr(ord('a') + int(char, 16)) for char in digest)


def loopback_origin(value):
    parsed = urlsplit(value)
    require(parsed.scheme == 'http' and parsed.hostname in ('127.0.0.1', 'localhost')
            and not parsed.username and not parsed.password and parsed.path in ('', '/')
            and not parsed.query and not parsed.fragment, 'Explicit HTTP loopback origin required')
    require(parsed.port is None or 1 <= parsed.port <= 65535, 'Invalid loopback port')
    return value.rstrip('/')


class Ledger:
    def __init__(self):
        self.run = secrets.token_hex(16)
        self.lock = threading.Lock()
        self.phases = {}

    def issue(self, origin):
        nonce = secrets.token_hex(16)
        with self.lock:
            require(len(self.phases) < 8, 'Phase bound exceeded')
            self.phases[nonce] = {kind: dict(url=origin + PREFIX + kind + '/' +
                self.run + '/' + nonce, body=secrets.token_hex(32), hits=0) for kind in KINDS}
        return nonce

    def receipt(self, path):
        match = re.fullmatch(re.escape(PREFIX) + r'(control|static-block|session-block)/'
                             + self.run + r'/([a-f0-9]{32})', path)
        with self.lock:
            if not match or match[2] not in self.phases:
                return None
            entry = self.phases[match[2]][match[1]]
            entry['hits'] += 1
            return entry['body']

    def snapshot(self, nonce):
        with self.lock:
            return {key: dict(row) for key, row in self.phases[nonce].items()}


def server_for(ledger, port):
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(3)

        def log_message(self, *_args):
            pass

        def send(self, status, body, mime):
            raw = body if isinstance(body, bytes) else body.encode()
            self.send_response(status)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(raw)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy',
                             "script-src 'self'; worker-src 'none'; object-src 'none'")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            parsed = urlsplit(self.path)
            if parsed.path == PREFIX + 'page.js' and not parsed.query:
                self.send(200, (SITE / 'page.js').read_bytes(), 'text/javascript')
                return
            if parsed.path == PREFIX + 'page':
                query = parse_qs(parsed.query)
                if (set(query) == {'run', 'nonce', 'extension'} and
                        query['run'] == [ledger.run] and
                        query['extension'] == [fixture_id()] and
                        len(query['nonce']) == 1 and query['nonce'][0] in ledger.phases):
                    self.send(200, (SITE / 'page.html').read_bytes(), 'text/html')
                    return
            body = None if parsed.query else ledger.receipt(parsed.path)
            self.send(200 if body is not None else 404,
                      body if body is not None else 'not found', 'text/plain')

    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    server.daemon_threads = True
    return server


class NetworkCDP(Client):
    """Real diagnostic transport; no Fetch interception or request mocks."""
    def __init__(self, endpoint, target, timeout):
        remote = urlsplit(target['webSocketDebuggerUrl'])
        local = urlsplit(endpoint)
        require(remote.scheme == 'ws' and remote.path.startswith('/devtools/'),
                'Unexpected diagnostic target websocket')
        super().__init__(urlunsplit(('ws', local.netloc, remote.path, remote.query, '')))
        self.timeout = timeout
        self.network = {}
        try:
            self.call('Runtime.enable')
        except Exception:
            self.socket.close()
            raise

    def call(self, method, params=None):
        self.sequence += 1
        sequence = self.sequence
        self.socket.send(compact(dict(id=sequence, method=method, params=params or {})))
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            self.socket.settimeout(max(.05, deadline - time.monotonic()))
            reply = json.loads(self.socket.recv())
            if reply.get('id') == sequence:
                require('error' not in reply, method + ': ' + str(reply.get('error')))
                return reply.get('result', {})
            name, value = reply.get('method', ''), reply.get('params', {})
            if name == 'Network.requestWillBeSent':
                require(len(self.network) < 512, 'Network evidence bound exceeded')
                self.network[value['requestId']] = dict(url=value['request']['url'],
                    type=value.get('type'), method=value['request']['method'])
            elif name in ('Network.loadingFailed', 'Network.responseReceived'):
                row = self.network.get(value.get('requestId'))
                if row is not None:
                    row['failure' if name.endswith('loadingFailed') else 'response'] = value
        raise TimeoutError(method)

    def evaluate(self, expression):
        result = self.call('Runtime.evaluate', dict(expression=expression,
            returnByValue=True, awaitPromise=True))
        require('exceptionDetails' not in result, 'Diagnostic expression raised: ' + str(result))
        require('value' in result.get('result', {}), 'Diagnostic expression did not return JSON')
        return result['result']['value']


def wait_for(label, predicate, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = predicate()
        if result:
            return result
        time.sleep(.1)
    raise TimeoutError(label)


def check_phase(observation, receipts, network, static_blocked, session_blocked):
    require(observation.get('complete') is True, 'Website probe did not complete')
    namespaces = observation.get('namespaces', {})
    require(set(namespaces) == {'runtime', 'storage', 'scripting', 'management',
                               'declarativeNetRequest'} and
            all(value == 'undefined' for value in namespaces.values()),
            'Website gained a privileged extension namespace')
    for kind in KINDS:
        expected = receipts[kind]
        result = observation['requests'][kind]
        require(result['url'] == expected['url'], 'Probe URL mismatch')
        rows = [row for row in network.values() if row['url'] == expected['url']]
        require(len(rows) == 1 and rows[0]['method'] == 'GET', 'Ambiguous/missing native request evidence')
        row = rows[0]
        blocked = {'control': False, 'static-block': static_blocked,
                   'session-block': session_blocked}[kind]
        if blocked:
            require(result.get('error') == 'TypeError' and not result['ok']
                    and expected['hits'] == 0 and 'response' not in row,
                    'Blocked request reached the server or produced a response')
            failure = row.get('failure', {})
            require(failure.get('errorText') == 'net::ERR_BLOCKED_BY_CLIENT' and
                    failure.get('blockedReason') != 'inspector',
                    'Failure is not native client blocking (or used DevTools interception)')
        else:
            response = row.get('response', {}).get('response', {})
            require(result.get('ok') is True and result.get('status') == 200 and
                    result.get('body') == expected['body'] and expected['hits'] == 1 and
                    response.get('status') == 200 and not response.get('fromServiceWorker')
                    and not response.get('fromDiskCache') and 'failure' not in row,
                    'Control/unblocked request lacks independent server/network proof')
    private = observation['requests']['private']
    require(private.get('error') == 'TypeError' and not private['ok'],
            'Website fetched a non-web-accessible extension resource')
    private_rows = [row for row in network.values() if row['url'] == private['url']]
    require(not any('response' in row for row in private_rows),
            'Unauthorized resource unexpectedly returned a response')
    require(any(row.get('type') == 'Document' and 'failure' in row for row in private_rows),
            'No independent failed privileged iframe navigation evidence')


def worker_api(worker, expression):
    return worker.evaluate('(async()=>{' + expression + '})()')


def run(args, report):
    endpoint = loopback_origin(args.cdp)
    browser_origin = loopback_origin(args.browser_origin) if args.browser_origin else None
    ledger = Ledger()
    server = server_for(ledger, args.port)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = browser_origin if browser_origin else (
        'http://127.0.0.1:' + str(server.server_port))
    page = worker = None
    session_changed = static_changed = False
    baseline_enabled = baseline_session = None
    extension_origin = 'chrome-extension://' + fixture_id()
    private_url = extension_origin + '/private.html'
    try:
        targets = get_json(endpoint + '/json/list')
        candidates = [item for item in targets if item.get('id') == args.page
                      and item.get('type') == 'page']
        require(len(candidates) == 1, 'Explicit disposable page target not found')
        report['page_target'] = args.page
        page = NetworkCDP(endpoint, candidates[0], args.timeout)
        page.call('Page.enable')
        page.call('Network.enable')
        page.call('Network.setCacheDisabled', dict(cacheDisabled=True))
        page.call('Network.setBypassServiceWorker', dict(bypass=True))
        page.call('Page.navigate', dict(url=private_url))

        def find_worker():
            items = [item for item in get_json(endpoint + '/json/list')
                     if item.get('type') == 'service_worker' and
                     item.get('url') == extension_origin + '/background.js']
            require(len(items) <= 1, 'Ambiguous fixture worker; use isolated disposable diagnostics')
            return items[0] if items else None

        target = wait_for('Fixture native service worker absent', find_worker, args.timeout)
        worker = NetworkCDP(endpoint, target, args.timeout)
        report['worker_identity'] = worker.evaluate('({url:location.href,id:chrome.runtime.id,'
            'name:chrome.runtime.getManifest().name,nativeWorker:self instanceof ServiceWorkerGlobalScope})')
        require(report['worker_identity'] == dict(url=extension_origin + '/background.js',
            id=fixture_id(), name='Pen Native Network Acceptance', nativeWorker=True),
            'Diagnostic target is not the fixture native extension worker')
        require(worker_api(worker, 'const r=await fetch(chrome.runtime.getURL("private.html"));'
            'return r.ok&&(await r.text()).includes("Private fixture resource");'),
            'Private resource positive control failed in actual extension context')
        baseline_enabled = worker_api(worker, 'return await chrome.declarativeNetRequest.getEnabledRulesets();')
        baseline_session = worker_api(worker, 'return await chrome.declarativeNetRequest.getSessionRules();')
        require(baseline_enabled == [STATIC_RULESET] and baseline_session == [],
                'Fixture must start with static rules enabled and no session rules; refusing to overwrite state')
        report['baseline'] = dict(enabled=baseline_enabled, session=baseline_session)
        # A nonempty removal of our absent reserved ID is a native no-op, but
        # goes through RulesMonitorService's initial-load API queue. Empty
        # updates return synchronously and cannot serve as this barrier.
        worker_api(worker, 'await chrome.declarativeNetRequest.updateSessionRules(' +
                   compact(dict(removeRuleIds=[SESSION_RULE])) + ');return true;')

        for label, static_blocked, session_blocked in (
                ('static_only', True, False), ('static_and_session', True, True),
                ('both_removed', False, False)):
            if label == 'static_and_session':
                session_changed = True
                rule = dict(id=SESSION_RULE, priority=1, action=dict(type='block'), condition=dict(
                    urlFilter='|' + origin + PREFIX + 'session-block/' + ledger.run + '/',
                    resourceTypes=['xmlhttprequest']))
                worker_api(worker, 'await chrome.declarativeNetRequest.updateSessionRules(' +
                           compact(dict(addRules=[rule])) + ');return true;')
                require(worker_api(worker, 'return await chrome.declarativeNetRequest.getSessionRules();')
                        == [rule], 'Native session rule readback mismatch')
            elif label == 'both_removed':
                worker_api(worker, 'await chrome.declarativeNetRequest.updateSessionRules(' +
                           compact(dict(removeRuleIds=[SESSION_RULE])) + ');return true;')
                static_changed = True
                worker_api(worker, 'await chrome.declarativeNetRequest.updateEnabledRulesets(' +
                           compact(dict(disableRulesetIds=[STATIC_RULESET])) + ');return true;')
                require(worker_api(worker, 'return await chrome.declarativeNetRequest.getEnabledRulesets();')
                        == [], 'Static ruleset did not disable')
            nonce = ledger.issue(origin)
            url = origin + PREFIX + 'page?' + urlencode(dict(run=ledger.run, nonce=nonce,
                                                            extension=fixture_id()))
            page.network.clear()
            page.call('Page.navigate', dict(url=url))

            def observed():
                value = page.evaluate('globalThis.__penNetworkProbe??null')
                if not value or value.get('url') != url or not value.get('complete'):
                    return None
                private_rows = [row for row in page.network.values() if row['url'] == private_url]
                return value if any(row.get('type') == 'Document' and 'failure' in row
                                    for row in private_rows) else None

            observation = wait_for('Website/network probes incomplete', observed, args.timeout)
            receipts = ledger.snapshot(nonce)
            phase = dict(label=label, website=observation, receipts=receipts,
                         network=dict(page.network))
            report['phases'].append(phase)
            check_phase(observation, receipts, page.network, static_blocked, session_blocked)
            frames = page.call('Page.getFrameTree')['frameTree']

            def frame_origins(tree):
                return [tree['frame'].get('securityOrigin')] + [origin for child in
                    tree.get('childFrames', []) for origin in frame_origins(child)]

            require(extension_origin not in frame_origins(frames),
                    'Website iframe committed a privileged extension origin')
            phase['frame_origins'] = frame_origins(frames)
        report.update(status='passed', actual_runtime_accepted=True)
    finally:
        cleanup = report['cleanup']
        if worker is not None:
            try:
                if session_changed:
                    worker_api(worker, 'await chrome.declarativeNetRequest.updateSessionRules(' +
                               compact(dict(removeRuleIds=[SESSION_RULE])) + ');return true;')
                if static_changed:
                    worker_api(worker, 'await chrome.declarativeNetRequest.updateEnabledRulesets(' +
                               compact(dict(enableRulesetIds=[STATIC_RULESET])) + ');return true;')
                if baseline_enabled is not None and baseline_session is not None:
                    require(worker_api(worker, 'return await chrome.declarativeNetRequest.getSessionRules();')
                            == baseline_session, 'Session rules not restored')
                    require(worker_api(worker, 'return await chrome.declarativeNetRequest.getEnabledRulesets();')
                            == baseline_enabled, 'Static rules not restored')
                cleanup['rules_restored'] = True
            except Exception as error:
                cleanup['rules_restored'] = False
                cleanup['rules_error'] = str(error)
        if page is not None:
            try:
                page.call('Page.navigate', dict(url='about:blank'))
                page.call('Network.setCacheDisabled', dict(cacheDisabled=False))
                page.call('Network.setBypassServiceWorker', dict(bypass=False))
                cleanup['page_cleared'] = True
            except Exception as error:
                cleanup['page_cleared'] = False
                cleanup['page_error'] = str(error)
        for connection in (worker, page):
            if connection is not None:
                try:
                    connection.close()
                except Exception as error:
                    cleanup['connection_error'] = str(error)
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
        if (not cleanup.get('rules_restored') or not cleanup.get('page_cleared') or
                'connection_error' in cleanup):
            report.update(status='failed_cleanup', actual_runtime_accepted=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cdp', required=True, help='Explicit loopback diagnostic HTTP origin')
    parser.add_argument('--page', required=True, help='Disposable ordinary page target ID')
    parser.add_argument('--port', type=int, default=0)
    parser.add_argument('--browser-origin', help='Loopback origin as reached by browser; forwarding is caller-owned')
    parser.add_argument('--timeout', type=float, default=20)
    parser.add_argument('--output', type=Path, required=True, help='New absolute evidence path outside source tree')
    args = parser.parse_args()
    require(1 <= args.timeout <= 60 and 0 <= args.port <= 65535, 'Invalid trial bounds')
    require(args.output.is_absolute() and not args.output.resolve().is_relative_to(ROOT),
            'Evidence must be outside the repository')
    files = [Path(__file__), Path(__file__).with_name('cdp_client.py'),
             *sorted(EXTENSION.iterdir()), *sorted(SITE.iterdir())]
    report = dict(kind='pen_native_extension_network_trial_v1', status='failed',
        actual_runtime_accepted=False, phases=[], cleanup={}, fixture_id=fixture_id(),
        source_inputs={str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                       for path in files if path.is_file()}, limitations=[
            'Requires a trusted-owner-preloaded fixture and disposable native BrowserContext/tab.',
            'Tests static/session DNR block/removal and website privilege boundaries only.',
            'Does not qualify dynamic-rule persistence, headers, redirects, WebRequest listeners/auth, sockets, or Guest isolation.',
            'An attached diagnostic worker remains awake; no restart/eviction claim.',
            'Source/binary provenance and device launch acceptance require separate evidence.'])
    with args.output.open('x') as output:
        try:
            run(args, report)
        except Exception as error:
            report.update(status='failed', actual_runtime_accepted=False, error=str(error))
        output.write(json.dumps(report, indent=2, sort_keys=True) + '\n')
    print(compact(dict(status=report['status'], actual_runtime_accepted=report['actual_runtime_accepted'],
                       evidence=str(args.output))))
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
