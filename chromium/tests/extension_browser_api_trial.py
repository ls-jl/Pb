#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 设备验收步骤及结果统计，不含外部网页、脚本片段及输入数据。
# Only Pb device trial sequencing and metrics, excluding external pages, embedded snippets and input data.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Opt-in native extension API trial on explicit disposable diagnostic CDP seats.

Never starts browsers, loads extensions, installs, forwards ports or uses adb.
Preload fixtures/extensions/mv3-browser-api through the trusted native owner.
Two independent persistent Profiles are mandatory; optional Guests are explicit.
--self-test is host-only and cannot produce runtime acceptance.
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
from urllib.parse import parse_qs, urlsplit
import urllib.request

from cdp_client import get_json
from extension_runtime_trial import (CDP, compact, mappings, require, validate_endpoint,
                                     validate_matrix, validate_origin, wait_for)

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).with_name('fixtures') / 'extensions'
EXTENSION = FIXTURES / 'mv3-browser-api'
SITE = FIXTURES / 'browser-api-site'
PREFIX = '/__pen_extension_browser_api__/'
TITLE = 'Pen Native Browser API Trial'


def extension_id():
    manifest = json.loads((EXTENSION / 'manifest.json').read_text())
    digest = hashlib.sha256(base64.b64decode(manifest['key'], validate=True)).hexdigest()[:32]
    return ''.join(chr(ord('a') + int(nibble, 16)) for nibble in digest)


def fingerprint():
    paths = [Path(__file__), Path(__file__).with_name('extension_runtime_trial.py'),
             Path(__file__).with_name('cdp_client.py')]
    paths += sorted(path for folder in (EXTENSION, SITE) for path in folder.iterdir() if path.is_file())
    return {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


class Ledger:
    def __init__(self):
        self.lock = threading.Lock()
        self.nonces = set()
        self.receipts = {}

    def issue(self):
        with self.lock:
            require(len(self.nonces) < 8, 'HTTP context bound reached')
            nonce = secrets.token_hex(16)
            self.nonces.add(nonce)
            return nonce

    def serve(self, path):
        parsed = urlsplit(path)
        nonce = parsed.path.removeprefix(PREFIX + 'page/')
        query = parse_qs(parsed.query, keep_blank_values=True)
        with self.lock:
            if not parsed.path.startswith(PREFIX + 'page/') or nonce not in self.nonces or \
                    set(query) != {'stage'} or query['stage'] not in (['start'], ['create'], ['update']):
                return None
            rows = self.receipts.setdefault(path, [])
            require(len(rows) < 32, 'HTTP document receipt bound reached')
            ticket = secrets.token_hex(16)
            rows.append(ticket)
        return (SITE / 'page.html').read_bytes().replace(b'{{NONCE}}', nonce.encode()).replace(
            b'{{TICKET}}', ticket.encode())

    def observation(self, url):
        parsed = urlsplit(url)
        path = parsed.path + '?' + parsed.query
        with self.lock:
            return list(self.receipts.get(path, []))


def server_for(ledger, port):
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(3)

        def log_message(self, *_args):
            pass

        def do_GET(self):
            body = (SITE / 'page.js').read_bytes() if self.path == PREFIX + 'site.js' else ledger.serve(self.path)
            self.send_response(200 if body is not None else 404)
            self.send_header('Content-Type', 'text/javascript; charset=utf-8' if self.path == PREFIX + 'site.js'
                             else 'text/html; charset=utf-8')
            body = body if body is not None else b'Not a controlled trial document'
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            self.wfile.write(body)

    server = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    server.daemon_threads = True
    return server


def rpc(connection, op, error=False, **fields):
    # Calls the packaged fixture, never synthesizes or patches a chrome API.
    result = connection['cdp'].evaluate(connection['worker'],
        'globalThis.penBrowserApiTrial(' + compact(dict(op=op, **fields)) + ')')
    return decode_reply(result, op, error)


def decode_reply(result, op, error=False):
    require(isinstance(result, dict) and type(result.get('ok')) is bool, 'Invalid fixture response envelope')
    if error:
        require(result['ok'] is False and isinstance(result.get('error'), str) and result['error'],
                'Expected an actual rejected API call: ' + op)
        return result['error']
    require(result['ok'] is True and 'value' in result, op + ': ' + str(result.get('error')))
    return result['value']


def tabs(value, count, active=None):
    require(isinstance(value, list) and len(value) == count, 'Wrong native logical-tab count')
    ids = [row.get('id') for row in value]
    require(all(type(item) is int and 0 < item <= 2147483647 for item in ids) and len(set(ids)) == count,
            'Invalid native logical-tab IDs')
    require(sum(row.get('active') is True for row in value) == 1, 'Expected exactly one actual active tab')
    if active is not None:
        require(next(row['id'] for row in value if row.get('active')) == active, 'Wrong actual active tab')
    return value


def assert_website(value, url, nonce, marker):
    require(value.get('url') == url and value.get('main') == nonce and value.get('ready') == 'complete',
            'Wrong or unready controlled main-world document')
    require(value.get('injected') == marker and value.get('isolatedGlobalAbsent') is True,
            'Script DOM side effect missing or isolated global leaked')
    require(all(value.get(key) == 'undefined' for key in
                ('runtime', 'storage', 'scripting', 'permissions', 'management', 'browserPlayer')),
            'Ordinary website unexpectedly exposes privileged APIs')


def observe_page(connection, ledger, url, nonce, timeout, marker=None, previous_ticket=None):
    cdp = connection['cdp']

    def observe():
        matches = [row for row in cdp.call('Target.getTargets')['targetInfos']
                   if row.get('type') == 'page' and row.get('url') == url and
                   row.get('browserContextId') == connection['target'].get('browserContextId')]
        require(len(matches) <= 1, 'Ambiguous controlled native page target')
        if not matches:
            return None
        target = matches[0]['targetId']
        if target not in connection['pages']:
            session = cdp.attach(target)
            connection['pages'][target] = session
            cdp.call('Page.enable', session=session)
        session = connection['pages'][target]
        value = cdp.evaluate(session, '''({url:location.href,ready:document.readyState,
          main:globalThis.__penBrowserApiMain??null,
          ticket:document.querySelector('meta[name="pen-api-ticket"]')?.content??null,
          injected:document.documentElement.dataset.penApiInjected??null,
          isolatedGlobalAbsent:typeof globalThis.__penBrowserApiInjected==='undefined',
          runtime:typeof globalThis.chrome?.runtime,storage:typeof globalThis.chrome?.storage,
          scripting:typeof globalThis.chrome?.scripting,permissions:typeof globalThis.chrome?.permissions,
          management:typeof globalThis.chrome?.management,browserPlayer:typeof globalThis.browserPlayer})''')
        if value.get('ready') != 'complete' or value.get('main') != nonce:
            return None
        if previous_ticket is not None and value.get('ticket') == previous_ticket:
            return None
        assert_website(value, url, nonce, marker)
        receipts = ledger.observation(url)
        require(value['ticket'] in receipts, 'Document lacks an independent controlled-HTTP receipt')
        return dict(target=target, session=session, main_world=value, http_receipts=receipts)

    return wait_for('Native tab document not independently observed: ' + url, observe, timeout)


def read_sync(connection, key):
    return connection['cdp'].evaluate(connection['worker'],
        '(async()=>{const key=' + compact(key) + ';return (await chrome.storage.sync.get(key))[key]??null;})()')


def script_trial(connection, ledger, page, tab_id, url, nonce, timeout):
    marker = secrets.token_hex(16)
    result = rpc(connection, 'script', id=tab_id, nonce=nonce, marker=marker)
    expected = dict(nonce=nonce, marker=marker, url=url, extensionId=extension_id(), mainWorldAbsent=True)
    require(isinstance(result, list) and len(result) == 1 and result[0].get('frameId') == 0 and
            result[0].get('result') == expected, 'Actual scripting.executeScript result mismatch')
    observed = observe_page(connection, ledger, url, nonce, timeout, marker)
    cdp, session = connection['cdp'], observed['session']
    frame = cdp.call('Page.getFrameTree', session=session)['frameTree']['frame']['id']
    isolated = []
    for context in list(cdp.contexts.get(session, {}).values()):
        aux = context.get('auxData', {})
        if aux.get('isDefault') is not False or aux.get('frameId') != frame:
            continue
        value = cdp.evaluate(session, '''({marker:globalThis.__penBrowserApiInjected??null,
          extensionId:globalThis.chrome?.runtime?.id??null,
          mainWorldAbsent:typeof globalThis.__penBrowserApiMain==='undefined'})''', context['id'])
        if value.get('marker') == marker:
            require(value == dict(marker=marker, extensionId=extension_id(), mainWorldAbsent=True),
                    'Injected code did not run in the genuine extension isolated world')
            isolated.append(dict(id=context['id'], observation=value))
    require(len(isolated) == 1 and observed['main_world']['ticket'] == page['main_world']['ticket'],
            'No unique real scripting world, or script crossed a navigation')
    return dict(api_result=result, page=observed, isolated_world=isolated[0])


def connect(connection, initial_page, ledger, origin, timeout):
    cdp = connection['cdp']
    targets = cdp.call('Target.getTargets')['targetInfos']
    matches = [row for row in targets if row.get('targetId') == initial_page and row.get('type') == 'page']
    require(len(matches) == 1 and matches[0].get('url') == 'about:blank',
            'Supply an explicitly disposable about:blank page target')
    connection['target'] = matches[0]
    require(len([row for row in targets if row.get('type') == 'page' and
                 row.get('browserContextId') == matches[0].get('browserContextId')]) == 1,
            'Require a fresh native context with exactly one disposable page')
    session = cdp.attach(initial_page)
    connection['pages'][initial_page] = session
    cdp.call('Page.enable', session=session)
    nonce = ledger.issue()
    connection['nonce'] = nonce
    connection['urls'] = {stage: origin + PREFIX + 'page/' + nonce + '?stage=' + stage
                          for stage in ('start', 'create', 'update')}
    cdp.call('Page.navigate', dict(url=connection['urls']['start']), session)
    connection['initial_observation'] = observe_page(connection, ledger, connection['urls']['start'], nonce, timeout)
    worker_url = 'chrome-extension://' + extension_id() + '/background.js'

    def worker_target():
        workers = [row for row in cdp.call('Target.getTargets')['targetInfos']
                   if row.get('type') == 'service_worker' and row.get('url') == worker_url and
                   row.get('browserContextId') == matches[0].get('browserContextId')]
        require(len(workers) <= 1, 'Ambiguous fixture worker target')
        return workers[0] if workers else None

    worker = wait_for('Genuine MV3 fixture worker missing', worker_target, timeout)
    connection['worker'] = cdp.attach(worker['targetId'])
    identity = cdp.evaluate(connection['worker'], '''({url:location.href,extensionId:chrome.runtime.id,
      worker:typeof ServiceWorkerGlobalScope!=='undefined'&&self instanceof ServiceWorkerGlobalScope,
      fixture:typeof globalThis.penBrowserApiTrial==='function'})''')
    require(identity == dict(url=worker_url, extensionId=extension_id(), worker=True, fixture=True),
            'Wrong worker identity or packaged diagnostic driver unavailable')
    connection['worker_identity'] = identity


def run_context(connection, ledger, key, marker, timeout):
    nonce, urls = connection['nonce'], connection['urls']
    initial = tabs(rpc(connection, 'query'), 1)
    original = initial[0]['id']
    connection['original_id'] = original
    require(initial[0].get('url') == urls['start'] and
            initial[0].get('incognito') is connection['guest'], 'Wrong actual Profile/Guest tab snapshot')
    require(rpc(connection, 'query', none=True) == [], 'WINDOW_ID_NONE matched actual native tabs')
    require(rpc(connection, 'get', id=original).get('url') == urls['start'], 'tabs.get lost actual URL')
    permissions = rpc(connection, 'permissions')
    require(permissions == dict(required=True, optional=False), 'Unexpected required/optional permission state')
    denied = rpc(connection, 'requestOptional', error=True)
    require('gesture' in denied.lower() and rpc(connection, 'permissions') == permissions,
            'Missing-gesture request was not denied without changing permissions')
    default_action = rpc(connection, 'actionRead')
    require(default_action.get('title') == TITLE and default_action.get('badge') == '' and
            default_action.get('popup') == '' and default_action.get('enabled') is True,
            'Fresh Profile inherited action state')
    before = read_sync(connection, key)
    require(before is None, 'Fresh Profile/Guest inherited storage.sync state')
    rpc(connection, 'syncWrite', key=key, marker=marker)
    require(read_sync(connection, key) == marker, 'Independent storage.sync readback mismatch')
    created = rpc(connection, 'create', url=urls['create'])
    created_id = created.get('id')
    require(type(created_id) is int and created_id != original, 'tabs.create did not return a new native ID')
    connection['created_id'] = created_id
    created_page = observe_page(connection, ledger, urls['create'], nonce, timeout)
    tabs(rpc(connection, 'query'), 2, created_id)
    require(rpc(connection, 'get', id=original).get('url') == urls['start'], 'Original logical tab lost')
    rpc(connection, 'actionWrite', id=created_id, marker=marker)
    changed_action = rpc(connection, 'actionRead', id=created_id)
    require(changed_action == dict(title=marker, badge=marker[:4], color=[17, 96, 143, 255],
            popup='chrome-extension://' + extension_id() + '/popup.html?nonce=' + marker, enabled=True),
            'Native action setters/getters disagree')
    require(rpc(connection, 'actionRead') == default_action, 'Per-tab action mutation changed the default action')
    rpc(connection, 'actionEnabled', id=created_id, enabled=False)
    require(rpc(connection, 'actionRead', id=created_id)['enabled'] is False, 'action.disable did not apply')
    rpc(connection, 'actionEnabled', id=created_id, enabled=True)
    require(rpc(connection, 'actionRead', id=created_id)['enabled'] is True, 'action.enable did not apply')
    updated = rpc(connection, 'update', id=created_id, url=urls['update'])
    require(updated.get('id') == created_id, 'tabs.update changed the logical ID')
    updated_page = observe_page(connection, ledger, urls['update'], nonce, timeout)
    require(rpc(connection, 'get', id=created_id).get('url') == urls['update'], 'Updated native URL missing')
    script_before = script_trial(connection, ledger, updated_page, created_id, urls['update'], nonce, timeout)
    count_before = len(ledger.observation(urls['update']))
    rpc(connection, 'reload', id=created_id)
    reloaded_page = observe_page(connection, ledger, urls['update'], nonce, timeout,
        previous_ticket=updated_page['main_world']['ticket'])
    require(len(reloaded_page['http_receipts']) > count_before and
            reloaded_page['main_world']['ticket'] != updated_page['main_world']['ticket'],
            'tabs.reload did not fetch and commit a new actual document')
    require(rpc(connection, 'get', id=created_id).get('id') == created_id, 'Reload changed the logical ID')
    script_after = script_trial(connection, ledger, reloaded_page, created_id, urls['update'], nonce, timeout)
    rpc(connection, 'remove', id=created_id)
    tabs(rpc(connection, 'query'), 1, original)
    removed_error = rpc(connection, 'get', id=created_id, error=True)
    restored_page = observe_page(connection, ledger, urls['start'], nonce, timeout)
    require(not any(row.get('type') == 'page' and row.get('url') == urls['update'] and
                    row.get('browserContextId') == connection['target'].get('browserContextId')
                    for row in connection['cdp'].call('Target.getTargets')['targetInfos']),
            'Removed native tab still has its actual page target')
    events = rpc(connection, 'events')
    require({'created', 'updated', 'activated', 'removed'} <=
            {row.get('kind') for row in events if row.get('id') == created_id},
            'Real native tab lifecycle events missing from the fixture worker')
    return dict(context=connection['label'], guest=connection['guest'], worker=connection['worker_identity'],
        initial_tabs=initial, original_id=original, created_id=created_id,
        permissions=permissions, missing_gesture_error=denied,
        default_action=default_action, changed_action=changed_action,
        sync_before=before, sync_after=marker, created_page=created_page,
        updated_page=updated_page, reloaded_page=reloaded_page,
        scripting_before_reload=script_before, scripting_after_reload=script_after,
        removed_get_error=removed_error, restored_page=restored_page, native_events=events)


def cleanup(connection, key, report):
    row = dict(context=connection['label'], complete=True, errors=[])
    if 'worker' in connection:
        try:
            # Remove only tabs whose IDs AND nonce-bound URLs are ours.
            for tab in rpc(connection, 'query'):
                if tab.get('id') != connection.get('original_id') and tab.get('url') in (
                        connection['urls']['create'], connection['urls']['update']):
                    rpc(connection, 'remove', id=tab['id'])
        except Exception as error:
            row['complete'] = False
            row['errors'].append('Owned tab cleanup: ' + str(error))
        try:
            rpc(connection, 'syncRemove', key=key)
            require(read_sync(connection, key) is None, 'Owned storage.sync key remained')
        except Exception as error:
            row['complete'] = False
            row['errors'].append('Owned storage cleanup: ' + str(error))
        try:
            remaining = rpc(connection, 'query')
            require(len(remaining) == 1 and remaining[0].get('url') == connection['urls']['start'],
                    'Cannot safely identify the remaining owned disposable tab')
            candidates = [target for target in connection['cdp'].call('Target.getTargets')['targetInfos']
                          if target.get('type') == 'page' and target.get('url') == connection['urls']['start'] and
                          target.get('browserContextId') == connection['target'].get('browserContextId')]
            require(len(candidates) == 1, 'Disposable page cleanup target is ambiguous')
            session = connection['cdp'].attach(candidates[0]['targetId'])
            connection['cdp'].call('Page.enable', session=session)
            connection['cdp'].call('Page.navigate', dict(url='about:blank'), session)
            wait_for('Disposable page did not commit cleanup navigation',
                     lambda: connection['cdp'].evaluate(session, 'location.href') == 'about:blank',
                     connection['cdp'].timeout)
            remaining = rpc(connection, 'query')
            require(len(remaining) == 1 and remaining[0].get('url') == 'about:blank',
                    'Native tab metadata did not commit cleanup navigation')
        except Exception as error:
            row['complete'] = False
            row['errors'].append(str(error))
    else:
        row['complete'] = False
        row['errors'].append('Worker unavailable: caller must inspect the explicitly supplied disposable seat')
    try:
        connection['cdp'].close()
    except Exception as error:
        row['complete'] = False
        row['errors'].append(str(error))
    report['cleanup'].append(row)


def runtime_trial(args, report):
    endpoints, pages = mappings(args.context, 'context'), mappings(args.page, 'page')
    validate_matrix(endpoints, pages, args.guest, args.require_four_contexts)
    require(len(endpoints) <= 4 and len(set(args.guest)) == len(args.guest), 'Use at most four distinct contexts')
    endpoints = {name: validate_endpoint(value) for name, value in endpoints.items()}
    ledger = Ledger()
    run = secrets.token_hex(16)
    key = 'pen-browser-api-trial:' + run
    supplied_origin = validate_origin(args.browser_origin) if args.browser_origin else None
    server = server_for(ledger, args.port)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = supplied_origin or 'http://127.0.0.1:' + str(server.server_port)
    connections, identities = [], set()
    report.update(run_id=run, extension_id=extension_id(), browser_origin=origin,
        server_port=server.server_port, contexts=[], results=[], cleanup=[], sync_return_checks=[])
    print('HTTP fixture listening on 127.0.0.1:' + str(server.server_port), flush=True)
    try:
        for name, endpoint in endpoints.items():
            cdp = CDP(endpoint, min(args.timeout, 10))
            connection = dict(label=name, guest=name in args.guest, cdp=cdp, pages={})
            connections.append(connection)
            connect(connection, pages[name], ledger, origin, args.timeout)
            browser = urlsplit(get_json(endpoint + '/json/version')['webSocketDebuggerUrl']).path
            identity = (browser, connection['target'].get('browserContextId'))
            require(identity not in identities, 'Two endpoint labels alias the same actual browser/context')
            identities.add(identity)
            report['contexts'].append(dict(label=name, endpoint=endpoint, page=pages[name],
                guest=connection['guest'], browser_diagnostic_id=browser,
                browser_context_id=identity[1], version=cdp.version))
        markers = {item['label']: secrets.token_hex(16) for item in connections}
        for connection in connections:
            report['results'].append(run_context(connection, ledger, key, markers[connection['label']], args.timeout))
        for connection in connections:
            observed = read_sync(connection, key)
            require(observed == markers[connection['label']], 'Cross-Profile/Guest storage.sync state inheritance')
            report['sync_return_checks'].append(dict(context=connection['label'], value=observed))
        report.update(status='passed', actual_runtime_accepted=True)
    finally:
        for connection in connections:
            cleanup(connection, key, report)
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
        report['cleanup_complete'] = all(row['complete'] for row in report['cleanup']) and not thread.is_alive()
        if report.get('actual_runtime_accepted') and not report['cleanup_complete']:
            report.update(status='failed_cleanup', actual_runtime_accepted=False)


def self_test():
    checks = []

    def rejects(label, function):
        try:
            function()
        except ValueError:
            checks.append(label)
        else:
            raise AssertionError('Negative host check accepted: ' + label)

    manifest = json.loads((EXTENSION / 'manifest.json').read_text())
    require(manifest['permissions'] == ['tabs', 'scripting', 'storage'] and
            manifest['optional_permissions'] == ['alarms'] and manifest['incognito'] == 'split',
            'Unexpected fixture permissions or incognito mode')
    require(re.fullmatch('[a-p]{32}', extension_id()), 'Invalid fixture ID')
    from extension_runtime_trial import fixture_id
    require(extension_id() != fixture_id(), 'Browser API fixture collides with core runtime fixture')
    rejects('public_cdp_rejected', lambda: validate_endpoint('http://example.com:9222'))
    rejects('single_profile_rejected', lambda: validate_matrix({'p1': 'x'}, {'p1': 'y'}, [], False))
    rejects('guest_not_a_second_profile', lambda: validate_matrix({'p1': 'x', 'g1': 'z'},
            {'p1': 'a', 'g1': 'b'}, ['g1'], False))
    rejects('missing_native_tab_rejected', lambda: tabs([], 1))
    rejects('duplicate_native_id_rejected', lambda: tabs([dict(id=1, active=True), dict(id=1, active=False)], 2))
    rejects('api_failure_not_success', lambda: decode_reply(dict(ok=False, error='runtime unavailable'), 'query'))
    rejects('missing_api_value_rejected', lambda: decode_reply(dict(ok=True), 'query'))
    rejects('permission_success_not_denial', lambda: decode_reply(dict(ok=True, value=False), 'requestOptional', True))
    require(decode_reply(dict(ok=False, error='requires a user gesture'), 'requestOptional', True)
            == 'requires a user gesture', 'Actual rejection text was lost')
    ordinary = dict(url='http://127.0.0.1/a', main='nonce', ready='complete', injected=None,
        isolatedGlobalAbsent=True, **{name: 'undefined' for name in
        ('runtime', 'storage', 'scripting', 'permissions', 'management', 'browserPlayer')})
    assert_website(ordinary, ordinary['url'], 'nonce', None)
    rejects('privileged_website_rejected', lambda: assert_website(dict(ordinary, runtime='object'),
            ordinary['url'], 'nonce', None))
    rejects('fake_dom_script_proof_rejected', lambda: assert_website(ordinary, ordinary['url'], 'nonce', 'missing'))
    ledger = Ledger()
    nonce = ledger.issue()
    path = PREFIX + 'page/' + nonce + '?stage=update'
    require(ledger.serve(PREFIX + 'page/' + '0' * 32 + '?stage=start') is None and
            ledger.serve(path + '&extra=1') is None, 'Unknown HTTP document accepted')
    server = server_for(ledger, 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        origin = 'http://127.0.0.1:' + str(server.server_port)
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(origin + path, timeout=3) as response:
            first = response.read()
            require(response.headers['Cache-Control'] == 'no-store', 'HTTP fixture allowed caching')
        with opener.open(origin + path, timeout=3) as response:
            second = response.read()
        receipts = ledger.observation(origin + path)
        require(len(receipts) == 2 and receipts[0] != receipts[1] and first != second and
                receipts[0].encode() in first and receipts[1].encode() in second,
                'HTTP document receipts were not independent and fresh')
        checks.append('fresh_http_reload_receipts')
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
    return dict(kind='extension_browser_api_host_self_test', status='host_protocol_passed',
                actual_runtime_accepted=False, extension_id=extension_id(), checks=checks)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--context', action='append', default=[], metavar='NAME=CDP_HTTP_URL')
    parser.add_argument('--page', action='append', default=[], metavar='NAME=DISPOSABLE_ABOUT_BLANK_TARGET')
    parser.add_argument('--guest', action='append', default=[], metavar='NAME')
    parser.add_argument('--require-four-contexts', action='store_true')
    parser.add_argument('--port', type=int, default=0)
    parser.add_argument('--browser-origin', help='Browser-reachable loopback HTTP origin, forwarded externally if needed')
    parser.add_argument('--timeout', type=float, default=30, help='Per-phase wait bound, 1..60 seconds')
    parser.add_argument('--output', type=Path, help='New absolute evidence JSON path outside this repository')
    args = parser.parse_args()
    require(1 <= args.timeout <= 60 and 0 <= args.port <= 65535, 'Invalid timeout or HTTP port')
    if args.self_test:
        require(not args.context and not args.page and not args.guest and not args.browser_origin and
                not args.output and not args.require_four_contexts, 'Host self-test cannot be a runtime trial')
        print(json.dumps(self_test(), indent=2))
        return 0
    require(args.output is not None and args.output.is_absolute() and not args.output.resolve().is_relative_to(ROOT),
            'Supply a new absolute evidence --output outside source')
    report = dict(kind='actual_extension_browser_api_trial_v1', status='failed', actual_runtime_accepted=False,
        source_inputs=fingerprint(), limitations=[
            'Caller owns explicit fresh diagnostic contexts, fixture preload and browser/source matching evidence.',
            'Action setters/getters test native state, not visual toolbar or popup presentation.',
            'Permission approval is not exercised; missing-gesture denial and contains are exercised.',
            'storage.sync is tested for local per-Profile isolation, not cloud synchronization.',
            'CDP keeps workers attached; worker eviction, browser restart and in-process Profile switching are not certified.',
            'No extension host management, DNR, installer, device or production launch acceptance.'])
    with args.output.open('x') as output:
        try:
            runtime_trial(args, report)
        except Exception as error:
            report.update(status='failed', actual_runtime_accepted=False, error=str(error))
        output.write(json.dumps(report, indent=2, sort_keys=True) + '\n')
    print(json.dumps(dict(status=report['status'], actual_runtime_accepted=report['actual_runtime_accepted'],
                          evidence=str(args.output)), indent=2))
    return 0 if report['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
