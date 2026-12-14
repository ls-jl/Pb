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
"""Opt-in real MV3 trial over explicitly supplied diagnostic CDP endpoints.

Never launches/loads a browser, installs extensions, forwards ports or uses adb.
--self-test validates host protocol only and never certifies an extension runtime.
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
import urllib.error
import urllib.request

from cdp_client import get_json

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).with_name('fixtures') / 'extensions'
PREFIX = '/__pen_extensions__/'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def compact(value):
    return json.dumps(value, separators=(',', ':'), ensure_ascii=True)


def fixture_id():
    manifest = json.loads((FIXTURES/'mv3-runtime/manifest.json').read_text())
    digest = hashlib.sha256(base64.b64decode(manifest['key'], validate=True)).hexdigest()[:32]
    return ''.join(chr(ord('a') + int(nibble, 16)) for nibble in digest)


def fingerprint():
    files = [Path(__file__), *sorted(path for path in FIXTURES.rglob('*') if path.is_file())]
    return {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in files if '__pycache__' not in path.parts}


class Ledger:
    """Server-owned challenges are never embedded in page HTML or page URLs."""
    def __init__(self):
        self.run = secrets.token_hex(16)
        self.extension_id = fixture_id()
        self.lock = threading.Lock()
        self.phases = {}

    def issue(self, label, previous, value, count):
        nonce = secrets.token_hex(16)
        with self.lock:
            require(len(self.phases) < 32, 'Too many trial phases')
            self.phases[nonce] = dict(label=label, nonce=nonce, previous=previous,
                value=value, count=count, challenge=secrets.token_hex(16), released=False,
                challenge_served=False, challenge_attempts=0, page_requests=0, proof=None)
        return nonce

    def page(self, nonce, query):
        with self.lock:
            phase = self.phases.get(nonce)
            if not phase or query != dict(run=[self.run], nonce=[nonce], marker=[phase['value']]):
                return False
            phase['page_requests'] += 1
            return True

    def release(self, nonce):
        with self.lock:
            self.phases[nonce]['released'] = True

    def challenge(self, nonce, origin):
        with self.lock:
            phase = self.phases.get(nonce)
            if not phase or origin != 'chrome-extension://' + self.extension_id:
                return 403, dict(error='extension origin required')
            phase['challenge_attempts'] += 1
            if not phase['released']:
                return 425, dict(pending=True)
            phase['challenge_served'] = True
            return 200, dict(challenge=phase['challenge'])

    def proof(self, nonce, origin, payload):
        with self.lock:
            phase = self.phases.get(nonce)
            if not phase or origin != 'chrome-extension://' + self.extension_id:
                return 403, dict(error='extension origin required')
            if not phase['released'] or not phase['challenge_served']:
                return 409, dict(error='challenge not served')
            if phase['proof'] is not None:
                return 409, dict(error='replayed proof')
            keys = {'nonce', 'run', 'extension_id', 'previous', 'value', 'count', 'boot_id', 'digest'}
            if not isinstance(payload, dict) or set(payload) != keys:
                return 400, dict(error='invalid proof shape')
            fields = dict(nonce=nonce, run=self.run, extension_id=self.extension_id,
                previous=phase['previous'], value=phase['value'], count=phase['count'])
            if type(payload['count']) is not int or any(payload[key] != value for key, value in fields.items()):
                return 400, dict(error='proof does not match host observations')
            if not isinstance(payload['boot_id'], str) or not re.fullmatch(r'[a-f0-9-]{36}', payload['boot_id']):
                return 400, dict(error='invalid worker boot identifier')
            digest = hashlib.sha256(compact([nonce, phase['challenge'], phase['previous'],
                phase['value'], phase['count'], payload['boot_id']]).encode()).hexdigest()
            if payload['digest'] != digest:
                return 403, dict(error='challenge digest mismatch')
            phase['proof'] = dict(payload, observed_origin=origin)
            return 200, dict(accepted=True)

    def observation(self, nonce):
        with self.lock:
            phase = self.phases[nonce]
            return {key: value for key, value in phase.items()
                    if key not in ('challenge', 'released', 'challenge_served')}


def strict_json(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            require(key not in result, 'duplicate JSON key')
            result[key] = value
        return result
    return json.loads(raw, object_pairs_hook=pairs)


def server_for(ledger, bind, port):
    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(3)

        def log_message(self, *_args):
            pass

        def send(self, status, body, mime='application/json'):
            raw = body if isinstance(body, bytes) else compact(body).encode()
            self.send_response(status)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(raw)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            parsed = urlsplit(self.path)
            if parsed.path == PREFIX + 'page.js':
                self.send(200, (FIXTURES/'site/page.js').read_bytes(), 'text/javascript; charset=utf-8')
            elif parsed.path.startswith(PREFIX + 'page/'):
                nonce = parsed.path.removeprefix(PREFIX + 'page/')
                if ledger.page(nonce, parse_qs(parsed.query, keep_blank_values=True)):
                    self.send(200, (FIXTURES/'site/page.html').read_bytes(), 'text/html; charset=utf-8')
                else:
                    self.send(404, dict(error='unknown trial page'))
            elif parsed.path.startswith(PREFIX + 'challenge/') and not parsed.query:
                self.send(405, dict(error='origin-authenticated POST required'))
            else:
                self.send(404, dict(error='not found'))

        def do_POST(self):
            parsed = urlsplit(self.path)
            if parsed.path.startswith(PREFIX + 'challenge/') and not parsed.query:
                if len(self.headers.get_all('Origin', [])) != 1:
                    self.send(403, dict(error='one extension Origin required'))
                    return
                if self.headers.get_all('Content-Length', []) != ['0'] or \
                        self.headers.get_all('Transfer-Encoding', []) or \
                        self.headers.get_all('Content-Type', []) != ['text/plain']:
                    self.send(400, dict(error='empty text POST required'))
                    return
                nonce = parsed.path.removeprefix(PREFIX + 'challenge/')
                self.send(*ledger.challenge(nonce, self.headers.get('Origin')))
                return
            if not parsed.path.startswith(PREFIX + 'proof/') or parsed.query:
                self.send(404, dict(error='not found'))
                return
            try:
                size = int(self.headers.get('Content-Length', '0'))
                require(0 < size <= 8192 and not self.headers.get('Transfer-Encoding'), 'invalid body length')
                require(self.headers.get_content_type() == 'application/json', 'JSON body required')
                payload = strict_json(self.rfile.read(size).decode())
                nonce = parsed.path.removeprefix(PREFIX + 'proof/')
                self.send(*ledger.proof(nonce, self.headers.get('Origin'), payload))
            except (ValueError, UnicodeError):
                self.send(400, dict(error='invalid request body'))

    server = ThreadingHTTPServer((bind, port), Handler)
    server.daemon_threads = True
    return server


class CDP:
    """One sequential flattened connection; bounded event capture, no JS shims."""
    def __init__(self, endpoint, timeout):
        import websocket
        version = get_json(endpoint + '/json/version')
        remote = urlsplit(version['webSocketDebuggerUrl'])
        local = urlsplit(endpoint)
        require(remote.scheme in ('ws', 'wss') and remote.path.startswith('/devtools/browser/'),
                'Expected a browser diagnostic CDP websocket')
        # Forwarded diagnostics may advertise the remote loopback port.
        url = urlunsplit(('wss' if local.scheme == 'https' else 'ws', local.netloc,
                         remote.path, remote.query, ''))
        self.socket = websocket.create_connection(url, timeout=timeout,
            suppress_origin=True, http_proxy_host=None)
        self.timeout = timeout
        self.sequence = 0
        self.contexts = {}
        self.requests = {}
        self.version = {key: version.get(key) for key in ('Browser', 'Protocol-Version')}

    def call(self, method, params=None, session=None):
        self.sequence += 1
        request = dict(id=self.sequence, method=method, params=params or {})
        if session:
            request['sessionId'] = session
        self.socket.send(compact(request))
        deadline = time.monotonic() + self.timeout
        while time.monotonic() < deadline:
            self.socket.settimeout(max(.05, deadline-time.monotonic()))
            reply = json.loads(self.socket.recv())
            if reply.get('id') == request['id']:
                require('error' not in reply, method + ': ' + str(reply.get('error')))
                return reply.get('result', {})
            sid = reply.get('sessionId')
            params = reply.get('params', {})
            kind = reply.get('method')
            contexts = self.contexts.setdefault(sid, {})
            if kind == 'Runtime.executionContextCreated':
                context = params['context']
                require(len(contexts) < 256, 'Execution-context capture limit reached')
                contexts[context['id']] = context
            elif kind == 'Runtime.executionContextDestroyed':
                contexts.pop(params.get('executionContextId'), None)
            elif kind == 'Runtime.executionContextsCleared':
                contexts.clear()
            elif kind == 'Network.requestWillBeSent':
                rows = self.requests.setdefault(sid, [])
                require(len(rows) < 512, 'Worker network capture limit reached')
                rows.append(params)
        raise TimeoutError(method)

    def evaluate(self, session, expression, context=None):
        params = dict(expression=expression, returnByValue=True, awaitPromise=True)
        if context is not None:
            params['contextId'] = context
        result = self.call('Runtime.evaluate', params, session)
        require('exceptionDetails' not in result, 'Diagnostic evaluation raised: ' + str(result.get('exceptionDetails')))
        require('value' in result.get('result', {}), 'Diagnostic expression returned no JSON value')
        return result['result']['value']

    def attach(self, target):
        session = self.call('Target.attachToTarget', dict(targetId=target, flatten=True))['sessionId']
        self.call('Runtime.enable', session=session)
        return session

    def close(self):
        self.socket.close()


def wait_for(label, predicate, timeout):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(.1)
    raise TimeoutError(label)


def read_storage(cdp, session, key):
    return cdp.evaluate(session,
        '(async()=>{const key=' + compact(key) +
        ';const result=await chrome.storage.local.get(key);return result[key]??null;})()')


def page_observation(cdp, session):
    return cdp.evaluate(session, '''({url:location.href,
      mainCanary:globalThis.__penMainWorldCanary,
      isolatedGlobalVisible:typeof globalThis.__penIsolatedCanary!=='undefined',
      runtime:typeof globalThis.chrome?.runtime, storage:typeof globalThis.chrome?.storage,
      management:typeof globalThis.chrome?.management, scripting:typeof globalThis.chrome?.scripting,
      dnr:typeof globalThis.chrome?.declarativeNetRequest,
      browserPlayer:typeof globalThis.browserPlayer,
      contentNonce:document.documentElement.dataset.penExtensionNonce??null,
      workerAck:document.documentElement.dataset.penExtensionWorkerAck??null,
      contentError:document.documentElement.dataset.penExtensionError??null})''')


def assert_website(observation, url, nonce):
    require(observation['url'] == url and observation['mainCanary'] == nonce, 'Wrong ordinary page world')
    require(not observation['isolatedGlobalVisible'], 'Isolated extension global leaked to website')
    for key in ('runtime', 'storage', 'management', 'scripting', 'dnr', 'browserPlayer'):
        require(observation[key] == 'undefined', 'Website unexpectedly has privileged namespace: ' + key)


def isolated_observation(cdp, session, frame, extension_id, url, nonce):
    for context in list(cdp.contexts.get(session, {}).values()):
        aux = context.get('auxData', {})
        if aux.get('isDefault') is not False or aux.get('frameId') != frame:
            continue
        value = cdp.evaluate(session, '''({url:location.href,
          extensionId:globalThis.chrome?.runtime?.id??null,
          isolatedCanary:globalThis.__penIsolatedCanary??null,
          mainWorldAbsent:typeof globalThis.__penMainWorldCanary==='undefined'})''', context['id'])
        if value.get('extensionId') == extension_id:
            require(value == dict(url=url, extensionId=extension_id,
                isolatedCanary=nonce, mainWorldAbsent=True), 'Content script is not isolated')
            return dict(context_id=context['id'], origin=context.get('origin'), observation=value)
    return None


def run_phase(connection, ledger, origin, marker, previous, count, timeout):
    cdp, page = connection['cdp'], connection['page_session']
    nonce = ledger.issue(connection['label'], previous, marker, count)
    query = urlencode(dict(run=ledger.run, nonce=nonce, marker=marker))
    url = origin + PREFIX + 'page/' + nonce + '?' + query
    cdp.call('Page.navigate', dict(url=url), page)
    worker_url = 'chrome-extension://' + ledger.extension_id + '/background.js'

    def worker_target():
        targets = cdp.call('Target.getTargets')['targetInfos']
        workers = [target for target in targets if target.get('type') == 'service_worker'
                   and target.get('url') == worker_url]
        context_id = connection['target'].get('browserContextId')
        if context_id is not None:
            workers = [target for target in workers if target.get('browserContextId') == context_id]
        require(len(workers) <= 1, 'Ambiguous worker target: supply unambiguous Profile diagnostics')
        return workers[0] if workers else None

    target = wait_for('Real extension service worker did not appear', worker_target, timeout)
    worker = connection['workers'].get(target['targetId'])
    if worker is None:
        worker = cdp.attach(target['targetId'])
        connection['workers'][target['targetId']] = worker
        cdp.call('Network.enable', session=worker)
    identity = cdp.evaluate(worker, '''({url:location.href,
      serviceWorker:typeof ServiceWorkerGlobalScope!=='undefined'&&self instanceof ServiceWorkerGlobalScope,
      extensionId:chrome.runtime.id})''')
    require(identity == dict(url=worker_url, serviceWorker=True, extensionId=ledger.extension_id),
            'Background target is not the actual extension service worker')
    key = 'pen-extension-acceptance:' + ledger.run
    before = read_storage(cdp, worker, key)
    expected_before = None if previous is None else dict(value=previous, count=count-1)
    require(before == expected_before, 'Profile/Guest inherited unexpected extension state: ' + connection['label'])
    frame = cdp.call('Page.getFrameTree', session=page)['frameTree']['frame']['id']

    def isolated():
        cdp.evaluate(page, 'location.href')  # Pump execution-context events.
        return isolated_observation(cdp, page, frame, ledger.extension_id, url, nonce)

    isolated_world = wait_for('Static isolated content script did not execute', isolated, timeout)
    initial_page = page_observation(cdp, page)
    assert_website(initial_page, url, nonce)
    require(initial_page['contentNonce'] == nonce and initial_page['contentError'] is None,
            'Static content script failed before worker release')
    ledger.release(nonce)
    server = wait_for('Worker did not answer server challenge',
                      lambda: (value if (value := ledger.observation(nonce))['proof'] else None), timeout)
    require(server['page_requests'] > 0, 'Controlled server never served the ordinary page')
    after = read_storage(cdp, worker, key)
    require(after == dict(value=marker, count=count), 'Independent storage readback failed')

    def acknowledged():
        value = page_observation(cdp, page)
        require(value['contentError'] is None, 'Content script worker response failed: ' + str(value['contentError']))
        return value if value['workerAck'] == nonce else None

    final_page = wait_for('runtime.sendMessage response did not return to content script', acknowledged, timeout)
    assert_website(final_page, url, nonce)
    proof_url = origin + PREFIX + 'proof/' + nonce

    def network_request():
        cdp.evaluate(worker, 'location.href')  # Pump worker network events.
        for event in cdp.requests.get(worker, []):
            request = event['request']
            if request['url'] != proof_url or request['method'] != 'POST':
                continue
            initiator = event.get('initiator', {})
            frames = initiator.get('stack', {}).get('callFrames', [])
            require(initiator.get('type') == 'script' and any(row.get('url') == worker_url for row in frames),
                    'Proof request not independently attributed to background.js')
            raw = request.get('postData')
            if raw is None:
                raw = cdp.call('Network.getRequestPostData', dict(requestId=event['requestId']), worker)['postData']
            payload = json.loads(raw)
            require(payload == {key: value for key, value in server['proof'].items() if key != 'observed_origin'},
                    'Worker CDP request and controlled-server receipt differ')
            return dict(url=proof_url, method='POST', initiator=initiator['type'],
                        script=worker_url, matches_server=True)
        return None

    network = wait_for('No independent worker network proof', network_request, timeout)
    return dict(context=connection['label'], guest=connection['guest'], nonce=nonce,
        worker_target=target['targetId'], worker_identity=identity, isolated_world=isolated_world,
        storage_before=before, storage_after=after, ordinary_page=final_page,
        server=server, worker_network=network)


def mappings(values, label):
    result = {}
    for value in values:
        name, separator, field = value.partition('=')
        require(separator and re.fullmatch(r'[A-Za-z0-9_-]{1,32}', name) and field, 'Invalid ' + label)
        require(name not in result, 'Duplicate ' + label + ': ' + name)
        result[name] = field
    return result


def validate_endpoint(endpoint):
    parsed = urlsplit(endpoint)
    require(parsed.scheme == 'http' and parsed.hostname in ('127.0.0.1', 'localhost', '::1')
        and parsed.username is None and parsed.password is None and parsed.path in ('', '/')
        and not parsed.query and not parsed.fragment, 'Use an explicit loopback diagnostic CDP endpoint')
    return endpoint.rstrip('/')


def validate_origin(origin):
    parsed = urlsplit(origin)
    require(parsed.scheme == 'http' and parsed.hostname in ('127.0.0.1', 'localhost')
        and parsed.path in ('', '/') and not parsed.query and not parsed.fragment
        and parsed.username is None and parsed.password is None,
        'Fixture HTTP origin must be browser-reachable loopback, with any forwarding prepared externally')
    return origin.rstrip('/')


def validate_matrix(endpoints, pages, guests, four_contexts):
    require(2 <= len(endpoints) <= 8 and set(endpoints) == set(pages),
            'Supply two to eight contexts and an explicit disposable page ID for each')
    require(set(guests) <= set(endpoints) and len(set(endpoints)-set(guests)) >= 2,
            'Cross-Profile trial requires at least two persistent Profiles')
    if four_contexts:
        require(len(endpoints) == 4 and len(set(guests)) == 2,
                'Four-context milestone requires exactly two persistent Profiles and two Guests')


def runtime_trial(args, report):
    endpoints, pages = mappings(args.context, 'context'), mappings(args.page, 'page')
    validate_matrix(endpoints, pages, args.guest, args.require_four_contexts)
    endpoints = {name: validate_endpoint(value) for name, value in endpoints.items()}
    require(len(set((endpoints[name], pages[name]) for name in endpoints)) == len(endpoints),
            'The same page cannot represent two Profiles')
    supplied_origin = validate_origin(args.browser_origin) if args.browser_origin else None
    ledger = Ledger()
    server = server_for(ledger, '127.0.0.1', args.port)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    connections = []
    origin = supplied_origin or 'http://127.0.0.1:' + str(server.server_port)
    report.update(run_id=ledger.run, extension_id=ledger.extension_id, browser_origin=origin,
        server_port=server.server_port, phases=[], contexts=[], cleanup=[],
        milestone='core_mv3_four_contexts' if args.require_four_contexts else 'core_mv3_contexts')
    print('HTTP fixture listening on 127.0.0.1:' + str(server.server_port), flush=True)
    try:
        for name, endpoint in endpoints.items():
            cdp = CDP(endpoint, min(args.timeout, 10))
            connection = dict(label=name, endpoint=endpoint, cdp=cdp, workers={}, guest=name in args.guest)
            connections.append(connection)
            targets = cdp.call('Target.getTargets')['targetInfos']
            matches = [target for target in targets if target['targetId'] == pages[name] and target['type'] == 'page']
            require(len(matches) == 1, 'Explicit disposable page target is missing: ' + name)
            connection['target'] = matches[0]
            for other in connections[:-1]:
                if other['endpoint'] == endpoint:
                    require(other['target'].get('browserContextId') != matches[0].get('browserContextId'),
                            'Two supplied pages belong to the same CDP BrowserContext')
            connection['page_session'] = cdp.attach(pages[name])
            cdp.call('Page.enable', session=connection['page_session'])
            report['contexts'].append(dict(label=name, endpoint=endpoint, target=pages[name],
                guest=connection['guest'], browser_context_id=matches[0].get('browserContextId'), version=cdp.version))
        markers = {item['label']: secrets.token_hex(16) for item in connections}
        for count in (1, 2):
            for connection in connections:
                marker = markers[connection['label']]
                report['phases'].append(run_phase(connection, ledger, origin, marker,
                    None if count == 1 else marker, count, args.timeout))
        report.update(status='passed', actual_runtime_accepted=True)
    finally:
        for connection in connections:
            cdp = connection['cdp']
            for worker in connection['workers'].values():
                try:
                    cdp.evaluate(worker, '(async()=>{await chrome.storage.local.remove(' +
                        compact('pen-extension-acceptance:' + ledger.run) + ');return true;})()')
                    require(read_storage(cdp, worker, 'pen-extension-acceptance:' + ledger.run) is None,
                            'Owned test key remained after cleanup')
                    report['cleanup'].append(dict(context=connection['label'], storage_key_removed=True))
                except Exception as error:
                    report['cleanup'].append(dict(context=connection['label'], storage_key_removed=False, error=str(error)))
            if 'page_session' in connection and not args.leave_pages:
                try:
                    current = cdp.evaluate(connection['page_session'], 'location.href')
                    if current.startswith(origin + PREFIX + 'page/'):
                        cdp.call('Page.navigate', dict(url='about:blank'), connection['page_session'])
                except Exception as error:
                    report['cleanup'].append(dict(context=connection['label'], page_cleanup_error=str(error)))
            try:
                cdp.close()
            except Exception as error:
                report['cleanup'].append(dict(context=connection['label'], cdp_close_error=str(error)))
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
        report['cleanup_complete'] = all(row.get('storage_key_removed', True) and
            not any(key.endswith('_error') for key in row) for row in report['cleanup'])
        if report.get('actual_runtime_accepted') and not report['cleanup_complete']:
            report['status'] = 'passed_cleanup_pending'


def self_test():
    manifest = json.loads((FIXTURES/'mv3-runtime/manifest.json').read_text())
    require(manifest['manifest_version'] == 3 and
        manifest['permissions'] == ['storage', 'tabs', 'scripting', 'declarativeNetRequest']
        and manifest['optional_permissions'] == ['alarms']
        and manifest['action'] == dict(default_title='Pen MV3 Runtime Acceptance')
        and manifest['background'] == dict(service_worker='background.js')
        and manifest['content_scripts'][0]['world'] == 'ISOLATED'
        and 'externally_connectable' not in manifest and 'web_accessible_resources' not in manifest,
        'Fixture manifest no longer matches the acceptance scope')
    ordinary = dict(url='http://127.0.0.1/seat', mainCanary='nonce', isolatedGlobalVisible=False,
        **{key: 'undefined' for key in ('runtime', 'storage', 'management', 'scripting', 'dnr', 'browserPlayer')})
    assert_website(ordinary, ordinary['url'], 'nonce')
    for bad in (dict(ordinary, runtime='object'), dict(ordinary, isolatedGlobalVisible=True)):
        try:
            assert_website(bad, ordinary['url'], 'nonce')
        except ValueError:
            continue
        raise ValueError('Website privilege/isolation negative control failed')
    matrix = {name: 'unused-host-test-endpoint' for name in ('p1', 'p2', 'g1', 'g2')}
    validate_matrix(matrix, matrix, ['g1', 'g2'], True)
    for endpoints, guests in (({'p1': '', 'p2': ''}, []), (matrix, ['g1']), (matrix, ['p2', 'g1', 'g2'])):
        try:
            validate_matrix(endpoints, endpoints, guests, True)
        except ValueError:
            continue
        raise ValueError('Incomplete four-context milestone was accepted')
    ledger = Ledger()
    server = server_for(ledger, '127.0.0.1', 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = 'http://127.0.0.1:' + str(server.server_port)
    extension_origin = 'chrome-extension://' + ledger.extension_id
    nonce = ledger.issue('host-protocol', None, 'a'*32, 1)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def request(path, payload=None, caller=None, method=None):
        headers = {'Origin': caller} if caller else {}
        if payload is not None:
            headers['Content-Type'] = 'application/json'
        data = compact(payload).encode() if payload is not None else None
        if path.startswith('challenge/') and method != 'GET':
            data = b''
            headers['Content-Type'] = 'text/plain'
        try:
            response = opener.open(urllib.request.Request(origin + PREFIX + path, data, headers,
                                                         method=method), timeout=3)
        except urllib.error.HTTPError as response:
            return response.code, json.loads(response.read())
        with response:
            return response.status, json.loads(response.read())

    try:
        require(request('challenge/' + nonce, caller=extension_origin, method='GET')[0] == 405,
                'Legacy unauthenticated GET challenge was accepted')
        require(request('challenge/' + nonce)[0] == 403, 'Website challenge isolation failed')
        require(request('challenge/' + nonce, caller=origin)[0] == 403, 'Website Origin accepted')
        require(request('challenge/' + nonce, caller=extension_origin)[0] == 425, 'Gate was not closed')
        ledger.release(nonce)
        status, challenge = request('challenge/' + nonce, caller=extension_origin)
        require(status == 200, 'Challenge release failed')
        boot = '12345678-1234-1234-1234-123456789abc'
        proof = dict(nonce=nonce, run=ledger.run, extension_id=ledger.extension_id,
            previous=None, value='a'*32, count=1, boot_id=boot, digest='bad')
        require(request('proof/' + nonce, proof, extension_origin)[0] == 403, 'Bad digest accepted')
        proof['digest'] = hashlib.sha256(compact([nonce, challenge['challenge'], None, 'a'*32, 1, boot]).encode()).hexdigest()
        require(request('proof/' + nonce, proof, origin)[0] == 403, 'Website proof accepted')
        inherited = dict(proof, previous='unexpected inherited value')
        require(request('proof/' + nonce, inherited, extension_origin)[0] == 400, 'Inherited state accepted')
        require(request('proof/' + nonce, proof, extension_origin)[0] == 200, 'Valid host-protocol proof rejected')
        require(request('proof/' + nonce, proof, extension_origin)[0] == 409, 'Replay accepted')
        require('challenge' not in ledger.observation(nonce), 'Secret leaked into evidence')
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=3)
    return dict(kind='extension_runtime_host_protocol_self_test', status='host_protocol_passed',
                actual_runtime_accepted=False, extension_id=ledger.extension_id)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--context', action='append', default=[], metavar='NAME=CDP_HTTP_URL')
    parser.add_argument('--page', action='append', default=[], metavar='NAME=DISPOSABLE_TARGET_ID')
    parser.add_argument('--guest', action='append', default=[], metavar='NAME')
    parser.add_argument('--require-four-contexts', action='store_true',
        help='Require the core-MV3 matrix: two persistent Profiles and two explicit Guests')
    parser.add_argument('--port', type=int, default=0, help='Owned HTTP server port; zero selects a free port')
    parser.add_argument('--browser-origin', help='Browser-side HTTP loopback origin if externally forwarded')
    parser.add_argument('--timeout', type=float, default=20, help='Per-phase wait bound, 1..60 seconds')
    parser.add_argument('--leave-pages', action='store_true')
    parser.add_argument('--output', type=Path, help='New absolute JSON evidence path outside the repository')
    args = parser.parse_args()
    require(1 <= args.timeout <= 60 and 0 <= args.port <= 65535, 'Invalid timeout or port')
    if args.self_test:
        require(not args.context and not args.page and not args.output and not args.require_four_contexts,
                'Self-test cannot be a runtime trial')
        print(json.dumps(self_test(), indent=2))
        return 0
    require(args.output is not None and args.output.is_absolute(), 'Runtime trial requires absolute --output')
    require(not args.output.resolve().is_relative_to(ROOT), 'Keep evidence outside source')
    report = dict(kind='actual_extension_runtime_trial_v1', status='failed', actual_runtime_accepted=False,
        source_inputs=fingerprint(), limitations=[
            'Caller supplies disposable real Profile/Guest contexts and preloads the fixture through the trusted native owner.',
            'CDP remains attached to workers; worker eviction/restart persistence is not tested.',
            'This is not acceptance of DNR, scripting, actions/options, install UI, host management or a rebuilt binary/source match.',
            'Separate browser processes do not certify native in-process Profile-switch lifecycle; record native owner evidence separately.'])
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
