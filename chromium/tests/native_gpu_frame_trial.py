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
"""Isolated, bounded sampled-FB consistency trial; never a performance claim.

The caller admits/verifies the archive, owns the fixture server and calls this
after each direction's normal geometry/input checks. ``inject`` accepts the raw
command strings used by SettingsControls. ``capture(label)`` must save the new
output/label.png and return the real pen_drm_capture receipt; ``frame_stats``
returns completed KMS statistics, not submitted-frame counts. ``scope('scoped')``
must collect live mappings. No ADB, build or test is started by importing this
module. Only run_checks performs IO through these explicitly supplied boundaries.
"""
from copy import deepcopy
import hashlib
from pathlib import Path
import re
import shlex
import time

from cdp_client import Client, get_json
from collect_gpu_scope import validate as validate_scope
from native_browser_pm_transport import check_processes
from native_gpu_frame_integrity import check_capture, validate_page
from native_renderer_evidence import observe_renderer
from native_settings_controls import SettingsControls


URL = 'http://127.0.0.1:49153/rotation-seat.html?gpu=1'
FRAME_URL = 'http://127.0.0.1:49153/gpu-frame-integrity.html'
MEASURED = {'x7-landscape': 'MEB0400008900794', 'y02': 'MEA2300009007113'}


def scope(args):
    """Pure intent admission; not archive, module, fixture-content or ABI proof."""
    profile = getattr(args, 'device_profile', None)
    assert profile in MEASURED and MEASURED[profile] == getattr(args, 'serial', None), \
        'Frame integrity requires measured Orange/Y02 serial/profile'
    required = {'native_stock_gpu', 'gpu_actions', 'gpu_frame_integrity_actions'}
    assert all(getattr(args, name, None) is True for name in required)
    fixture = getattr(args, 'fixture_directory', None)
    assert isinstance(fixture, (str, Path)) and str(fixture).strip(), 'Owned fixture directory required'
    isolated = {'stock_gpu_owner', 'retained_gpu_ownership', 'remote_media_host',
        'browser_pm_mode', 'kernel_fault_tool', 'kernel_reset_tool',
        'performance_stack_engine', 'performance_stack_libc',
        'y07_ime_language_reference', 'stats_iterator_kind', 'diagnostic_stock_gpu',
        'native_stock_passive_power'}
    for name, value in vars(args).items():
        if name in required:
            continue
        if type(value) is bool:
            assert not value, 'Frame integrity cannot overlap flag: ' + name
        elif name in ('native_stock_power_rounds', 'native_stock_home_rounds'):
            assert type(value) is int and value == 0, 'Lifecycle rounds are isolated'
        elif (name in isolated or name.endswith(('_actions', '_trace')) or
              any(part in name for part in ('ownership', 'owner', 'fault', 'browser_pm', 'media'))):
            assert value is None or (type(value) is str and value == ''), \
                'Non-boolean experiment input is isolated: ' + name
    return 'frame-integrity'


def validate_package(receipt, args):
    """Require the ordinary GPU test package, without importing any old data."""
    scope(args)
    assert receipt.get('appid') == '8001237796221269' and receipt.get('gpu_mode') == 'auto'
    assert receipt.get('distribution_variant') == 'gpu-private'
    assert all(receipt.get(key) is True for key in ('diagnostics', 'diagnostic_capture', 'touch_trial'))
    assert receipt.get('gpu_startup_override', '') == ''
    assert receipt.get('diagnostic_gpu', False) is False and 'diagnostic_gpu_owner' not in receipt
    assert 'browser_pm_diagnostic' not in receipt
    assert type(receipt.get('diagnostic_timeout_seconds')) is int and receipt['diagnostic_timeout_seconds'] == 600
    assert receipt.get('test_url') == URL, 'Exact owned rotation fixture URL required'


def _processes(mapping):
    result = {}
    for role in ('browser', 'gpu', 'weston'):
        rows = [p for p in mapping['processes'] if p['role'] == role]
        assert len(rows) == 1, 'Missing/duplicate core role: ' + role
        pid, birth = rows[0]['pid'], rows[0]['birth']
        assert type(pid) is int and 1 < pid <= 2147483647
        assert isinstance(birth, str) and re.fullmatch('[1-9][0-9]*', birth)
        result[role] = dict(pid=pid, birth=birth)
    assert len({p['pid'] for p in result.values()}) == 3, 'Aliased core processes'
    return result


def _geometry(guard, geometry, mode):
    serial = guard.receipt['serial']
    assert serial in MEASURED.values(), 'Unmeasured native GPU owner'
    assert all(type(v) is int for v in (geometry.width, geometry.height, geometry.rotation, *geometry.crop))
    # Crop bounds are measured evdev maxima, NOT panel dimensions. Orange's
    # firmware uses its own non-zero/cropped range; Y02 has inclusive maxima.
    width, height, crop = ((960, 266, (113, 378, 0, 960)) if serial == MEASURED['x7-landscape']
                           else (936, 280, (0, 279, 0, 935)))
    expected = {'native': (width, height, 270), 'rotate90': (height, width, 0),
                'rotate180': (width, height, 90), 'rotate270': (height, width, 180)}
    assert mode in expected and (geometry.width, geometry.height, geometry.rotation) == expected[mode]
    assert tuple(geometry.crop) == crop and geometry.toolbar == (80 if geometry.width < geometry.height else 44)


def run_checks(endpoint, url, shell, inject, work, runtime, owner, session,
               evidence, capture, scope, guard, geometry, output, frame_stats, mode):
    """Six exact brackets, one RAF witness, then a new trusted rotation document.

    A failed pixel is never retried. Active work has 60s; the remaining 30s of
    the total 90s budget belongs to identity-checked cleanup. Callbacks must be
    bounded themselves. If a callback returns after the total deadline, record
    that failed bound and allow one explicitly reported 10s emergency cleanup
    window, never an observation extension or a forced device kill. Cleanup
    cannot renew its own deadline, including when its callbacks overrun.
    Full mapping validation is initial/final boundary evidence only. Every
    intermediate identity check still authenticates the native owner/session
    and original Browser/GPU/Weston PID, birth and executable through the shared
    read-only check_processes function; no PM/transport operation is invoked.
    Failure evidence is retained in memory even when returning to the fixture
    also fails. The caller owns durable reporting and final resource cleanup.
    """
    from PIL import Image

    began = time.monotonic()
    total_deadline = began + 90
    deadline = began + 60
    output = Path(output)
    result = dict(verified=False, mode=mode, session=session, samples=[], identities=[], page_states=[],
        navigation_attempts=[], witness_requests=0, finish_requests=0, returned=False,
        diagnostic_document_is_new=True, retained_context_recovery_claimed=False,
        budgets=dict(active_seconds=60, reserved_cleanup_seconds=30,
                     late_callback_cleanup_seconds=10), diagnostic_entered=False,
        limits=['Sampled retained-FB consistency only; not every pixel or every frame.',
                'Not FPS, input latency, physical scanline atomicity or endurance evidence.',
                'Full maps are initial/final boundary observations, not continuous mapping proof.',
                'Diagnostic and returned rotation documents have separate lifecycles.'])
    evidence.setdefault('gpu_frame_integrity_checks', []).append(result)
    assert url == URL and output.is_dir()
    _geometry(guard, geometry, mode)
    viewport = (geometry.width, geometry.height - geometry.toolbar)
    scanout = ((geometry.height, geometry.width) if geometry.rotation in (90, 270)
               else (geometry.width, geometry.height))
    client = None
    original_owner = original_processes = target = None
    original_mapping = None
    phase = None
    pending = None
    cleaning = False
    unsafe_document = False
    changed_auto_hide = False
    failed = False
    last_stats = None
    last_page_frame = 0

    class DeadlineExpired(AssertionError):
        pass

    def bounded():
        now = time.monotonic()
        if now >= total_deadline:
            result['total_deadline_exceeded'] = True
        if now >= deadline:
            stage = 'cleanup' if cleaning else 'active'
            result[stage + '_deadline_exceeded'] = True
            raise DeadlineExpired('Frame integrity ' + stage + ' deadline exceeded')

    def invoke(callback, *args):
        bounded()
        value = callback(*args)
        bounded()
        return value

    def wait(read, label):
        end = min(deadline, time.monotonic() + 8)
        while time.monotonic() < end:
            value = read()  # Invalid evidence/JS errors propagate, not readiness retries.
            bounded()
            if value:
                return value
            time.sleep(.05)
        raise AssertionError(label)

    def identity(full=False):
        observation = dict(kind='full-maps-boundary' if full else 'read-only-process-identity')
        result['identities'].append(observation)
        invoke(guard.verify_active, session, mode)
        journal = deepcopy(invoke(guard.journal))
        observation['owner'] = journal
        assert journal['session'] == session and journal['phase'] == 'ready'
        assert original_owner is None or journal == original_owner, 'Native GPU owner changed'
        assert invoke(shell, 'cat ' + shlex.quote(work + '/browser-session')) == session, 'Browser session changed'
        assert invoke(shell, 'cat ' + shlex.quote(work + '/gpu-profile')) == 'gpu', 'CPU fallback is not GPU acceptance'
        if full:
            mapping = deepcopy(invoke(scope, 'scoped'))
            observation['scope'] = mapping
            validate_scope(mapping['processes'], 'scoped', runtime)
            processes = _processes(mapping)
            assert original_processes is None or processes == original_processes, 'Browser/GPU/Weston PID or birth changed'
            return journal, processes, mapping
        assert original_mapping is not None, 'No validated original mapping identity'
        # Bound every RPC inside the shared helper too; an overlong cleanup
        # stat read must not be followed by eight more unchecked shell calls.
        observation['process_identity'] = deepcopy(invoke(check_processes,
            lambda command: invoke(shell, command), runtime, original_mapping))
        return journal, original_processes, original_mapping

    def targets():
        pages = [p for p in invoke(get_json, endpoint + '/json/list') if p.get('type') == 'page']
        assert len(pages) == 1, 'Frame integrity requires exactly one page target'
        page = pages[0]
        assert page['id'] and page['webSocketDebuggerUrl']
        if target is not None:
            assert all(page[k] == target[k] for k in ('id', 'webSocketDebuggerUrl')), 'CDP target replaced'
        return page

    def call(method, params=None):
        reply = invoke(client.call, method, params or {})
        assert isinstance(reply, dict) and not reply.get('exceptionDetails'), 'CDP/JavaScript evaluation failed'
        return reply

    def snapshot():
        nonlocal unsafe_document
        assert not unsafe_document, 'A foreign/unknown document was already observed'
        try:
            page = targets()
            frame = call('Page.getFrameTree')['frameTree']['frame']
            return page, frame
        except DeadlineExpired:
            raise  # Cleanup may make fresh read-only observations in its budget.
        except (AssertionError, KeyError, TypeError):
            unsafe_document = result['unsafe_document_observed'] = True
            raise

    def document():
        nonlocal unsafe_document
        assert pending is None and phase is not None, 'Document is not confirmed'
        page, frame = snapshot()
        try:
            assert page['url'] == frame['url'] == phase['url'], 'Unexpected navigation/redirect'
            assert frame['id'] == phase['frame'] and frame['loaderId'] == phase['loader'], 'Document reloaded/replaced'
        except (AssertionError, KeyError, TypeError):
            unsafe_document = result['unsafe_document_observed'] = True
            raise
        return True

    def pending_snapshot():
        nonlocal unsafe_document
        assert pending is not None and not pending.get('unsafe'), 'Unsafe pending document'
        try:
            page, frame = snapshot()
            pending['row'].setdefault('snapshots', []).append(dict(page=deepcopy(page), frame=deepcopy(frame)))
            old, new = pending['old'], pending.get('new')
            assert frame['id'] == old['frame'], 'Pending navigation changed its frame'
            allowed = [old] + ([new] if new is not None else [])
            match = [p for p in allowed if frame['url'] == p['url'] and frame['loaderId'] == p['loader']]
            assert len(match) == 1, 'Unknown/foreign pending document'
            assert page['url'] == '' or page['url'] in [p['url'] for p in allowed], 'Foreign pending target URL'
            # Real Y02 CDP can briefly omit only the list URL while retaining
            # this target/socket and a known frame tuple. This is readiness,
            # never document authority: no evaluation/input or confirmation.
            if page['url'] == '':
                return 'unready'
            # The two read operations are not atomic. Each snapshot must be
            # independently known; mixed old/new is pending, never committed.
            if page['url'] != frame['url']:
                return 'mixed'
            return 'old' if match[0] is old else 'new'
        except DeadlineExpired:
            raise
        except (AssertionError, KeyError, TypeError):
            unsafe_document = result['unsafe_document_observed'] = True
            pending['unsafe'] = True  # A later good snapshot cannot erase this.
            pending['row']['unsafe_snapshot'] = True
            raise

    def settle_pending(entering):
        nonlocal pending, phase
        assert pending is not None
        previous, count = None, 0
        def stable():
            nonlocal previous, count
            kind = pending_snapshot()
            coherent = kind in ('old', 'new')
            count = count + 1 if kind == previous and coherent else int(coherent)
            previous = kind
            return kind if count >= 2 and (not entering or kind == 'new') else None
        kind = wait(stable, 'Pending fixture navigation did not settle')
        row = pending['row']
        phase = deepcopy(pending['old'] if kind == 'old' else pending['new'])
        row['settled_document'] = kind
        if kind == 'new':
            row['committed'] = True
            row['confirmed_during_cleanup'] = cleaning
            if phase['url'] == FRAME_URL:
                result['diagnostic_entered'] = True
        pending = None
        return kind

    def evaluate(expression):
        assert document(), 'Wrong diagnostic document'
        value = call('Runtime.evaluate', dict(expression=expression, returnByValue=True))['result'].get('value')
        assert document(), 'Document changed during evaluation'
        return value

    def navigate(destination):
        nonlocal pending
        assert destination in (URL, FRAME_URL) and phase['url'] == (FRAME_URL if destination == URL else URL)
        assert document()
        assert not any(row['destination'] == destination for row in result['navigation_attempts']), 'Navigation must not be retried'
        row = dict(source=phase['url'], destination=destination, attempted=True, committed=False)
        result['navigation_attempts'].append(row)
        pending = dict(old=deepcopy(phase), row=row)
        try:
            bounded()
            reply = client.call('Page.navigate', dict(url=destination))
            row['reply'] = deepcopy(reply)
            assert isinstance(reply, dict) and not reply.get('exceptionDetails')
            assert not reply.get('errorText') and not reply.get('isDownload'), 'Fixture navigation failed'
            assert reply.get('frameId') == phase['frame'] and isinstance(reply.get('loaderId'), str) and reply['loaderId']
            assert reply['loaderId'] != phase['loader'], 'Navigation did not create a new document'
            pending['new'] = dict(url=destination, frame=reply['frameId'], loader=reply['loaderId'])
            bounded()  # The receipt is retained/validated even if the callback was late.
            settle_pending(entering=True)
        except BaseException as error:
            row['error'] = dict(type=type(error).__name__, message=str(error))
            raise

    def guarded_inject(command):
        if cleaning:
            # SettingsControls.open emits several taps. Revalidate each one,
            # not just the first tap or a process snapshot from before return.
            identity()
            assert document()
        return invoke(inject, command)

    controls = SettingsControls(guarded_inject, geometry)

    def ordinary():
        value = evaluate('({url:location.href,width:innerWidth,height:innerHeight,dpr:devicePixelRatio,'
                         'result:window.rotationResult})')
        if not value or value.get('result') is None:
            return None
        assert value['url'] == URL and (value['width'], value['height']) == viewport and value['dpr'] == 1
        state = value['result']
        assert state['trusted'] is True and isinstance(state['clicks'], list), 'Untrusted ordinary fixture'
        return value

    def auto_hide():
        query = "SELECT value FROM meta WHERE key='toolbar_auto_hide';"
        rows = invoke(shell, 'sqlite3 -readonly ' + shlex.quote(work + '/chromium/browser.sqlite3') +
                      ' ' + shlex.quote(query)).splitlines()
        assert rows in ([], ['0'], ['1']), 'Invalid toolbar preference'
        return rows[0] if rows else '1'  # Production default, no database write.

    def log():
        value = invoke(shell, 'tail -c 1048577 ' + shlex.quote(work + '/weston.log'))
        assert isinstance(value, str) and len(value.encode()) <= 1048576, 'Bounded Weston log overflow'
        assert not re.search(r'Pen cooperative presentation failed|Pen plane disable failed|'
                             r'fence[^\n]*(?:failed|timeout|timed out|error)', value, re.I), 'Presentation/fence failure'
        return value

    def stats(sample):
        nonlocal last_stats
        value = deepcopy(invoke(frame_stats))
        sample.setdefault('stats', []).append(value)
        for key in ('sampled_ns', 'commits', 'last_ns', 'clock_ticks'):
            assert type(value.get(key)) is int and value[key] > 0, 'Invalid completed KMS stats: ' + key
        assert type(value.get('clock_errors')) is int and value['clock_errors'] == 0, 'KMS clock error'
        for key in ('error', 'fence_errors', 'fence_timeouts'):
            if key in value:
                assert type(value[key]) is int and value[key] == 0, 'KMS/fence error: ' + key
        assert value['last_ns'] <= value['sampled_ns'], 'Future KMS completion'
        if last_stats:
            assert value['sampled_ns'] > last_stats['sampled_ns'] and value['commits'] >= last_stats['commits']
            assert value['last_ns'] >= last_stats['last_ns'] and value['clock_ticks'] == last_stats['clock_ticks']
        last_stats = value
        return value

    def page(initial=None):
        nonlocal last_page_frame
        value = evaluate('window.frameIntegrityResult?.()')
        result['page_states'].append(deepcopy(value))
        if value is None and initial is None:
            return None
        assert isinstance(value, dict), 'Diagnostic page state disappeared'
        assert not value.get('error'), 'Fixture error: ' + str(value.get('error'))
        if initial is None and value.get('frames') == 0:
            return None
        validate_page(value, initial or value, viewport)
        assert value['url'] == FRAME_URL
        assert value['frames'] >= last_page_frame, 'Diagnostic frame counter went backwards'
        last_page_frame = value['frames']
        return value

    try:
        original_owner, original_processes, mapping = identity(full=True)
        original_mapping = deepcopy(mapping)
        result['original_owner'] = original_owner
        result['original_processes'] = original_processes
        target = deepcopy(targets())
        assert target['url'] == URL
        result['target'] = target
        bounded()
        client = Client(target['webSocketDebuggerUrl'])
        bounded()  # Keep ownership of the socket if construction overran.
        frame = call('Page.getFrameTree')['frameTree']['frame']
        assert frame['url'] == URL and frame['loaderId'] and frame['id']
        phase = dict(url=URL, frame=frame['id'], loader=frame['loaderId'])
        result['original_document'] = deepcopy(phase)
        result['ordinary_before'] = wait(ordinary, 'Missing initial ordinary fixture')
        preference = auto_hide()
        result['toolbar_auto_hide_before'] = preference
        if preference == '1':
            changed_auto_hide = True
            invoke(controls.open, 'appearance')
            invoke(lambda: controls.row('appearance', 1, toggle=True))
            invoke(controls.close)
            wait(lambda: auto_hide() == '0', 'Native UI did not disable toolbar auto-hide')
        result['ordinary_fixed_toolbar'] = wait(ordinary, 'Toolbar/content viewport is not fixed')
        result['renderer_before'] = wait(lambda: invoke(observe_renderer, shell, work, session, owner,
            mapping, 'gpu'), 'No actual native renderer observation')
        result['weston_before'] = log()
        identity()
        navigate(FRAME_URL)  # Exactly one navigation into the diagnostic document.
        initial = deepcopy(wait(page, 'No initial legal Mali fixture'))
        assert initial['finished'] is False and initial['witnesses'] == 0
        result['initial'] = initial
        result['diagnostic_document'] = deepcopy(phase)
        previous = None
        for number in range(6):
            sample = dict(index=number, verified=False)
            result['samples'].append(sample)
            identity()
            sample['before'] = before = page(initial)
            assert not before['finished'] and before['witnesses'] == 0
            anchor = stats(sample)
            def advanced():
                current = stats(sample)
                return current if current['commits'] >= anchor['commits'] + 2 else None
            sample['completed'] = wait(advanced, 'Fewer than two fresh completed KMS commits')
            label = 'gpu-frame-integrity-' + mode + '-' + str(number + 1)
            path = output / (label + '.png')
            assert not path.exists() and not path.is_symlink(), 'Capture must not overwrite existing evidence'
            sample['label'], sample['path'] = label, str(path)
            bounded()
            sample['capture'] = receipt = deepcopy(capture(label))
            bounded()  # Keep a returned receipt even when its callback overran.
            sample['after'] = after = page(initial)
            assert not after['finished'] and after['witnesses'] == 0
            assert isinstance(receipt, dict) and receipt.get('source') == 'retained_drm_scanout'
            assert receipt.get('released') is True and receipt.get('leased', True) is True, 'Capture lease not released'
            if 'error' in receipt:
                assert type(receipt['error']) is int and receipt['error'] == 0, 'Capture reported an error'
            for key in ('plane', 'fb', 'serial', 'width', 'height', 'pitch'):
                assert type(receipt.get(key)) is int and 0 < receipt[key] <= 0xffffffff
            assert (receipt['width'], receipt['height']) == scanout and receipt['pitch'] >= scanout[0] * 4
            if number:
                last = result['samples'][number - 1]['capture']
                assert receipt['plane'] == last['plane'] and receipt['serial'] > last['serial'], 'Stale capture lease'
            # The real CLI emits a token only after HOLD, cache sync and RELEASE;
            # it has no separate `leased` JSON field. Preserve its raw receipt.
            sample['lease'] = dict(leased=True, released=True, proof='retained_drm_scanout plane/fb/serial + released',
                                   plane=receipt['plane'], fb=receipt['fb'], serial=receipt['serial'])
            assert path.is_file() and not path.is_symlink(), 'Missing captured framebuffer'
            sample['sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
            with Image.open(path) as image:
                sample['decoded'] = check_capture(image, geometry, before, after, previous)
            previous = sample['decoded']
            identity()
            sample['weston'] = log()
            assert sample['weston'].startswith(result['weston_before']), 'Weston log replaced/truncated'
            sample['verified'] = True
        anchor = page(initial)
        result['witness_anchor'] = anchor
        result['witness_requests'] += 1
        assert evaluate('window.frameIntegrityWitness()') is True, 'Witness request rejected'
        def witnessed():
            value = page(initial)
            if value['witnesses'] != 1:
                return None
            validate_page(value, initial, viewport, require_witness=True)
            assert value['witness']['frame'] > anchor['frames'], 'Stale witness readback'
            return value if value['frames'] > value['witness']['frame'] else None
        result['witnessed'] = wait(witnessed, 'No fresh explicit next-RAF GPU readback')
        result['finish_requests'] += 1
        assert evaluate('window.frameIntegrityFinish()') is True, 'Fixture finish rejected'
        final = page(initial)
        validate_page(final, initial, viewport, minimum_frames=result['witnessed']['frames'], require_witness=True)
        assert final['finished'] is True and final['witness'] == result['witnessed']['witness']
        result['finished'] = final
        _, _, mapping = identity(full=True)
        result['renderer_after'] = wait(lambda: invoke(observe_renderer, shell, work, session, owner,
            mapping, 'gpu'), 'Lost native renderer observation')
        assert all(result['renderer_after'][k] == result['renderer_before'][k] for k in
                   ('session', 'generation', 'browser_pid', 'browser_birth', 'supervisor_pid',
                    'supervisor_birth', 'presentation_epoch')), 'Native renderer generation changed'
        result['weston_after'] = log()
        assert result['weston_after'].startswith(result['weston_before']), 'Weston log replaced/truncated'
        result['sampling_complete'] = True
    except BaseException as error:
        failed = True
        result['error'] = dict(type=type(error).__name__, message=str(error))
        raise
    finally:
        cleaning = True
        cleanup_began = time.monotonic()
        # A late callback cannot make its completed call disappear, and cannot
        # give active work more time. Past-total cleanup is explicitly a missed
        # bound, with one non-renewable, identity-checked emergency allowance.
        late = cleanup_began >= total_deadline
        deadline = cleanup_began + 10 if late else total_deadline
        result['cleanup'] = dict(started_seconds=cleanup_began-began,
            deadline_seconds=deadline-began, emergency_after_total_deadline=late,
            completed=False)
        if late:
            result['total_deadline_exceeded'] = True
        try:
            if client is not None:
                identity()  # Never navigate or inject into a replacement session.
                if pending is not None:
                    settle_pending(entering=False)
                assert document(), 'Unsafe diagnostic return'
                cleanup_errors = []
                if phase['url'] == FRAME_URL:
                    try:
                        navigate(URL)
                    except Exception as error:
                        cleanup_errors.append(error)
                        # No navigation retry. Only a known old/new document
                        # may permit the independent preference restoration.
                        if pending is not None:
                            settle_pending(entering=False)
                if phase['url'] == URL:
                    if phase == result['original_document']:
                        result['original_document_preserved'] = True
                    else:
                        try:
                            returned = wait(ordinary, 'No returned ordinary geometry fixture')
                            assert returned['result']['clicks'] == [], 'New return document already received input'
                            invoke(controls.tap, 44, geometry.toolbar + 38)
                            def trusted_return():
                                value = ordinary()
                                assert value['result']['clicks'] in ([], ['tl']), 'Unexpected return fixture input'
                                return value if value['result']['clicks'] == ['tl'] else None
                            result['ordinary_returned'] = wait(trusted_return, 'No trusted returned ordinary click')
                            result['returned_document'] = deepcopy(phase)
                            result['returned'] = True
                        except Exception as error:
                            cleanup_errors.append(error)
                else:
                    cleanup_errors.append(AssertionError('Return navigation did not reach the ordinary fixture'))
                # Even a benign return/probe failure must not strand a changed
                # preference. Identity and confirmed document remain mandatory,
                # including before every individual raw UI tap below.
                identity()
                assert document()
                if changed_auto_hide:
                    if auto_hide() == '0':
                        invoke(controls.open, 'appearance')
                        invoke(lambda: controls.row('appearance', 1, toggle=True))
                        invoke(controls.close)
                    else:
                        result['toolbar_auto_hide_restoration_noop'] = True
                    wait(lambda: auto_hide() == '1', 'Toolbar preference was not restored via UI')
                    result['toolbar_auto_hide_restored'] = True
                identity()
                assert document()
                if cleanup_errors:
                    raise cleanup_errors[0]
            result['cleanup']['completed'] = True
        except BaseException as error:
            result['return_error'] = dict(type=type(error).__name__, message=str(error))
            if not failed:
                raise
        finally:
            if client is not None:
                try:
                    client.close()
                except Exception as error:
                    result['close_error'] = str(error)
                    if not failed and 'return_error' not in result:
                        raise
            result['elapsed_seconds'] = time.monotonic() - began
    bounded()
    result['verified'] = result.get('sampling_complete') is True and result['returned'] is True
    assert result['verified']
    return result
