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
"""Retained page/context/presentation checks around one native PM transaction."""
import hashlib
import json
from pathlib import Path
import shlex
import sys
import tempfile
import time
import zipfile

from cdp_client import Client, get_json
from native_gpu_kernel_reset_checks import COLORS, same_processes, validate_page
from native_renderer_evidence import observe_renderer
from native_settings_controls import SettingsControls


def verify_archive(archive, receipt):
    """Validate the actual diagnostic helper/launcher before any device IO."""
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import browser_pm_inputs as pm
    from miniapp_rotation_trial import validate_native_stock_loss_package
    validate_native_stock_loss_package(receipt)
    assert hashlib.sha256(Path(archive).read_bytes()).hexdigest() == receipt['archive_sha256']
    prefix = 'assets/browser-runtime/'
    with zipfile.ZipFile(archive) as package:
        names = package.namelist()
        assert len(names) == len(set(names)) and len(names) <= 10000
        raw = package.read(prefix + 'runtime-manifest.json')
        assert hashlib.sha256(raw).hexdigest() == receipt['runtime_manifest_sha256']
        manifest = json.loads(raw)
        assert manifest['browser_pm_diagnostic'] == receipt['browser_pm_diagnostic']
        binding = json.loads((Path(archive).parent/'runtime-package-source.json').read_text())
        original = binding['source_manifest_text'].encode()
        assert hashlib.sha256(original).hexdigest() == binding['source_manifest_sha256']
        source = json.loads(original)
        removed = ['content_identity'] if 'content_identity' in source else []
        source.pop('content_identity', None)
        assert binding['kind'] == 'runtime_package_source_binding_v1'
        assert binding['removed_host_fields'] == removed and manifest == source
        assert binding['packaged_manifest_sha256'] == receipt['runtime_manifest_sha256']
        entries = {row['path']: row for row in manifest['files']}
        assert len(entries) == len(manifest['files'])
        actual = {name[len(prefix):] for name in names if name.startswith(prefix) and not name.endswith('/')}
        assert actual == set(entries) | {'runtime-manifest.json'}
        for name, row in entries.items():
            path = Path(name)
            assert not path.is_absolute() and '..' not in path.parts and path.as_posix() == name
            member = package.getinfo(prefix + name)
            assert member.file_size == row['bytes']
            with package.open(member) as stream:
                assert hashlib.file_digest(stream, 'sha256').hexdigest() == row['sha256'], name
        assert hashlib.sha256(package.read('libs/libjsapi_browser_12345.so')).hexdigest() == receipt['jsapi_sha256']
        with tempfile.TemporaryDirectory(prefix='browser-pm-capsule-', dir='/dev/shm') as directory:
            root = Path(directory)
            for name, mode in ((pm.HELPER, 0o755), (pm.MARKER, 0o644), (pm.RECEIPT, 0o644)):
                member = package.getinfo(prefix + name)
                assert member.file_size <= 8 * 1024**2
                target = root/name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(package.read(member)); target.chmod(mode)
            assert pm.verify_runtime(root, manifest)
    return dict(archive_sha256=receipt['archive_sha256'], all_payloads_verified=True,
                browser_pm_diagnostic=manifest['browser_pm_diagnostic'], hardware_accepted=False)


def run_checks(endpoint, shell, inject, work, owner, session, evidence, capture, scope,
               guard, geometry, output, transaction, mode, reconnect):
    from PIL import Image
    from miniapp_rotation_trial import scanout_point
    assert mode in ('devices', 'deep')
    result = dict(verified=False, mode=mode, requests=0)
    evidence['native_browser_pm'] = result
    url = 'http://127.0.0.1:49153/gpu-kernel-reset.html'
    targets = [row for row in get_json(endpoint+'/json/list') if row['type'] == 'page']
    assert len(targets) == 1
    target = targets[0]['id']
    client = Client(targets[0]['webSocketDebuggerUrl'])
    try:
        assert not client.call('Page.navigate', {'url': url}).get('errorText')
    finally:
        client.close()

    def wait(predicate, label, seconds=12):
        deadline = time.monotonic()+seconds
        while time.monotonic() < deadline:
            value = predicate()
            if value:
                return value
            time.sleep(.1)
        raise AssertionError(label)

    def evaluate(expression):
        pages = [row for row in get_json(endpoint+'/json/list') if row['type'] == 'page']
        assert len(pages) == 1 and pages[0]['id'] == target, 'PM replaced the page target'
        if pages[0]['url'] != url:
            return None
        client = Client(pages[0]['webSocketDebuggerUrl'])
        try:
            response = client.call('Runtime.evaluate', dict(expression=expression, returnByValue=True))
            assert not response.get('exceptionDetails')
            return response['result'].get('value')
        finally:
            client.close()

    def page():
        return evaluate('window.kernelResetResult?.()')

    def pixels(phase):
        label = 'browser-pm-phase-'+str(phase)
        path = output/(label+'.png')
        assert not path.exists()
        capture(label)
        with Image.open(path) as image:
            image = image.convert('RGB')
            assert image.size == (geometry.height, geometry.width)
            points = [scanout_point(x, geometry.toolbar+y, geometry.width, geometry.height,
                                   geometry.rotation) for x, y in ((48, 48), (60, 60), (72, 72))]
            values = [image.getpixel(point) for point in points]
        assert all(max(abs(a-b) for a, b in zip(value, COLORS[phase])) <= 4 for value in values), \
            'Presented GPU pixels did not recover after PM'
        return dict(points=points, rgb=values, expected=COLORS[phase])

    initial = wait(lambda: (v := page()) and (v['error'] or v['frames'] >= 10) and v, 'PM fixture not ready')
    controls = SettingsControls(inject, geometry)
    controls.open('appearance'); controls.row('appearance', 1, toggle=True); controls.close()
    controls.tap(*geometry.fixture_write())
    initial = wait(lambda: (v := page()) and v['clicks'] == 1 and v, 'No trusted pre-PM input')
    viewport = (geometry.width, geometry.height-geometry.toolbar)
    validate_page(initial, initial, 0, viewport, 10)
    guard.verify_active(session, 'native')
    native = guard.journal()
    mapping = scope('scoped'); same_processes(mapping, mapping)
    renderer = wait(lambda: observe_renderer(shell, work, session, owner, mapping, 'gpu'), 'No pre-PM renderer evidence')
    result['before'] = dict(page=initial, scope=mapping, renderer=renderer, pixels=pixels(0))
    result['requests'] = 1
    result['transaction'] = transaction(native)
    assert result['transaction']['verified'], 'PM transaction failed validation'
    guard.verify_active(session, 'native')
    assert guard.journal() == native, 'PM replaced its native module owner'
    # Kernel PM can reconnect USB and drop the host port forward without
    # replacing any browser actor. Authenticate continuity before reconnecting
    # this route; a new HTTP connection must still find the exact old target.
    result['transport'] = reconnect(mapping)
    assert result['transport']['verified'] and not result['transport']['browser_mutated']
    from native_browser_pm_transport import wait_endpoint
    try:
        result['endpoint'] = wait_endpoint(lambda:get_json(endpoint+'/json/list'),
            lambda:reconnect(mapping),target,url)
    except AssertionError as error:
        if getattr(error,'transport_observation',None):result['endpoint']=error.transport_observation
        raise
    assert evaluate('window.kernelResetPaint(1)') is True
    current = wait(lambda: (v := page()) and (v['error'] or v['painted'] == 1) and v, 'No fresh post-PM phase')
    validate_page(current, initial, 1, viewport, initial['frames']+1)
    anchor = current['frames']
    current = wait(lambda: (v := page()) and (v['error'] or v['frames'] >= anchor+10) and v, 'Post-PM rendering stopped')
    assert evaluate('window.kernelResetWitness()') is True
    anchor = current['frames']
    current = wait(lambda: (v := page()) and (v['error'] or v['witnesses'] == 1 and v['witnessFrame'] > anchor) and v,
                   'No fresh post-PM GPU readback')
    validate_page(current, initial, 1, viewport, anchor+1)
    assert current['witnessFrame'] <= current['frames'] and current['clicks'] == 1
    after = scope('scoped'); same_processes(mapping, after)
    observed = wait(lambda: observe_renderer(shell, work, session, owner, after, 'gpu'), 'No post-PM MiniApp observation')
    assert all(observed[key] == renderer[key] for key in ('session', 'generation', 'browser_pid',
        'browser_birth', 'supervisor_pid', 'supervisor_birth', 'presentation_epoch'))
    controls.tap(*geometry.fixture_write())
    final = wait(lambda: (v := page()) and v['clicks'] == 2 and v, 'Trusted touch did not recover after PM')
    validate_page(final, initial, 1, viewport, current['frames'])
    controls.open('appearance'); capture('browser-pm-settings'); controls.close()
    assert shell('cat '+shlex.quote(work+'/input-enabled')) == '1'
    assert shell('cat '+shlex.quote(work+'/gpu-profile')) == 'gpu'
    guard.verify_active(session, 'native')
    assert guard.journal() == native
    result.update(after=dict(page=final, scope=after, renderer=observed, pixels=pixels(1)),
        native_owner_preserved=True, native_owner_identity={key: native[key]
            for key in ('boot', 'session', 'generation', 'pid', 'birth')}, verified=True)
