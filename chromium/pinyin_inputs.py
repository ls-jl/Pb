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
"""Build-bound Views pinyin resources; historical inspection never upgrades a runtime."""
import hashlib
import json
from pathlib import Path
import shutil
import stat

PROJECT = Path(__file__).resolve().parents[1]
VERSION = 'views-pinyin-v3'
MARKER = 'keyboard-backend'
PREFIX = 'chromium/input-method/'
RESOURCES = ('pinyin.txt', 'dictionary.data')
LICENSES = ('PenChat-LICENSE', 'PenChat-NOTICE', 'rime-pinyin-simp-LICENSE')
LOCKS = ('import-lock.json', 'dictionary-lock.json')
LEGACY_LICENSES = ('libpinyinime-LICENSE', *LICENSES)
LEGACY_LOCKS = ('import-lock.json', 'source-lock.json', 'dictionary-lock.json')
LEGACY_VENDOR = ('src/pinyin_ime.cpp', 'include/pinyin_ime.h', 'src/utf8.cpp', 'src/utf8.h')
# Historical source hashes and notices remain in the checkout, not in v3 payloads.
IMPORTS = tuple('resources/'+name for name in RESOURCES) + tuple('licenses/'+name for name in LEGACY_LICENSES) + (
    'provenance/source-lock.json', 'provenance/dictionary-lock.json',
    'provenance/prepare-pinyin-dictionary.py', 'provenance/PenChat-THIRD_PARTY_NOTICES.md')
LEGACY_IMPORTS = (*IMPORTS, *('vendor/libpinyinime/'+name for name in LEGACY_VENDOR),
    'provenance/penchat.patch', 'provenance/PenChat-pinyin.cpp', 'provenance/libpinyinime-README.md')
OVERLAYS = ('embedder', 'media', 'encoder', 'shared', 'input-method')
POLICIES = ('chromium/pinyin_inputs.py', 'chromium/runtime_policy.py', 'chromium/stage_embedder.py')
LEGACY_KEYBOARD_SOURCES = ('pen_native_keyboard.h', 'pen_native_keyboard.cc',
    'pen_native_keyboard_local.cc', 'pen_local_keyboard_view.h',
    'pen_local_keyboard_view.cc', 'pen_local_keyboard_layout.h')
KEYBOARD_SOURCES = (*LEGACY_KEYBOARD_SOURCES,
    'pen_local_keyboard_modes.h', 'pen_local_keyboard_modes.cc',
    'pen_local_keyboard_surface.h', 'pen_local_keyboard_theme.h', 'pen_screen_safety.h',
    'pen_local_keyboard_preview.h', 'pen_local_keyboard_preview.cc')
COMMON_SOURCES = ('BUILD.gn', 'pen_pinyin_engine.h', 'pen_pinyin_engine.cc',
    *('resources/'+name for name in RESOURCES), *('licenses/'+name for name in LICENSES))
ENGINE_SOURCES = (*COMMON_SOURCES, 'pen_pinyin_decoder.cc', 'pen_pinyin_decoder.h')
LEGACY_SOURCES = (*COMMON_SOURCES, 'licenses/libpinyinime-LICENSE',
    *('vendor/libpinyinime/'+name for name in LEGACY_VENDOR))


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _relative(name):
    assert type(name) is str and name and Path(name).as_posix() == name and \
        not Path(name).is_absolute() and not set(name.split('/')) & {'..', '.', ''}, 'Pinyin unsafe path'
    return name


def _read(root, name, *, source=False):
    path = Path(root)/_relative(name)
    assert path.resolve(strict=True) == path.absolute(), 'Pinyin linked input: '+name
    mode = path.lstat().st_mode
    assert stat.S_ISREG(mode), 'Pinyin non-regular input: '+name
    assert source or not mode & 0o022, 'Pinyin writable payload: '+name
    return path.read_bytes()


def _record(data):
    return dict(sha256=_sha(data), bytes=len(data))


def payload_sources(legacy=False):
    """Only resources, full notices and locks travel with the runtime, not old UI."""
    result = {'share/pinyin/'+name: PREFIX+'resources/'+name for name in RESOURCES}
    result.update({'share/licenses/pen-pinyin/'+name: PREFIX+'licenses/'+name
                   for name in (LEGACY_LICENSES if legacy else LICENSES)})
    result.update({'share/licenses/pen-pinyin/provenance/'+name: PREFIX+'provenance/'+name
                   for name in (LEGACY_LOCKS if legacy else LOCKS)})
    return result


def _locks(locks, inputs, payload, legacy=False):
    import_lock, dictionary_lock = locks['import-lock.json'], locks['dictionary-lock.json']
    assert type(import_lock.get('version')) is int and import_lock['version'] == (1 if legacy else 2) and \
        type(import_lock.get('files')) is dict and \
        set(import_lock['files']) == set(LEGACY_IMPORTS if legacy else IMPORTS), 'Pinyin import inventory mismatch'
    for name, row in import_lock['files'].items():
        assert type(row) is dict and set(row) == {'origin', 'sha256', 'bytes'} and \
            type(row['origin']) is str and row['origin'] and type(row['bytes']) is int and row['bytes'] > 0, \
            'Pinyin invalid import record: '+name
        assert inputs.get(PREFIX+name) == row['sha256'], 'Pinyin import fingerprint mismatch: '+name
    if legacy:
        source_lock = locks['source-lock.json']
        assert source_lock.get('patch_sha256') == import_lock['files']['provenance/penchat.patch']['sha256'], \
            'Pinyin source patch mismatch'
        for name in LEGACY_VENDOR:
            assert source_lock['files'][name]['adapted_sha256'] == inputs[PREFIX+'vendor/libpinyinime/'+name], \
                'Pinyin adapted source mismatch'
    else:
        assert import_lock.get('decoder') == 'pb-indexed-v1' and \
            import_lock.get('previous_import_sha256') == 'b20d9afa056b1b67145cc7e59255dd2ad41059c782bceea06fe08b792d3e27e3', \
            'Unexpected pinyin decoder lineage'
        assert dictionary_lock.get('license') == 'Apache-2.0' and \
            dictionary_lock.get('revision') == '0c6861ef7420ee780270ca6d993d18d4101049d0' and \
            dictionary_lock.get('sha256') == 'e341598343a0f0f2035bb1aafc34a7f3bb7887deeecb3f60796262aaa2983e6b', \
            'Unexpected pinyin dictionary origin'
    assert set(dictionary_lock.get('resources', {})) == set(RESOURCES), 'Pinyin dictionary inventory mismatch'
    for name in RESOURCES:
        row = import_lock['files']['resources/'+name]
        assert dictionary_lock['resources'][name] == {key:row[key] for key in ('sha256', 'bytes')}, \
            'Pinyin dictionary lock mismatch'
    for target, source in payload_sources(legacy).items():
        assert payload[target]['sha256'] == inputs[source], 'Pinyin payload/source mismatch: '+target
        relative = source.removeprefix(PREFIX)
        if relative in import_lock['files']:
            assert payload[target] == {key:import_lock['files'][relative][key] for key in ('sha256', 'bytes')}, \
                'Pinyin payload/import mismatch: '+target


def collect(project=None):
    """Collect current source bytes, including all overlays used by stage_embedder."""
    project = Path(project or PROJECT).resolve(strict=True)
    inputs, overlay = {}, {}
    for directory in OVERLAYS:
        mapping_name = 'chromium/'+directory+'/overlay.json'
        raw = _read(project, mapping_name, source=True)
        inputs[mapping_name] = _sha(raw)
        mapping = json.loads(raw)
        assert type(mapping) is dict and mapping, 'Pinyin invalid overlay mapping'
        for name, destination in mapping.items():
            _relative(name); _relative(destination)
            assert destination.startswith('pen_browser/') and destination not in overlay, 'Pinyin duplicate/invalid overlay destination'
            source = name if directory == 'shared' else 'chromium/'+directory+'/'+name
            data = _read(project, source, source=True)
            inputs[source] = overlay[destination] = _sha(data)
    for name in KEYBOARD_SOURCES:
        assert overlay.get('pen_browser/'+name) == inputs.get('chromium/embedder/'+name) and \
            'chromium/embedder/'+name in inputs, 'Pinyin missing Views keyboard overlay: '+name
    for name in ENGINE_SOURCES:
        assert overlay.get('pen_browser/input_method/'+name) == inputs.get(PREFIX+name) and \
            PREFIX+name in inputs, 'Pinyin missing engine overlay: '+name
    assert {n.removeprefix('pen_browser/input_method/') for n in overlay
            if n.startswith('pen_browser/input_method/')} == set(ENGINE_SOURCES), 'Unexpected pinyin overlay'
    for name in (*IMPORTS, 'provenance/import-lock.json', 'README.md'):
        inputs[PREFIX+name] = _sha(_read(project, PREFIX+name, source=True))
    for directory in ('vendor', 'resources', 'licenses', 'provenance'):
        actual = {path.relative_to(project/'chromium/input-method').as_posix()
            for path in (project/'chromium/input-method'/directory).rglob('*') if path.is_symlink() or not path.is_dir()}
        expected = {name for name in (*IMPORTS, 'provenance/import-lock.json') if name.startswith(directory+'/')}
        assert actual == expected, 'Pinyin unpinned import inventory: '+directory
    for name in POLICIES:
        inputs[name] = _sha(_read(project, name, source=True))
    payload = {target:_record(_read(project, source, source=True)) for target, source in payload_sources().items()}
    payload[MARKER] = _record(b'chromium\n')
    locks = {name: json.loads(_read(project, PREFIX+'provenance/'+name, source=True)) for name in LOCKS}
    _locks(locks, inputs, payload)
    for name, row in locks['import-lock.json']['files'].items():
        assert _record(_read(project, PREFIX+name, source=True)) == {key:row[key] for key in ('sha256', 'bytes')}, \
            'Pinyin imported bytes mismatch: '+name
    return dict(version=VERSION, renderer='chromium', inputs=dict(sorted(inputs.items())),
        overlay_inputs=dict(sorted(overlay.items())), payload=dict(sorted(payload.items())))


def verify_build(embedder_inputs, engine_build, embedder_receipt, *, project=None):
    """Require the completed engine's real receipt, never synthesize or update it."""
    descriptor = collect(project)
    assert json.loads(embedder_receipt) == embedder_inputs == descriptor['overlay_inputs'], \
        'Pinyin source/overlay mismatch; rebuild the engine'
    digest = _sha(embedder_receipt)
    assert engine_build.get('kind') == 'completed_engine_build_v1' and engine_build.get('engine') == 'pen_browser' and \
        engine_build.get('inputs', {}).get('embedder_inputs') == digest, 'Pinyin engine build receipt mismatch; rebuild the engine'
    return dict(descriptor, engine_embedder_sha256=digest,
        engine_embedder_inputs_text=embedder_receipt.decode('utf-8'))


def install(root, descriptor, *, project=None):
    project = Path(project or PROJECT)
    assert {key:value for key, value in descriptor.items() if key not in
        ('engine_embedder_sha256', 'engine_embedder_inputs_text')} == collect(project), \
        'Pinyin source changed before staging'
    root = Path(root).absolute()
    assert root.resolve(strict=True) == root and root.is_dir(), 'Pinyin unsafe staging root'
    for target in descriptor['payload']:
        path = root/target
        assert not path.exists() and not path.is_symlink(), 'Pinyin existing payload: '+target
        parent = path.parent
        while parent != root:
            assert not parent.is_symlink() and (not parent.exists() or parent.is_dir()), 'Pinyin unsafe staging directory'
            parent = parent.parent
    for target, record in descriptor['payload'].items():
        path = root/target
        path.parent.mkdir(parents=True, exist_ok=True)
        assert path.parent.resolve(strict=True) == path.parent.absolute(), 'Pinyin linked staging directory'
        if target == MARKER:
            path.write_bytes(b'chromium\n')
        else:
            shutil.copyfile(project/payload_sources()[target], path)
        path.chmod(0o644)
        assert _record(_read(root, target)) == record, 'Pinyin copy fingerprint mismatch: '+target


def verify_runtime(root, manifest):
    """Verify sealed evidence without consulting today's checkout or changing files."""
    root = Path(root)
    if 'local_keyboard' not in manifest:
        assert not any((root/name).exists() or (root/name).is_symlink() for name in
            (MARKER, 'share/pinyin', 'share/licenses/pen-pinyin')), 'Pinyin unmarked runtime payload'
        assert not (manifest.get('engine') == 'pen_browser' and
            'chromium/pinyin_inputs.py' in manifest.get('helper_inputs', {})), 'Pinyin missing new runtime metadata'
        return False
    descriptor = manifest['local_keyboard']
    assert type(descriptor) is dict and set(descriptor) == {
        'version', 'renderer', 'inputs', 'overlay_inputs', 'payload',
        'engine_embedder_sha256', 'engine_embedder_inputs_text'}, 'Pinyin invalid metadata'
    assert descriptor['version'] in ('views-pinyin-v1', 'views-pinyin-v2', VERSION) and descriptor['renderer'] == 'chromium' and \
        manifest.get('engine') == 'pen_browser', 'Pinyin invalid runtime capability'
    inputs, overlay, payload = (descriptor[key] for key in ('inputs', 'overlay_inputs', 'payload'))
    assert type(inputs) is dict and inputs and type(overlay) is dict and overlay and type(payload) is dict, 'Pinyin invalid fingerprints'
    for name, digest in inputs.items():
        _relative(name)
        assert type(digest) is str and len(digest) == 64 and all(c in '0123456789abcdef' for c in digest), 'Pinyin invalid input hash'
    assert overlay == manifest.get('embedder_inputs'), 'Pinyin runtime overlay mismatch'
    receipt = descriptor['engine_embedder_inputs_text']
    assert type(receipt) is str and _sha(receipt.encode('utf-8')) == descriptor['engine_embedder_sha256'] and \
        json.loads(receipt) == overlay, 'Pinyin runtime overlay receipt mismatch'
    # Historical integrity uses its recorded generation, not today's inventory.
    # Current package admission below still requires collect()'s exact v3 data.
    legacy = descriptor['version'] != VERSION
    if not legacy:
        assert {n.removeprefix('pen_browser/input_method/') for n in overlay
                if n.startswith('pen_browser/input_method/')} == set(ENGINE_SOURCES), 'Unexpected pinyin overlay'
        assert not any(n.startswith(PREFIX+'vendor/') for n in inputs), 'Retired pinyin vendor input'
    required_sources = LEGACY_KEYBOARD_SOURCES if descriptor['version'] == 'views-pinyin-v1' else KEYBOARD_SOURCES
    required_sources = set(required_sources) | {name for name in KEYBOARD_SOURCES
        if 'chromium/embedder/'+name in inputs or 'pen_browser/'+name in overlay}
    for name in required_sources:
        assert 'chromium/embedder/'+name in inputs and overlay.get('pen_browser/'+name) == inputs['chromium/embedder/'+name], \
            'Pinyin missing bound Views overlay'
    for name in (LEGACY_SOURCES if legacy else ENGINE_SOURCES):
        assert PREFIX+name in inputs and overlay.get('pen_browser/input_method/'+name) == inputs[PREFIX+name], \
            'Pinyin missing bound engine overlay'
    engine = manifest.get('engine_build', {})
    assert engine.get('kind') == 'completed_engine_build_v1' and engine.get('engine') == 'pen_browser' and \
        engine.get('inputs', {}).get('embedder_inputs') == descriptor['engine_embedder_sha256'], 'Pinyin runtime engine binding mismatch'
    assert set(payload) == set(payload_sources(legacy)) | {MARKER}, 'Pinyin payload inventory mismatch'
    for target, record in payload.items():
        assert type(record) is dict and set(record) == {'sha256', 'bytes'} and type(record['bytes']) is int, 'Pinyin invalid payload record'
        assert _record(_read(root, target)) == record, 'Pinyin runtime fingerprint mismatch: '+target
        rows = [row for row in manifest.get('files', []) if row.get('path') == target]
        assert rows == [dict(path=target, **record)], 'Pinyin manifest inventory mismatch: '+target
    assert _read(root, MARKER) == b'chromium\n', 'Pinyin native backend marker mismatch'
    for directory in ('share/pinyin', 'share/licenses/pen-pinyin'):
        actual = {path.relative_to(root).as_posix() for path in (root/directory).rglob('*') if path.is_symlink() or not path.is_dir()}
        assert actual == {name for name in payload if name.startswith(directory+'/')}, 'Pinyin unexpected runtime payload'
    locks = {name: json.loads(_read(root, 'share/licenses/pen-pinyin/provenance/'+name))
             for name in (LEGACY_LOCKS if legacy else LOCKS)}
    _locks(locks, inputs, payload, legacy)
    for section in ('helper_inputs', 'launcher_inputs'):
        assert all(manifest.get(section, {}).get(name) == value for name, value in inputs.items()), \
            'Pinyin helper/launcher input mismatch'
        assert all(name in inputs for name in POLICIES), 'Pinyin missing policy fingerprints'
    assert manifest['launcher_inputs'].get('local_keyboard') == descriptor, 'Pinyin launcher capability mismatch'
    return True


def verify_package(root, manifest, *, project=None):
    assert manifest.get('engine') == 'pen_browser' and 'local_keyboard' in manifest, \
        'Reassemble Pen Browser with '+VERSION+' before packaging; no Falcon fallback'
    assert manifest['local_keyboard']['version'] == VERSION, 'Pinyin stale engine source/overlay generation'
    assert verify_runtime(root, manifest), 'Pinyin native keyboard capability required for packaging'
    # Historical integrity is intentionally weaker than current-source admission.
    descriptor = collect(project)
    assert all(manifest['local_keyboard'].get(key) == value for key, value in descriptor.items()), \
        'Pinyin stale engine source/overlay inputs; rebuild the engine and reassemble'
