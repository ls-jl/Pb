# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Small synthetic AMRs carrying the real current-source launch contract."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile
import copy
import shutil
import stat

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import package_launch as launch
import package_inputs as inputs
import ffmpeg_policy
import mpp_license
import pinyin_inputs as pinyin
import mali_inputs as mali
import media_inputs as media
import memory_policy_payload as memory_policy
from package_launch import (APP_ID, CONTRACT_PATH, JSAPI_PATH, JSAPI_RECEIPT_PATH,
    RUNTIME_MANIFEST_PATH, make_launch_contract)


def snapshot_project(destination):
    """Retry a normal concurrent edit, but only return an exactly matched snapshot."""
    for _ in range(5):
        before = launch.current_source_inputs()
        if destination.exists():shutil.rmtree(destination)
        for name in before:
            target = destination/name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(launch.PROJECT/name, target)
        if inputs.source_inputs(destination) == before == launch.current_source_inputs():
            return destination
    raise AssertionError('Concurrent production edits did not settle for a fixture snapshot')


def synthetic_mpp_receipts(project):
    """Fresh host-test receipts with the same source inventories as native builds."""
    from encoder_inputs import ENCODER_ABI_VERSION
    revision = json.loads(inputs.read(project, 'chromium/sources.json'))['mpp']['revision']
    license_sha = inputs.sha(inputs.read(project, 'LICENSE'))
    shared = {name:inputs.sha(('synthetic native output: '+name).encode()) for name in
        ('lib/libpen_mpp.so.1', 'lib/librockchip_mpp.so.1')}
    shared.update({'licenses/project-LICENSE':license_sha, **mpp_license.notice_hashes(project/'chromium')})
    direct = dict(kind='direct-mpp-native-candidate', inputs=dict(
        sources={name:inputs.sha(inputs.read(project, 'chromium/'+name)) for name in sorted(inputs.DIRECT_MPP_SOURCES)},
        mpp_revision=revision, project_license_sha256=license_sha),
        compile_commands_sha256={name:inputs.sha(('fixture '+name+' compile commands').encode())
            for name in ('mpp', 'adapter')}, files=dict(shared))
    direct['files'].update({'lib/libpen_mpp.so':shared['lib/libpen_mpp.so.1'],
        'lib/libpen_mpp.so.1.0.0':shared['lib/libpen_mpp.so.1'], 'direct-mpp-probe':inputs.sha(b'fixture decoder probe')})
    encoder = dict(inputs=dict(kind='native-production-mpp-encoder', encoder_abi_version=ENCODER_ABI_VERSION,
        source={name:inputs.sha(inputs.read(project, 'chromium/'+name)) for name in sorted(inputs.ENCODER_SOURCES)},
        mpp_revision=revision, project_license_sha256=license_sha,
        decoder_manifest_sha256=inputs.sha((json.dumps(direct, indent=2)+'\n').encode())),
        compile_commands_sha256=inputs.sha(b'fixture encoder compile commands'),
        probe_command=['fixture compiler; never executed'], files=dict(shared),
        browser_accepted=False, public_release_accepted=False)
    encoder['files'].update({name:inputs.sha(b'fixture encoder output') for name in
        ('lib/libpen_mpp_encoder.so', f'lib/libpen_mpp_encoder.so.{ENCODER_ABI_VERSION}',
         f'lib/libpen_mpp_encoder.so.{ENCODER_ABI_VERSION}.0.0')})
    encoder['files']['mpp-encoder-probe'] = inputs.sha(b'fixture encoder probe')
    return direct, encoder


def synthetic_gpu_helpers(runtime, entries, project):
    """Host-only metadata/ZIP fixture, never a real helper build or Mali grant.

    Use isolated source pins so every archive byte can actually match its hash;
    never invent bytes matching the production vendor pin or mutate this checkout.
    The production builder/runtime verifier cannot accept these fake tool paths.
    """
    project = Path(project)
    assert project.resolve() != inputs.PROJECT.resolve(), 'GPU launch fixtures require an isolated project snapshot'
    driver = b'host-only synthetic driver bytes; not ARM Mali userspace or a redistribution grant\n'
    source_path = project / 'licenses/mali/source.json'
    pinned = json.loads(source_path.read_text())
    pinned.update(repository='https://example.invalid/host-only-gpu-fixture',
        revision='host-only-not-an-upstream-revision', path='synthetic-driver.data',
        license='Host-only fixture bytes; no vendor authorization',
        sha256=inputs.sha(driver), host_only_fixture=True)
    source_path.write_text(json.dumps(pinned, indent=2) + '\n')
    configuration = dict(build_root='/host-only-gpu-fixture/build',
        sysroot='/host-only-gpu-fixture/sdk', gcc_toolchain='/host-only-gpu-fixture/gcc',
        driver='/host-only-gpu-fixture/downloads/libmali.so.1')
    def tool(name):
        path = '/host-only-gpu-fixture/bin/' + name
        return dict(path=path, resolved_path=path, sha256=inputs.sha(('fake host-only tool: '+name).encode()),
                    version='Host-only synthetic '+name+'; no compiler was executed\n')

    record = dict(kind=mali.HELPER_KIND, sources=mali._sources(project),
        vendor=dict(source_sha256=inputs.sha(source_path.read_bytes()), binary_sha256=pinned['sha256']),
        compiler=tool('clang-18'), linker=tool('ld.lld-18'), configuration=configuration,
        commands={}, outputs={})
    header = configuration['sysroot'] + '/usr/include/host-only-fixture.h'
    crt = configuration['sysroot'] + '/usr/lib/host-only-fixture-crt.o'
    def depfile(target, names):
        def escaped(value):
            return value.replace('\\', '\\\\').replace(' ', '\\ ').replace('#', '\\#')
        continuation = ' ' + chr(92) + '\n  '
        return escaped(target) + ':' + continuation + continuation.join(
            escaped(name) for name in sorted(names)) + '\n'

    for name, source in mali.HELPERS.items():
        compile_command, link = mali._commands(configuration, record['compiler'], record['linker'], name,
                                               project=project)
        compile_inputs = {str(project / source): record['sources'][source],
                          header: inputs.sha(b'host-only SDK header fixture')}
        link_inputs = {crt: inputs.sha(b'host-only CRT object fixture')}
        if name != 'libpen-mali-gbm-compat.so':
            link_inputs[configuration['driver']] = pinned['sha256']
        record['commands'][name] = dict(compile=compile_command, link=link,
            compile_inputs=compile_inputs, link_inputs=link_inputs,
            compile_depfile=depfile('pen-inputs', compile_inputs),
            link_depfile=depfile(link[-1], {*link_inputs, compile_command[-1]}))
        target = mali._output_path(name)
        data = ('host-only synthetic GPU helper output: '+name+'\n').encode()
        entries['assets/browser-runtime/' + target] = data
        record['outputs'][target] = inputs.sha(data)
    payload = {'gpu/mali/lib/libmali.so.1': driver,
        mali.PROFILE_MARKER: (mali.PROFILE + '\n').encode(),
        mali.HELPER_RECEIPT: mali._receipt_bytes(record),
        'share/licenses/mali/source.json': source_path.read_bytes(),
        'share/licenses/mali/WRAPPERS-LICENSE.txt': inputs.read(project, 'LICENSE')}
    payload.update({'share/licenses/mali/'+name: inputs.read(project, 'licenses/mali/'+name)
                    for name in pinned['notices']})
    entries.update({'assets/browser-runtime/' + name: data for name, data in payload.items()})
    report = dict(kind='mali-userspace-redistribution-inputs-v1', grant='conditional-redistribution',
        source=pinned, helper_build=record, files={name:inputs.sha(data) for name, data in payload.items()},
        kernel_modules_covered=False, whole_runtime_release_accepted=False)
    report['files'].update(record['outputs'])
    runtime.update(gpu_stage_inputs=copy.deepcopy(report), mali_redistribution=copy.deepcopy(report),
        mali_driver_profile=mali.PROFILE)
    runtime.setdefault('launcher_inputs', {}).update(gpu_stage_inputs=copy.deepcopy(report),
        mali_driver_profile=mali.PROFILE)


def synthetic_build(runtime, entries, project):
    """Explicit fake completed build for host tests, never repair real build evidence."""
    if 'engine_build' in runtime:
        return
    if runtime.get('distribution_variant') == 'gpu-private':
        synthetic_gpu_helpers(runtime, entries, project)
    descriptor = pinyin.collect(project)
    overlay_text = json.dumps(descriptor['overlay_inputs'], indent=2)+'\n'
    descriptor.update(engine_embedder_inputs_text=overlay_text,
        engine_embedder_sha256=inputs.sha(overlay_text.encode()))
    source = inputs.upstream_inputs(project)
    dependencies = dict(target='//pen_browser:pen_browser', dependencies=['//base:base'])
    args = inputs.read(project, 'chromium/args.gn').decode()
    args = ''.join(line for line in args.splitlines(keepends=True) if not line.startswith(
        ('content_shell_product_name = ', 'content_shell_version = ', 'content_shell_major_version = ')))
    names = ('pen_browser', 'pen_state', 'pen-update-verify', 'browser-supervisor', 'libexec/browser-spawn', 'libexec/pen-launch-diag')
    for name in names:
        entries.setdefault('assets/browser-runtime/'+name, ('synthetic completed output: '+name).encode())
    for target, source_name in pinyin.payload_sources().items():
        entries.setdefault('assets/browser-runtime/'+target, inputs.read(project, source_name))
    entries.setdefault('assets/browser-runtime/'+pinyin.MARKER, b'chromium\n')
    runtime.update(source=source, embedder_inputs=descriptor['overlay_inputs'], local_keyboard=descriptor,
        unstripped_content_sha256=inputs.sha(entries['assets/browser-runtime/pen_browser']),
        production_dependencies=dependencies, helper_inputs=copy.deepcopy(descriptor['inputs']))
    runtime.setdefault('launcher_inputs', {}).update(descriptor['inputs'], local_keyboard=copy.deepcopy(descriptor))
    runtime['engine_build'] = dict(kind='completed_engine_build_v1', engine='pen_browser',
        inputs=dict(embedder_inputs=descriptor['engine_embedder_sha256'],
            ffmpeg_inputs=inputs.sha(ffmpeg_policy.expected_report(project)),
            source_inputs=inputs.sha(json.dumps(source, indent=2).encode()),
            args_gn=inputs.sha((args+'\npen_production_embedder = true\n').encode()),
            production_dependencies=inputs.sha((json.dumps(dependencies, indent=2)+'\n').encode())),
        outputs={name:inputs.sha(entries['assets/browser-runtime/'+name]) for name in ('pen_browser', 'pen_state', 'pen-update-verify')},
        producer_inputs={name:inputs.sha(inputs.read(project, name)) for name in ffmpeg_policy.PRODUCERS})
    runtime.setdefault('platform', {}).update(build=dict(inputs={name:inputs.sha(inputs.read(project, name))
        for name in inputs.tree_names(project, 'chromium/platform')}))
    if runtime.get('mpp_backend') == 'direct' and 'direct_mpp_inputs' not in runtime:
        direct, _ = synthetic_mpp_receipts(project)
        runtime['direct_mpp_inputs'] = direct
        runtime['launcher_inputs']['direct_mpp'] = inputs.sha((json.dumps(direct, indent=2)+'\n').encode())
        for name in ('lib/libpen_mpp.so.1', 'lib/librockchip_mpp.so.1'):
            entries.setdefault('assets/browser-runtime/'+name, ('synthetic native output: '+name).encode())
    if runtime.get('direct_mpp_inputs'):
        for name, source_name in mpp_license.MPP_NOTICES.items():
            entries.setdefault('assets/browser-runtime/share/licenses/direct-mpp/'+name.removeprefix('licenses/'),
                               inputs.read(project, 'chromium/'+source_name))
    legacy_media = runtime.get('distribution_variant') != 'cpu-clean' and runtime.get('mpp_backend') != 'direct'
    media_outputs = {}
    for name in media.files_for(legacy_media):
        data = entries.setdefault('assets/browser-runtime/'+name, ('synthetic media output: '+name).encode())
        media_outputs[name] = inputs.sha(data)
    pins = json.loads(inputs.read(project, 'chromium/sources.json'))
    runtime['media_inputs'] = dict(kind=media.KIND, inputs=dict(sources=media.source_hashes(project/'chromium'),
        archive_sha256=media.SOURCE_SHA256, legacy=legacy_media,
        revisions={name:pins[name]['revision'] for name in ('mpp','libv4l_rkmpp')} if legacy_media else {}),
        files=media_outputs)
    runtime.setdefault('memory_policy', memory_policy.BASELINE.copy())
    entries['assets/browser-runtime/'+memory_policy.NAME] = memory_policy.payload(runtime['memory_policy'])
    runtime['files'] = [dict(path=name.removeprefix('assets/browser-runtime/'),
        sha256=inputs.sha(data), bytes=len(data)) for name, data in entries.items()
        if name.startswith('assets/browser-runtime/') and name != RUNTIME_MANIFEST_PATH]


def bind_test_assets(test, runtime):
    """Use a tiny, independently pinned text resource in SDK-free builder tests."""
    from unittest.mock import patch
    name = 'share/pinyin/pinyin.txt'
    data = inputs.read(launch.PROJECT, pinyin.payload_sources()[name])
    pin = dict(sha256=inputs.sha(data), bytes=len(data))
    descriptor = dict(inputs={}, payload={name: pin})
    runtime['runtime_assets'] = runtime.setdefault('launcher_inputs', {})['runtime_assets'] = descriptor
    # Only substitute the external inventory. ZIP contents, receipts, and
    # launch admission still go through the production implementations.
    test.enterContext(patch('runtime_assets.collect', return_value=descriptor))


def archive_entries(archive):
    if not zipfile.is_zipfile(archive):
        return {}
    with zipfile.ZipFile(archive) as package:
        names = package.namelist()
        assert len(names) == len(set(names)), 'Fixture must not contain duplicate entries'
        return {name: package.read(name) for name in names}


def write_entries(archive, entries):
    with zipfile.ZipFile(archive, 'w') as package:
        for name, data in entries.items():
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = (stat.S_IFREG | (0o600 if name == launch.UPLOAD_PATH else 0o644)) << 16
            package.writestr(info, data)


def seal_launch_fixture(archive, receipt, *, runtime=None, manifest=None, jsapi=None, jsapi_build=None):
    """Seal actual ZIP bytes, never mock or disable production launch admission."""
    archive = Path(archive)
    entries = archive_entries(archive)
    if runtime is None:
        runtime = json.loads(entries.get(RUNTIME_MANIFEST_PATH, b'{}'))
    runtime.setdefault('engine', 'pen_browser')
    runtime.setdefault('distribution_variant', 'cpu-clean')
    synthetic_build(runtime, entries, launch.PROJECT)
    if manifest is None:
        manifest = json.loads(entries.get('manifest.json', b'{}'))
    manifest.setdefault('appid', APP_ID)
    manifest.setdefault('version', launch.package_metadata()['version'])
    manifest.setdefault('props', {}).setdefault('browser_engine', 'chromium')
    manifest['props'].setdefault('browser_keyboard_renderer', 'chromium')
    manifest['props'].setdefault('development_no_sandbox', True)
    manifest['props'].setdefault('browser_distribution_target',
        'mali-only' if runtime['distribution_variant'] == 'gpu-private' else 'generic')
    entries['manifest.json'] = json.dumps(manifest).encode()
    entries[RUNTIME_MANIFEST_PATH] = json.dumps(runtime).encode()
    entries[JSAPI_PATH] = jsapi if jsapi is not None else entries.get(JSAPI_PATH,
        b'synthetic JSAPI bytes; host admission fixture only')
    if jsapi_build is None:
        jsapi_build = dict(schema=2, sha256=inputs.sha(entries[JSAPI_PATH]),
            source_inputs=inputs.jsapi_inputs(launch.PROJECT), compiler='synthetic host-test compiler')
    entries[JSAPI_RECEIPT_PATH] = json.dumps(jsapi_build).encode()
    entries.setdefault(launch.APP_PATH, launch.package_assets()[launch.APP_PATH])
    assets = {name: entries[name] for name in (launch.APP_PATH, launch.UPLOAD_PATH) if name in entries}
    contract = make_launch_contract(hashlib.sha256(entries[JSAPI_PATH]).hexdigest(),
        hashlib.sha256(entries[RUNTIME_MANIFEST_PATH]).hexdigest(), runtime=runtime,
        jsapi_build_text=entries[JSAPI_RECEIPT_PATH], assets=assets)
    raw = json.dumps(contract, indent=2).encode() + b'\n'
    entries[CONTRACT_PATH] = raw
    from pb_legal import PREFIX, legal_assets
    entries = {k: v for k, v in entries.items() if not k.startswith(PREFIX)}
    entries.update(legal_assets(launch.PROJECT, {row['path'] for row in runtime['files']},
                                 lambda name: entries['assets/browser-runtime/' + name]))
    receipt['license_index_sha256'] = inputs.sha(entries[PREFIX + 'index.json'])
    write_entries(archive, entries)
    receipt.update(appid=APP_ID, launch_contract_sha256=hashlib.sha256(raw).hexdigest(),
        log_upload_configured=launch.UPLOAD_PATH in assets,
        jsapi_sha256=contract['jsapi_sha256'], runtime_manifest_sha256=contract['runtime_manifest_sha256'],
        jsapi_build_sha256=contract['jsapi_build_sha256'],
        archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest())
    (archive.parent / 'package-receipt.json').write_text(json.dumps(receipt))
    return receipt


def update_launch_fixture(archive, receipt_changes=None, runtime_changes=None):
    """Change synthetic feature intent while preserving every other artifact binding."""
    archive=Path(archive)
    receipt=json.loads((archive.parent/'package-receipt.json').read_text())
    runtime=json.loads(archive_entries(archive)[RUNTIME_MANIFEST_PATH])
    receipt.update(receipt_changes or {})
    for name,value in (runtime_changes or {}).items():
        if isinstance(value,dict) and isinstance(runtime.get(name),dict):runtime[name].update(value)
        else:runtime[name]=value
    seal_launch_fixture(archive,receipt,runtime=runtime)
    return receipt,runtime
