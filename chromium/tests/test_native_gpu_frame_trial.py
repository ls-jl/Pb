# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exercise the actual orchestrator/decoder with fake IO, NOT hardware proof.

No ADB, compilation, installs or existing-file edits. Generated PNGs contain
independently encoded marker/scene probes; the real decoder is never mocked.
"""
from copy import deepcopy
import json
from pathlib import Path
import shlex
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PIL import Image

import native_gpu_frame_trial as trial
from native_browser_pm_transport import check_processes
from native_profile_geometry import ProfileGeometry


SESSION = 'e' * 32
NONCE = (0x8123, 0xFEDC)
HERE = Path(__file__).parent
RUNTIME = '/userdisk/runtime'
# Minimal structural replay from normal-y02-coherent-frames-20261030-a.
# Ephemeral CDP identities are not authority; their equality is checked below.
Y02_EMPTY_PENDING = dict(
    page=dict(id='D0B98A75CFC4EDC8DFDEB4CFEDB0E021', type='page',
        webSocketDebuggerUrl='ws://127.0.0.1:19381/devtools/page/D0B98A75CFC4EDC8DFDEB4CFEDB0E021',
        title='Native rotation and touch fixture', url=''),
    frame=dict(id='D0B98A75CFC4EDC8DFDEB4CFEDB0E021',
        loaderId='6096B8954520AB8C7408FC8D60756A41', url=trial.FRAME_URL))


def options(**changes):
    return SimpleNamespace(**{**dict(serial='MEA2300009007113', device_profile='y02',
        fixture_directory=HERE / 'fixtures', native_stock_gpu=True, gpu_actions=True,
        gpu_frame_integrity_actions=True), **changes})


def package(**changes):
    return {**dict(appid='8001237796221269', gpu_mode='auto', distribution_variant='gpu-private',
        diagnostic_capture=True, touch_trial=True, diagnostics=True,
        gpu_startup_override='', diagnostic_timeout_seconds=600, test_url=trial.URL), **changes}


def raster(geometry, frame, nonce=NONCE, mixed=False):
    """Independent sparse probe oracle; deliberately no claim about other pixels."""
    w, h = geometry.width, geometry.height - geometry.toolbar
    image = Image.new('RGB', (w, geometry.height), (13, 27, 41))
    origins = [(4, 4), (w-28, 4), (4, h-20), (w-28, h-20), ((w-24)//2, (h-16)//2)]
    for index, (ox, oy) in enumerate(origins):
        n = frame + (1 if mixed and index == 4 else 0)
        words = (nonce[0], nonce[1], n, (3*nonce[0]+5*nonce[1]+7*n+0xA65C) & 65535,
                 0xA65C, 65535-n)
        for bit in range(96):
            color = (255,)*3 if words[bit//16] & (1 << (bit % 16)) else (0,)*3
            for dx in range(2):
                for dy in range(2):
                    image.putpixel((ox+(bit % 12)*2+dx, geometry.toolbar+oy+(bit//12)*2+dy), color)
    for row in range(5):
        for col in range(5):
            x, y = (2*col+1)*w//10, (2*row+1)*h//10
            for ox, oy in origins:
                if ox <= x < ox+24 and oy <= y < oy+16:
                    x = ox+26 if ox+26 < w else ox-2
            a, b = nonce
            q = (((x+((frame+b) & 31)) >> 4) + ((y+((frame+a) & 31)) >> 4)) & 1
            color = tuple(32+v % 192 for v in (3*x+5*y+37*frame+a+61*q,
                7*x+3*y+53*frame+b+29*q, x+11*y+71*frame+a+b+47*q))
            image.putpixel((x, geometry.toolbar+y), color)
    if geometry.rotation:
        image = image.transpose({90: Image.Transpose.ROTATE_270,
            180: Image.Transpose.ROTATE_180, 270: Image.Transpose.ROTATE_90}[geometry.rotation])
    return image


class Device:
    """Explicit native/CDP boundaries, preserving counters and call ordering."""
    def __init__(self, output, geometry=None, serial='MEA2300009007113', failure=None, auto_hide='1'):
        self.output, self.geometry = output, geometry or ProfileGeometry(936, 280, 270, (0, 279, 0, 935))
        self.serial, self.failure, self.auto_hide = serial, failure, auto_hide
        self.now, self.frames, self.commits = 100., 10, 100
        self.url, self.loader, self.target_id = trial.URL, 'ordinary-before', 'one-owned-target'
        self.clicks, self.navigations, self.calls, self.injections = [], [], [], []
        self.capture_calls, self.scope_calls, self.page_reads, self.closed = 0, 0, 0, 0
        self.stat_reads = {}
        self.before_frames, self.witness, self.finished, self.requested = 0, None, False, False
        self.witness_calls, self.finish_calls = 0, 0
        self.owner = dict(pid='40', starttime='400')
        self.journal = dict(session=SESSION, phase='ready', pid='50', birth='500', generation='1',
            boot='original-boot', trial='original-module-owner', module2='hash:7:123:note')
        self.core = dict(browser=(10, '100'), gpu=(11, '110'), weston=(12, '120'), renderer=(13, '130'))
        device = self

        class Guard:
            receipt = dict(serial=serial)

            def verify_active(self, session, mode):
                assert session == SESSION and mode in ('native', 'rotate90', 'rotate180', 'rotate270')
                if device.capture_calls and device.failure == 'guard-error':
                    raise AssertionError('Native fence/owner observation failed')

            def journal(self):
                result = deepcopy(device.journal)
                if device.capture_calls and device.failure == 'owner-change':
                    result['birth'] = '999'
                return result

        self.guard = Guard()

    def clock(self):
        self.now += .001
        return self.now

    def sleep(self, seconds):
        self.now += seconds

    def scope(self, mode):
        assert mode == 'scoped'
        self.scope_calls += 1
        rows = []
        for role, (pid, birth) in self.core.items():
            if self.capture_calls and self.failure == role + '-change':
                birth = '999'
            rows.append(dict(role=role, pid=pid, birth=birth,
                mali_maps=[RUNTIME+'/gpu/mali/lib/libmali.so'] if role in ('gpu', 'weston') else []))
        if self.capture_calls and self.failure == 'mali-leak':
            rows[0]['mali_maps'] = [RUNTIME+'/gpu/mali/lib/libmali.so']
        return dict(scope='scoped', processes=rows)

    def shell(self, command):
        self.calls.append(('shell', command))
        parts = shlex.split(command)
        if len(parts) == 2 and parts[0] in ('cat', 'readlink') and parts[1].startswith('/proc/'):
            _, _, pid, leaf = parts[1].split('/')
            roles = [(role, birth) for role, (number, birth) in self.core.items() if number == int(pid)]
            assert len(roles) == 1, 'Unknown process fixture'
            role, birth = roles[0]
            if leaf == 'stat':
                assert parts[0] == 'cat'
                self.stat_reads[pid] = self.stat_reads.get(pid, 0)+1
                if self.capture_calls and self.failure == role+'-change':
                    birth = '999'
                if (self.capture_calls and self.failure == role+'-birth-race' and
                        self.stat_reads[pid] % 2 == 0):
                    birth = '998'
                state = 'T' if self.capture_calls and self.failure == role+'-stopped' else 'S'
                return pid+' (owned process) '+' '.join([state]+['0']*18+[birth])
            assert parts[0] == 'readlink' and leaf == 'exe'
            if self.capture_calls and self.failure == role+'-exe-change':
                return '/userdisk/foreign/pen_browser'
            return RUNTIME+('/weston' if role == 'weston' else '/pen_browser')
        if parts == ['cat', '/work/browser-session']:
            return 'replacement' if self.capture_calls and self.failure == 'session-change' else SESSION
        if parts == ['cat', '/work/gpu-profile']:
            return 'cpu-fallback' if self.capture_calls and self.failure == 'cpu-fallback' else 'gpu'
        if parts[:2] == ['sqlite3', '-readonly']:
            assert parts[2] == '/work/chromium/browser.sqlite3'
            return self.auto_hide
        assert parts == ['tail', '-c', '1048577', '/work/weston.log'], command
        if self.capture_calls and self.failure == 'fence-error':
            return 'Pen cooperative ready\nPen acquire fence timed out\n'
        if self.capture_calls and self.failure == 'log-truncated':
            return 'new unrelated log\n'
        return 'Pen cooperative ready\n'

    def inject(self, command):
        self.injections.append(command)
        parts = command.split()
        assert parts[0] == 'tap' and len(parts) == 3
        point = tuple(map(int, parts[1:]))
        g = self.geometry
        if point == g.raw(g.width-33, g.toolbar+120):
            if self.failure != 'ui-no-effect':
                self.auto_hide = '0' if self.auto_hide == '1' else '1'
        elif self.url == trial.URL and len(self.navigations) == 2 and point == g.raw(44, g.toolbar+38):
            self.clicks.append('tl')

    def get_json(self, endpoint):
        assert endpoint == 'endpoint/json/list'
        self.calls.append(('targets', self.url))
        row = dict(id=self.target_id, type='page', url=self.url,
            webSocketDebuggerUrl=getattr(self, 'socket_url', 'ws://owned'))
        if self.capture_calls and self.failure == 'target-change':
            row['id'] = 'new-target'
        if self.capture_calls and self.failure == 'extra-target':
            return [row, dict(row, id='hidden-page')]
        return [row]

    def client(self, socket):
        assert socket == getattr(self, 'socket_url', 'ws://owned')
        device = self

        class Client:
            def call(self, method, params):
                device.calls.append((method, deepcopy(params)))
                if method == 'Page.getFrameTree':
                    loader = device.loader
                    if device.capture_calls and device.failure == 'reload' and device.url == trial.FRAME_URL:
                        loader = 'reloaded'
                    return dict(frameTree=dict(frame=dict(id=getattr(device, 'frame_id', 'main-frame'),
                        loaderId=loader, url=device.url)))
                if method == 'Page.navigate':
                    device.navigations.append(params['url'])
                    assert device.navigations in ([trial.FRAME_URL], [trial.FRAME_URL, trial.URL])
                    device.url = params['url']
                    device.loader = (getattr(device, 'diagnostic_loader', 'diagnostic')
                        if device.url == trial.FRAME_URL else 'ordinary-return')
                    device.clicks = []
                    return dict(frameId=getattr(device, 'frame_id', 'main-frame'), loaderId=device.loader)
                assert method == 'Runtime.evaluate' and params['returnByValue'] is True
                expression = params['expression']
                if device.url == trial.URL:
                    assert expression.startswith('({url:location.href')
                    value = dict(url=device.url, width=device.geometry.width,
                        height=device.geometry.height-device.geometry.toolbar, dpr=1,
                        result=dict(trusted=not (len(device.navigations) == 2 and
                            device.failure == 'untrusted-return'), clicks=list(device.clicks)))
                elif expression == 'window.frameIntegrityResult?.()':
                    if device.failure == 'js-error' and device.capture_calls:
                        return dict(exceptionDetails={'text': 'shader crashed'})
                    value = device.page()
                elif expression == 'window.frameIntegrityWitness()':
                    device.witness_calls += 1
                    device.requested = True
                    value = device.failure != 'witness-rejected'
                else:
                    assert expression == 'window.frameIntegrityFinish()'
                    device.finish_calls += 1
                    device.finished = True
                    value = device.failure != 'finish-rejected'
                return dict(result=dict(value=value))

            def close(self):
                device.closed += 1
                if device.failure == 'close-error':
                    raise OSError('Socket close failed')

        return Client()

    def page(self):
        self.page_reads += 1
        if not self.finished:
            self.frames += 2
        if self.requested and self.witness is None and self.failure != 'witness-missing':
            self.witness = dict(frame=self.frames-1, nonce=list(NONCE), checkedPixels=1945)
            if self.failure == 'witness-stale':
                self.witness['frame'] = self.frames-2
        frame = self.frames
        if self.finished and self.failure == 'finish-regress':
            frame -= 1
        state = dict(token='fresh-diagnostic-document', url=self.url, nonceHi=NONCE[0], nonceLo=NONCE[1],
            builds=1, lost=0, restored=0, frames=frame, frameID=frame,
            width=self.geometry.width, height=self.geometry.height-self.geometry.toolbar, dpr=1,
            renderer='Mali-G52', contextVersion=2, error='', finished=self.finished,
            witnesses=1 if self.witness else 0, witness=deepcopy(self.witness))
        if self.failure == 'initial-error':
            state['error'] = 'GL compile failure'
        if self.capture_calls:
            changes = {'context-change': {'builds': 2}, 'context-loss': {'lost': 1},
                'nonce-change': {'nonceLo': 1}, 'token-change': {'token': 'reloaded-token'},
                'dpr-change': {'dpr': 2}, 'viewport-change': {'height': 1},
                'software': {'renderer': 'softpipe'}, 'draw-error': {'error': 'GL draw failed'}}
            state.update(changes.get(self.failure, {}))
        if self.url == trial.FRAME_URL:
            self.before_frames = state['frames']
        return state

    def stats(self):
        self.calls.append(('stats', self.commits))
        if self.failure != 'no-commits':
            self.commits += 1
        self.frames += 1
        at = int(self.clock()*1e9)
        value = dict(commits=self.commits, sampled_ns=at, last_ns=at-1000,
            clock_errors=1 if self.failure == 'clock-error' else 0, clock_ticks=100,
            intervals_ns=[16666667], commit_total_ns=self.commits*1000, commit_max_ns=1000)
        if self.failure in ('stats-error', 'fence-count-error'):
            value['error' if self.failure == 'stats-error' else 'fence_errors'] = 1
        return value

    def capture(self, label):
        self.capture_calls += 1
        self.calls.append(('capture', label))
        if self.failure == 'capture-exception':
            raise OSError('Fence/cache-sync capture failure')
        if self.failure == 'callback-timeout':
            self.now += 91
        frame = self.frames
        if self.failure == 'out-of-bracket':
            frame += 200
        elif self.failure == 'stale':
            frame = self.before_frames-1
        elif self.failure == 'replayed' and self.capture_calls > 1:
            frame = 15
        image = raster(self.geometry, frame, nonce=(1, 2) if self.failure == 'stale-nonce' else NONCE,
                       mixed=self.failure == 'mixed')
        if self.failure == 'white':
            image.paste((255,)*3, (0, 0, *image.size))
        path = self.output / (label+'.png')
        if self.failure != 'missing-image':
            image.save(path)
        receipt = dict(source='retained_drm_scanout', plane=75, fb=400+self.capture_calls,
            serial=self.capture_calls, width=image.width, height=image.height,
            pitch=image.width*4, released=True)
        changes = {'lease-released': {'released': False}, 'lease-not-held': {'leased': False},
            'lease-source': {'source': 'unretained_readback'}, 'lease-token': {'serial': True},
            'lease-dimensions': {'width': image.width+1}, 'lease-pitch': {'pitch': 1},
            'lease-stale': {'serial': 1}, 'lease-error': {'error': 5}}
        receipt.update(changes.get(self.failure, {}))
        return receipt

    def renderer(self, shell, work, session, owner, mapping, expected):
        assert (work, session, owner, expected) == ('/work', SESSION, self.owner, 'gpu')
        return dict(session=SESSION, generation=2 if self.capture_calls and self.failure == 'renderer-generation' else 1,
            browser_pid=10, browser_birth='100',
            supervisor_pid=40, supervisor_birth='400', presentation_epoch=1,
            status='gpu-mali', miniapp_jsapi_observed=True)


class AdmissionTests(unittest.TestCase):
    def test_only_measured_serials_required_bools_and_owned_fixture(self):
        for profile, serial in trial.MEASURED.items():
            args = options(device_profile=profile, serial=serial)
            self.assertEqual(trial.scope(args), 'frame-integrity')
            self.assertIsNone(trial.validate_package(package(), args))
        for change in ({'serial': '7G12000010905426', 'device_profile': 'y07'},
                {'serial': 'MEB0400008900794'}, {'serial': 'phone'},
                {'gpu_actions': 1}, {'native_stock_gpu': False}, {'gpu_frame_integrity_actions': 1},
                {'fixture_directory': None}, {'fixture_directory': False}, {'fixture_directory': ''}):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                trial.scope(options(**change))

    def test_other_true_bools_and_nonbool_experiments_rejected(self):
        names = ('performance_actions', 'gpu_fault_actions', 'gpu_process_loss_actions',
            'gpu_kernel_reset_actions', 'diagnostic_stock_gpu', 'native_stock_passive_power',
            'media_actions', 'capture_frame_actions', 'session_actions', 'future_flag')
        for name in names:
            with self.subTest(name=name), self.assertRaises(AssertionError):
                trial.scope(options(**{name: True}))
        isolated = ('stock_gpu_owner', 'retained_gpu_ownership', 'remote_media_host',
            'browser_pm_mode', 'kernel_fault_tool', 'kernel_reset_tool', 'performance_stack_engine',
            'performance_stack_libc', 'y07_ime_language_reference', 'stats_iterator_kind',
            'native_stock_power_rounds', 'native_stock_home_rounds', 'media_actions', 'media_native_only',
            'diagnostic_stock_gpu', 'native_stock_passive_power', 'future_owner_path')
        for name in isolated:
            for value in ('devices', Path('/not-used'), 1):
                with self.subTest(name=name, value=value), self.assertRaises(AssertionError):
                    trial.scope(options(**{name: value}))
        self.assertEqual(trial.scope(options(future_flag=False, browser_pm_mode=None,
            native_stock_home_rounds=0, native_stock_power_rounds=0)), 'frame-integrity')

    def test_receipt_intent_is_strict_and_no_io_or_mutation(self):
        changes = [dict(appid='8001779591038449'), dict(gpu_mode='off'),
            dict(distribution_variant='cpu-clean'),
            dict(gpu_startup_override='required'), dict(diagnostic_gpu=True),
            dict(diagnostic_gpu_owner={}), dict(browser_pm_diagnostic={}),
            dict(diagnostic_timeout_seconds=600.0), dict(diagnostic_timeout_seconds=True)]
        for key in ('touch_trial', 'diagnostics', 'diagnostic_capture'):
            changes.extend({key: value} for value in (False, 1, None, 'true'))
        changes.extend(dict(test_url=url) for url in (trial.URL+'&gpu=1', trial.URL+'#',
            trial.URL.replace('127.0.0.1', 'localhost'), trial.URL.replace('gpu=1', '%67pu=1'),
            trial.URL.replace('http:', 'https:'), trial.FRAME_URL, trial.URL+'&unknown='))
        for change in changes:
            with self.subTest(change=change), self.assertRaises(AssertionError):
                trial.validate_package(package(**change), options())
        args, receipt = options(), package()
        before = deepcopy((vars(args), receipt))
        with patch('socket.socket', side_effect=AssertionError('No network')), \
                patch('subprocess.Popen', side_effect=AssertionError('No process')), \
                patch('builtins.open', side_effect=AssertionError('No file reads')):
            trial.validate_package(receipt, args)
        self.assertEqual((vars(args), receipt), before)


class NavigationDevice(Device):
    """Real orchestrator boundary faults, including non-atomic CDP snapshots."""
    def __init__(self, output, scenario):
        super().__init__(output)
        self.scenario, self.transitions = scenario, []
        self.transition_reads, self.cleanup_scope_reads = 0, 0
        self.overran = False

    def get_json(self, endpoint):
        rows = super().get_json(endpoint)
        if self.transitions:
            rows[0]['url'] = self.transitions[0][0]
        return rows

    def client(self, socket):
        inner, device = super().client(socket), self

        class Client:
            def call(self, method, params):
                if method == 'Page.getFrameTree' and device.transitions:
                    _, url, loader, frame = device.transitions.pop(0)
                    device.transition_reads += 1
                    if device.scenario == 'late-pending-snapshot':
                        device.now += 61
                    return dict(frameTree=dict(frame=dict(id=frame, url=url, loaderId=loader)))
                if (method == 'Page.navigate' and len(device.navigations) == 1 and
                        device.scenario == 'return-raise-before'):
                    device.navigations.append(params['url'])
                    raise RuntimeError('Return callback failed before receipt')
                if method == 'Page.navigate' and not device.navigations:
                    if device.scenario in ('raise-before', 'error-before', 'unknown-before'):
                        device.navigations.append(params['url'])
                        if device.scenario == 'unknown-before':
                            device.loader = 'unknown-loader'
                        if device.scenario == 'error-before':
                            return dict(errorText='net::ERR_ABORTED')
                        raise RuntimeError('Navigation callback failed before receipt')
                    reply = inner.call(method, params)
                    if device.scenario in ('raise-after', 'foreign-after'):
                        if device.scenario == 'foreign-after':
                            device.url = 'https://foreign.invalid/'
                        raise RuntimeError('Navigation callback failed after commit without receipt')
                    if device.scenario == 'late-navigation':
                        device.now += 61
                    if device.scenario == 'mixed-transition':
                        device.transitions = [
                            (trial.URL, trial.FRAME_URL, 'diagnostic', 'main-frame'),
                            (trial.FRAME_URL, trial.URL, 'ordinary-before', 'main-frame'),
                            (trial.FRAME_URL, trial.FRAME_URL, 'diagnostic', 'main-frame')]
                    elif device.scenario == 'foreign-transition':
                        # An old list URL must not hide a foreign frame ID/URL.
                        device.transitions = [(trial.URL, 'https://foreign.invalid/',
                                               'ordinary-before', 'foreign-frame')]
                    elif device.scenario == 'unknown-transition':
                        device.transitions = [(trial.FRAME_URL, trial.FRAME_URL,
                                               'unacknowledged-loader', 'main-frame')]
                    elif device.scenario == 'late-pending-snapshot':
                        device.transitions = [(trial.FRAME_URL, trial.FRAME_URL,
                                               'diagnostic', 'main-frame')]
                    return reply
                return inner.call(method, params)

            def close(self):
                inner.close()

        return Client()

    def capture(self, label):
        result = super().capture(label)
        if self.scenario.startswith('overrun-'):
            self.overran = True
            self.now += 91 if self.scenario == 'overrun-total' else 61
            if self.scenario == 'overrun-foreign':
                self.failure = 'session-change'
        return result

    def scope(self, mode):
        return super().scope(mode)

    def shell(self, command):
        if self.overran and command.startswith('cat /proc/'):
            self.cleanup_scope_reads += 1  # Historical test field: now lightweight identity RPCs.
            if self.scenario == 'overrun-cleanup':
                self.now += 31
        return super().shell(command)


class PendingUrlDevice(Device):
    """Replay the actual Y02 blank-list-URL snapshot, with strict native gates."""
    def __init__(self, output, snapshots=None, repeat=False, blank_on_return=False):
        super().__init__(output)
        row = Y02_EMPTY_PENDING
        self.target_id, self.socket_url = row['page']['id'], row['page']['webSocketDebuggerUrl']
        self.frame_id, self.diagnostic_loader = row['frame']['id'], row['frame']['loaderId']
        self.queue, self.repeat, self.blank_on_return = [], repeat, blank_on_return
        self.snapshots = deepcopy(snapshots if snapshots is not None else [row])
        self.replayed = []

    def get_json(self, endpoint):
        rows = super().get_json(endpoint)
        if self.queue:
            rows[0] = deepcopy(self.queue[0]['page'])
        return rows

    def inject(self, command):
        self.calls.append(('inject', command))
        return super().inject(command)

    def client(self, socket):
        inner, device = super().client(socket), self

        class Client:
            def call(self, method, params):
                if method == 'Page.getFrameTree' and device.queue:
                    row = device.queue[0] if device.repeat else device.queue.pop(0)
                    device.replayed.append(deepcopy(row))
                    device.calls.append(('pending-snapshot', deepcopy(row)))
                    return dict(frameTree=dict(frame=deepcopy(row['frame'])))
                reply = inner.call(method, params)
                if method == 'Page.navigate' and params['url'] == trial.FRAME_URL:
                    device.queue = deepcopy(device.snapshots)
                elif method == 'Page.navigate' and device.blank_on_return:
                    row = deepcopy(Y02_EMPTY_PENDING)
                    row['frame'].update(url=trial.URL, loaderId=reply['loaderId'])
                    device.queue = [row]
                return reply

            def close(self):
                inner.close()

        return Client()


class RpcCostDevice(Device):
    """Deterministic equal-per-RPC cost model, not measured device latency."""
    def __init__(self, output, boundary_failure=None):
        super().__init__(output)
        self.boundary_failure, self.rpc_count = boundary_failure, 0

    def shell(self, command):
        self.now += .04
        self.rpc_count += 1
        return super().shell(command)

    def scope(self, mode):
        # Model 115 mapping/memory RPCs at the same .04s each as lightweight
        # stat/exe RPCs. Neither version receives a faster boundary sampler.
        self.now += 115*.04
        self.rpc_count += 115
        value = super().scope(mode)
        if self.scope_calls == 1 and self.boundary_failure == 'initial-io':
            raise OSError('Initial maps observation failed')
        if self.scope_calls == 1 and self.boundary_failure == 'initial-mali':
            value['processes'][0]['mali_maps'] = [RUNTIME+'/gpu/mali/lib/libmali.so']
        if self.scope_calls == 2:
            if self.boundary_failure == 'io':
                raise OSError('Final maps observation failed')
            if self.boundary_failure == 'mali':
                value['processes'][0]['mali_maps'] = [RUNTIME+'/gpu/mali/lib/libmali.so']
            elif self.boundary_failure == 'missing-mali':
                value['processes'][1]['mali_maps'] = []
            elif self.boundary_failure == 'pid':
                value['processes'][1]['pid'] += 100
        return value


class OrchestratorTests(unittest.TestCase):
    def run_trial(self, device, evidence, mode='native'):
        with patch.object(trial, 'get_json', side_effect=device.get_json), \
                patch.object(trial, 'Client', side_effect=device.client), \
                patch.object(trial, 'observe_renderer', side_effect=device.renderer), \
                patch.object(trial.time, 'monotonic', side_effect=device.clock), \
                patch.object(trial.time, 'sleep', side_effect=device.sleep):
            return trial.run_checks('endpoint', trial.URL, device.shell, device.inject,
                '/work', RUNTIME, device.owner, SESSION, evidence, device.capture,
                device.scope, device.guard, device.geometry, device.output, device.stats, mode)

    def test_actual_orchestrator_and_real_decoder_in_all_directions_both_skus(self):
        for serial, width, height, crop in (
                ('MEB0400008900794', 960, 266, (113, 378, 0, 960)),
                ('MEA2300009007113', 936, 280, (0, 279, 0, 935))):
            for mode, size, rotation in (('native', (width, height), 270),
                    ('rotate90', (height, width), 0), ('rotate180', (width, height), 90),
                    ('rotate270', (height, width), 180)):
                with self.subTest(serial=serial, mode=mode), tempfile.TemporaryDirectory() as directory:
                    device = Device(Path(directory), ProfileGeometry(*size, rotation, crop), serial)
                    evidence = {}
                    result = self.run_trial(device, evidence, mode)
                    self.assertTrue(result['verified'] and result['returned'])
                    self.assertIs(result, evidence['gpu_frame_integrity_checks'][0])
                    self.assertEqual(device.navigations, [trial.FRAME_URL, trial.URL])
                    self.assertEqual(device.capture_calls, 6)
                    self.assertEqual((device.witness_calls, device.finish_calls, device.closed), (1, 1, 1))
                    self.assertEqual(device.auto_hide, '1')
                    self.assertFalse(result['retained_context_recovery_claimed'])
                    self.assertTrue(result['diagnostic_document_is_new'])
                    self.assertEqual(result['ordinary_returned']['result']['clicks'], ['tl'])
                    self.assertLess(result['elapsed_seconds'], 90)
                    self.assertEqual(len(list(Path(directory).glob('*.png'))), 6)
                    for sample in result['samples']:
                        self.assertTrue(sample['verified'] and sample['lease']['leased'] and sample['lease']['released'])
                        self.assertGreaterEqual(sample['completed']['commits'], sample['stats'][0]['commits']+2)
                        self.assertLessEqual(sample['before']['frames'], sample['decoded']['frame'])
                        self.assertLessEqual(sample['decoded']['frame'], sample['after']['frames'])
                        self.assertEqual(len(sample['decoded']['points']), 1945)
                    # The full evidence, including failed-attempt fields, is JSON-reportable.
                    json.dumps(evidence)

    def test_pixels_fail_once_without_relaxed_brackets_or_replacement_capture(self):
        for failure in ('out-of-bracket', 'stale', 'mixed', 'white', 'stale-nonce', 'missing-image'):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as directory:
                device, evidence = Device(Path(directory), failure=failure), {}
                with self.assertRaises((AssertionError, FileNotFoundError)):
                    self.run_trial(device, evidence)
                result = evidence['gpu_frame_integrity_checks'][0]
                self.assertFalse(result['verified'])
                self.assertEqual(device.capture_calls, 1)
                self.assertEqual(device.witness_calls, 0)
                self.assertIn('before', result['samples'][0])
                self.assertIn('after', result['samples'][0])
                self.assertFalse(result['samples'][0]['verified'])
                self.assertEqual(device.closed, 1)

    def test_changed_session_owner_context_target_or_fence_never_becomes_pass(self):
        failures = ('session-change', 'owner-change', 'browser-change', 'gpu-change', 'weston-change',
            'guard-error', 'cpu-fallback', 'mali-leak', 'target-change', 'extra-target', 'reload',
            'context-change', 'context-loss', 'nonce-change', 'token-change', 'dpr-change',
            'viewport-change', 'software', 'draw-error', 'js-error', 'fence-error', 'log-truncated')
        for failure in failures:
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as directory:
                device, evidence = Device(Path(directory), failure=failure), {}
                with self.assertRaises((AssertionError, ValueError)):
                    self.run_trial(device, evidence)
                result = evidence['gpu_frame_integrity_checks'][0]
                self.assertFalse(result['verified'])
                self.assertEqual(device.capture_calls, 6 if failure == 'mali-leak' else 1)
                self.assertIn('error', result)
                self.assertEqual(device.closed, 1)
                if failure in ('session-change', 'owner-change', 'browser-change', 'gpu-change',
                        'weston-change', 'guard-error', 'target-change', 'extra-target', 'reload'):
                    self.assertEqual(device.navigations, [trial.FRAME_URL])
                    self.assertIn('return_error', result)

    def test_lease_errors_missing_completion_and_callback_error_are_not_retried(self):
        for failure in ('lease-released', 'lease-not-held', 'lease-source', 'lease-token',
                'lease-dimensions', 'lease-pitch', 'capture-exception', 'callback-timeout',
                'lease-stale', 'lease-error', 'no-commits', 'clock-error', 'stats-error', 'fence-count-error'):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as directory:
                device, evidence = Device(Path(directory), failure=failure), {}
                with self.assertRaises((AssertionError, OSError)):
                    self.run_trial(device, evidence)
                result = evidence['gpu_frame_integrity_checks'][0]
                self.assertFalse(result['verified'])
                self.assertLessEqual(device.capture_calls, 2 if failure == 'lease-stale' else 1)
                self.assertEqual(device.witness_calls, 0)
                self.assertEqual(device.closed, 1)
                if failure == 'callback-timeout':
                    self.assertIn('capture', result['samples'][0])

    def test_replayed_second_frame_keeps_first_success_and_fails_without_retry(self):
        with tempfile.TemporaryDirectory() as directory:
            device, evidence = Device(Path(directory), failure='replayed'), {}
            with self.assertRaisesRegex(AssertionError, 'Stale'):
                self.run_trial(device, evidence)
            result = evidence['gpu_frame_integrity_checks'][0]
            self.assertFalse(result['verified'])
            self.assertEqual(device.capture_calls, 2)
            self.assertTrue(result['samples'][0]['verified'])
            self.assertFalse(result['samples'][1]['verified'])

    def test_real_decoder_gets_the_unchanged_before_lower_bound_each_time(self):
        calls = []
        real = trial.check_capture
        def decode(image, geometry, before, after, previous):
            calls.append((before, before['frames'], after, previous))
            return real(image, geometry, before, after, previous)
        with tempfile.TemporaryDirectory() as directory:
            device, evidence = Device(Path(directory)), {}
            with patch.object(trial, 'check_capture', side_effect=decode):
                result = self.run_trial(device, evidence)
            self.assertEqual(len(calls), 6)
            for sample, (before, lower, after, previous) in zip(result['samples'], calls):
                self.assertIs(before, sample['before'])
                self.assertIs(after, sample['after'])
                self.assertEqual(lower, sample['before']['frames'])
                if sample['index']:
                    self.assertIs(previous, result['samples'][sample['index']-1]['decoded'])
            self.assertNotIn('Page.reload', [call[0] for call in device.calls])

    def test_return_or_close_errors_cannot_turn_completed_sampling_into_pass(self):
        for failure in ('untrusted-return', 'close-error', 'renderer-generation'):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as directory:
                device, evidence = Device(Path(directory), failure=failure), {}
                with self.assertRaises((AssertionError, OSError)):
                    self.run_trial(device, evidence)
                result = evidence['gpu_frame_integrity_checks'][0]
                self.assertFalse(result['verified'])
                self.assertEqual(device.capture_calls, 6)
                self.assertEqual(device.navigations, [trial.FRAME_URL, trial.URL])
                self.assertEqual(device.closed, 1)
                self.assertIn({'untrusted-return': 'return_error', 'close-error': 'close_error',
                    'renderer-generation': 'error'}[failure], result)

    def test_initial_ui_failure_cannot_start_diagnostic_or_rewrite_preferences(self):
        with tempfile.TemporaryDirectory() as directory:
            device, evidence = Device(Path(directory), failure='ui-no-effect'), {}
            with self.assertRaises(AssertionError):
                self.run_trial(device, evidence)
            self.assertEqual(device.navigations, [])
            self.assertEqual(device.capture_calls, 0)
            self.assertEqual(device.auto_hide, '1')
            self.assertFalse(evidence['gpu_frame_integrity_checks'][0]['verified'])

    def test_explicit_witness_and_finish_failures_do_not_publish_success(self):
        for failure in ('witness-stale', 'witness-missing', 'witness-rejected', 'finish-rejected', 'finish-regress'):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as directory:
                device, evidence = Device(Path(directory), failure=failure), {}
                with self.assertRaises(AssertionError):
                    self.run_trial(device, evidence)
                self.assertFalse(evidence['gpu_frame_integrity_checks'][0]['verified'])
                self.assertEqual(device.capture_calls, 6)
                self.assertEqual(device.witness_calls, 1)
                self.assertLessEqual(device.finish_calls, 1)

    def test_initial_error_fails_fast_and_existing_capture_is_not_overwritten(self):
        for failure in ('initial-error', 'existing-file'):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as directory:
                device, evidence = Device(Path(directory), failure=failure), {}
                path = Path(directory) / 'gpu-frame-integrity-native-1.png'
                if failure == 'existing-file':
                    path.write_bytes(b'preserve prior evidence')
                with self.assertRaises(AssertionError):
                    self.run_trial(device, evidence)
                self.assertEqual(device.capture_calls, 0)
                self.assertFalse(evidence['gpu_frame_integrity_checks'][0]['verified'])
                if failure == 'initial-error':
                    self.assertEqual(device.page_reads, 1)
                else:
                    self.assertEqual(path.read_bytes(), b'preserve prior evidence')

    def test_preexisting_fixed_toolbar_needs_no_toggle_and_is_preserved(self):
        with tempfile.TemporaryDirectory() as directory:
            device, evidence = Device(Path(directory), auto_hide='0'), {}
            self.run_trial(device, evidence)
            self.assertEqual(len(device.injections), 1)  # Only the trusted return click.
            self.assertEqual(device.auto_hide, '0')

    def test_unmeasured_geometry_is_rejected_before_io(self):
        for geometry, serial, mode in ((ProfileGeometry(568, 1210, 180), '7G12000010905426', 'native'),
                (ProfileGeometry(936, 280, 0, (0, 279, 0, 935)), 'MEA2300009007113', 'native'),
                (ProfileGeometry(936, 280, 270, (0, 280, 0, 936)), 'MEA2300009007113', 'native')):
            with tempfile.TemporaryDirectory() as directory:
                device, evidence = Device(Path(directory), geometry, serial), {}
                with self.assertRaises(AssertionError):
                    self.run_trial(device, evidence, mode)
                self.assertEqual(device.calls, [])
                self.assertEqual(device.navigations, [])

    def test_y02_evdev_maxima_are_not_dimensions_in_any_direction(self):
        for mode, width, height, rotation in (('native', 936, 280, 270),
                ('rotate90', 280, 936, 0), ('rotate180', 936, 280, 90), ('rotate270', 280, 936, 180)):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as directory:
                device = Device(Path(directory), ProfileGeometry(width, height, rotation, (0, 280, 0, 936)))
                with self.assertRaises(AssertionError):
                    self.run_trial(device, {}, mode)
                self.assertEqual(device.calls, [])
                self.assertEqual(device.navigations, [])

    def test_navigation_failure_still_on_original_document_restores_ui(self):
        for scenario in ('raise-before', 'error-before'):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as directory:
                device, evidence = NavigationDevice(Path(directory), scenario), {}
                with self.assertRaises((AssertionError, RuntimeError)):
                    self.run_trial(device, evidence)
                result = evidence['gpu_frame_integrity_checks'][0]
                self.assertEqual(device.auto_hide, '1')
                self.assertTrue(result['toolbar_auto_hide_restored'])
                self.assertFalse(result['verified'])
                self.assertEqual(device.navigations, [trial.FRAME_URL])
                self.assertEqual(device.capture_calls, 0)

    def test_unknown_or_foreign_document_after_failed_navigation_gets_no_ui_input(self):
        for scenario in ('raise-after', 'foreign-after', 'unknown-before', 'foreign-transition', 'unknown-transition'):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as directory:
                device, evidence = NavigationDevice(Path(directory), scenario), {}
                with self.assertRaises((AssertionError, RuntimeError)):
                    self.run_trial(device, evidence)
                self.assertEqual(device.auto_hide, '0')
                self.assertEqual(len(device.injections), 5)  # Initial UI only.
                self.assertEqual(device.navigations, [trial.FRAME_URL])
                self.assertFalse(evidence['gpu_frame_integrity_checks'][0]['verified'])

    def test_only_expected_non_atomic_pending_snapshots_are_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            device, evidence = NavigationDevice(Path(directory), 'mixed-transition'), {}
            result = self.run_trial(device, evidence)
            self.assertTrue(result['verified'])
            self.assertEqual(device.transition_reads, 3)
            self.assertEqual(device.capture_calls, 6)
            self.assertEqual(device.navigations, [trial.FRAME_URL, trial.URL])
            snapshots = result['navigation_attempts'][0]['snapshots']
            self.assertGreaterEqual(len(snapshots), 4)
            for snapshot in snapshots[-2:]:
                self.assertEqual(snapshot['page']['url'], trial.FRAME_URL)
                self.assertEqual(snapshot['frame']['url'], trial.FRAME_URL)
                self.assertEqual(snapshot['frame']['loaderId'], 'diagnostic')

    def test_active_deadline_reserves_cleanup_and_late_callback_is_still_failure(self):
        for scenario in ('overrun-active', 'overrun-total'):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as directory:
                device, evidence = NavigationDevice(Path(directory), scenario), {}
                with self.assertRaisesRegex(AssertionError, 'deadline'):
                    self.run_trial(device, evidence)
                result = evidence['gpu_frame_integrity_checks'][0]
                self.assertFalse(result['verified'])
                self.assertEqual(device.capture_calls, 1)
                self.assertIn('capture', result['samples'][0])
                self.assertGreater(device.cleanup_scope_reads, 0)
                self.assertEqual(device.navigations, [trial.FRAME_URL, trial.URL])
                self.assertEqual(device.auto_hide, '1')
                self.assertTrue(result['toolbar_auto_hide_restored'])
                self.assertTrue(result['active_deadline_exceeded'])
                self.assertTrue(result['cleanup']['completed'])
                self.assertLess(result['elapsed_seconds'], result['cleanup']['deadline_seconds'])
                if scenario == 'overrun-total':
                    self.assertTrue(result['total_deadline_exceeded'])
                    self.assertTrue(result['cleanup']['emergency_after_total_deadline'])
                else:
                    self.assertFalse(result['cleanup']['emergency_after_total_deadline'])
                    self.assertLess(result['elapsed_seconds'], 90)

    def test_cleanup_does_not_bypass_identity_or_extend_its_own_budget(self):
        for scenario in ('overrun-foreign', 'overrun-cleanup'):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as directory:
                device, evidence = NavigationDevice(Path(directory), scenario), {}
                with self.assertRaises(AssertionError):
                    self.run_trial(device, evidence)
                result = evidence['gpu_frame_integrity_checks'][0]
                self.assertFalse(result['verified'])
                self.assertEqual(device.capture_calls, 1)
                self.assertEqual(device.navigations, [trial.FRAME_URL])
                self.assertEqual(len(device.injections), 5)
                self.assertEqual(device.auto_hide, '0')
                self.assertIn('return_error', result)
                if scenario == 'overrun-cleanup':
                    self.assertTrue(result['cleanup_deadline_exceeded'])
                    self.assertEqual(device.cleanup_scope_reads, 1)

    def test_late_navigation_receipt_is_retained_but_never_admitted_as_success(self):
        for scenario in ('late-navigation', 'late-pending-snapshot'):
            with self.subTest(scenario=scenario), tempfile.TemporaryDirectory() as directory:
                device, evidence = NavigationDevice(Path(directory), scenario), {}
                with self.assertRaisesRegex(AssertionError, 'active deadline'):
                    self.run_trial(device, evidence)
                result = evidence['gpu_frame_integrity_checks'][0]
                self.assertFalse(result['verified'])
                self.assertEqual(device.capture_calls, 0)
                self.assertIn('reply', result['navigation_attempts'][0])
                self.assertTrue(result['navigation_attempts'][0]['confirmed_during_cleanup'])
                self.assertEqual(device.navigations, [trial.FRAME_URL, trial.URL])
                self.assertEqual(device.auto_hide, '1')

    def test_failed_return_is_not_retried_and_known_document_allows_settings_cleanup(self):
        with tempfile.TemporaryDirectory() as directory:
            device, evidence = NavigationDevice(Path(directory), 'return-raise-before'), {}
            with self.assertRaisesRegex(RuntimeError, 'Return callback failed'):
                self.run_trial(device, evidence)
            result = evidence['gpu_frame_integrity_checks'][0]
            self.assertFalse(result['verified'])
            self.assertFalse(result['returned'])
            self.assertEqual(device.capture_calls, 6)
            self.assertEqual(device.auto_hide, '1')
            self.assertTrue(result['toolbar_auto_hide_restored'])
            self.assertEqual(device.navigations, [trial.FRAME_URL, trial.URL])

    def test_foreign_confirmed_snapshot_is_latched_even_if_next_read_looks_known(self):
        with tempfile.TemporaryDirectory() as directory:
            device, evidence = NavigationDevice(Path(directory), 'ordinary'), {}
            capture = device.capture
            def foreign_once(label):
                reply = capture(label)
                device.transitions = [(trial.FRAME_URL, trial.FRAME_URL, 'foreign-loader', 'main-frame')]
                return reply
            device.capture = foreign_once
            with self.assertRaisesRegex(AssertionError, 'Document reloaded'):
                self.run_trial(device, evidence)
            result = evidence['gpu_frame_integrity_checks'][0]
            self.assertTrue(result['unsafe_document_observed'])
            self.assertEqual(device.capture_calls, 1)
            self.assertEqual(len(device.injections), 5)
            self.assertEqual(device.navigations, [trial.FRAME_URL])
            self.assertFalse(result['verified'])

    def test_actual_y02_empty_pending_url_waits_for_two_complete_new_snapshots(self):
        blank = deepcopy(Y02_EMPTY_PENDING)
        complete = deepcopy(blank)
        complete['page']['url'] = trial.FRAME_URL
        # A blank snapshot between complete ones must reset the confirmation.
        with tempfile.TemporaryDirectory() as directory:
            device = PendingUrlDevice(Path(directory), [blank, complete, blank, complete, complete],
                blank_on_return=True)
            evidence = {}
            result = self.run_trial(device, evidence)
            self.assertTrue(result['verified'])
            self.assertEqual(device.capture_calls, 6)
            self.assertEqual(device.navigations, [trial.FRAME_URL, trial.URL])
            snapshots = result['navigation_attempts'][0]['snapshots']
            self.assertEqual(len(snapshots), 5)
            self.assertEqual(snapshots[0], Y02_EMPTY_PENDING)
            self.assertEqual(snapshots[-2:], [complete, complete])
            self.assertEqual(device.auto_hide, '1')
            # The actual orchestration must not evaluate/inject while unready.
            events = device.calls
            first = next(i for i, call in enumerate(events) if call[0] == 'Page.navigate')
            fifth = [i for i, call in enumerate(events) if call[0] == 'pending-snapshot'][4]
            self.assertNotIn('Runtime.evaluate', [call[0] for call in events[first+1:fifth+1]])
            self.assertNotIn('inject', [call[0] for call in events[first+1:fifth+1]])

    def test_empty_target_url_with_known_old_frame_is_unready_not_old_confirmation(self):
        blank = deepcopy(Y02_EMPTY_PENDING)
        blank['frame'].update(url=trial.URL, loaderId='ordinary-before')
        with tempfile.TemporaryDirectory() as directory:
            device, evidence = PendingUrlDevice(Path(directory), [blank]), {}
            result = self.run_trial(device, evidence)
            self.assertTrue(result['verified'])
            snapshots = result['navigation_attempts'][0]['snapshots']
            self.assertEqual(len(snapshots), 3)
            self.assertEqual(snapshots[0], blank)
            self.assertTrue(all(row['page']['url'] == row['frame']['url'] == trial.FRAME_URL
                for row in snapshots[-2:]))

    def test_empty_pending_url_is_bounded_and_not_confirmation_or_foreign(self):
        with tempfile.TemporaryDirectory() as directory:
            device, evidence = PendingUrlDevice(Path(directory), repeat=True), {}
            with self.assertRaisesRegex(AssertionError, 'did not settle'):
                self.run_trial(device, evidence)
            result = evidence['gpu_frame_integrity_checks'][0]
            self.assertFalse(result['verified'])
            self.assertFalse(result['diagnostic_entered'])
            self.assertFalse(result.get('unsafe_document_observed', False))
            self.assertEqual(device.capture_calls, 0)
            self.assertEqual(device.navigations, [trial.FRAME_URL])
            self.assertEqual(len(device.injections), 5)
            self.assertLess(result['elapsed_seconds'], 30)

    def test_blank_url_cannot_hide_unknown_frames_targets_none_or_foreign_url(self):
        changes = [('page', 'url', None), ('page', 'url', 'https://foreign.invalid/'),
            ('page', 'url', ' '), ('page', 'id', 'foreign-target'),
            ('page', 'webSocketDebuggerUrl', 'ws://foreign'),
            ('frame', 'id', 'foreign-frame'), ('frame', 'loaderId', 'unknown-loader'),
            ('frame', 'url', 'https://foreign.invalid/')]
        for section, key, value in changes:
            with self.subTest(section=section, key=key, value=value), tempfile.TemporaryDirectory() as directory:
                row = deepcopy(Y02_EMPTY_PENDING)
                row[section][key] = value
                device, evidence = PendingUrlDevice(Path(directory), [row]), {}
                with self.assertRaises(AssertionError):
                    self.run_trial(device, evidence)
                result = evidence['gpu_frame_integrity_checks'][0]
                self.assertTrue(result['unsafe_document_observed'])
                self.assertFalse(result['verified'])
                self.assertEqual(device.capture_calls, 0)
                self.assertEqual(len(device.injections), 5)
                self.assertEqual(device.navigations, [trial.FRAME_URL])

    def test_confirmed_document_blank_target_url_still_fails_without_cleanup_input(self):
        with tempfile.TemporaryDirectory() as directory:
            device, evidence = PendingUrlDevice(Path(directory)), {}
            capture = device.capture
            def blank_after_commit(label):
                reply = capture(label)
                device.queue = [deepcopy(Y02_EMPTY_PENDING)]
                return reply
            device.capture = blank_after_commit
            with self.assertRaisesRegex(AssertionError, 'Unexpected navigation'):
                self.run_trial(device, evidence)
            result = evidence['gpu_frame_integrity_checks'][0]
            self.assertTrue(result['unsafe_document_observed'])
            self.assertFalse(result['verified'])
            self.assertEqual(device.capture_calls, 1)
            self.assertEqual(device.navigations, [trial.FRAME_URL])
            self.assertEqual(len(device.injections), 5)

    def test_equal_rpc_cost_six_samples_fit_budget_with_only_two_full_map_boundaries(self):
        with tempfile.TemporaryDirectory() as directory:
            device, evidence = RpcCostDevice(Path(directory)), {}
            with patch.object(trial, 'check_processes', wraps=check_processes) as light_calls, \
                    patch.object(trial, 'validate_scope', wraps=trial.validate_scope) as full_validation:
                result = self.run_trial(device, evidence)
            self.assertTrue(result['verified'])
            self.assertEqual(device.capture_calls, 6)
            self.assertEqual(device.scope_calls, 2)
            self.assertLess(result['cleanup']['started_seconds'], 60)
            self.assertLess(result['elapsed_seconds'], 90)
            self.assertTrue(result['toolbar_auto_hide_restored'])
            full = [row for row in result['identities'] if 'scope' in row]
            light = [row for row in result['identities'] if 'process_identity' in row]
            self.assertEqual(len(full), 2)
            self.assertGreaterEqual(len(light), 12)  # Every capture still has both checks.
            self.assertEqual(light_calls.call_count, len(light))
            self.assertEqual(full_validation.call_count, 2)
            self.assertTrue(all(row['process_identity']['verified'] and
                row['process_identity']['maps_verified'] is False for row in light))
            for role, (pid, birth) in device.core.items():
                if role in ('browser', 'gpu', 'weston'):
                    self.assertTrue(all(row['process_identity']['processes'][role]['pid'] == pid and
                        row['process_identity']['processes'][role]['birth'] == birth for row in light))

    def test_initial_full_maps_failure_never_reaches_ui_or_pixels(self):
        for failure in ('initial-io', 'initial-mali'):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as directory:
                device, evidence = RpcCostDevice(Path(directory), failure), {}
                with self.assertRaises((OSError, ValueError)):
                    self.run_trial(device, evidence)
                result = evidence['gpu_frame_integrity_checks'][0]
                self.assertFalse(result['verified'])
                self.assertEqual(device.scope_calls, 1)
                self.assertEqual(device.injections, [])
                self.assertEqual(device.navigations, [])
                self.assertEqual(device.capture_calls, 0)

    def test_final_full_maps_failure_rejects_even_six_passed_images(self):
        for failure in ('io', 'mali', 'missing-mali', 'pid'):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as directory:
                device, evidence = RpcCostDevice(Path(directory), failure), {}
                with self.assertRaises((AssertionError, ValueError, OSError)):
                    self.run_trial(device, evidence)
                result = evidence['gpu_frame_integrity_checks'][0]
                self.assertFalse(result['verified'])
                self.assertEqual(device.capture_calls, 6)
                self.assertEqual(device.scope_calls, 2)
                self.assertTrue(all(row['verified'] for row in result['samples']))
                self.assertNotIn('sampling_complete', result)

    def test_light_identity_uses_real_shared_birth_exe_and_liveness_checks(self):
        for role in ('browser', 'gpu', 'weston'):
            for kind in ('change', 'birth-race', 'exe-change', 'stopped'):
                with self.subTest(role=role, kind=kind), tempfile.TemporaryDirectory() as directory:
                    device, evidence = Device(Path(directory), failure=role+'-'+kind), {}
                    with self.assertRaises(AssertionError):
                        self.run_trial(device, evidence)
                    result = evidence['gpu_frame_integrity_checks'][0]
                    self.assertFalse(result['verified'])
                    self.assertEqual(device.capture_calls, 1)
                    self.assertEqual(device.scope_calls, 1)
                    self.assertEqual(device.navigations, [trial.FRAME_URL])
                    self.assertEqual(len(device.injections), 5)

    def test_shared_identity_runtime_boundary_is_not_relaxed_for_mocks(self):
        before = dict(processes=[dict(role=role, pid=pid, birth=birth)
            for role, (pid, birth) in dict(browser=(10, '100'), gpu=(11, '110'), weston=(12, '120')).items()])
        for runtime in ('/runtime', '/userdisk/../runtime'):
            with self.subTest(runtime=runtime), patch('builtins.open', side_effect=AssertionError('No files')):
                def no_shell(command):
                    self.fail('Invalid runtime reached shell: '+command)
                with self.assertRaises(AssertionError):
                    check_processes(no_shell, runtime, before)


if __name__ == '__main__':
    unittest.main()
