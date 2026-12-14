# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Policy fixtures deliberately do not certify browser ELF/security acceptance."""
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import warnings
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import verify_public_archive as policy
from pb_legal import legal_assets

PROJECT = Path(__file__).resolve().parents[1]


def runtime_fixture(mali=None):
    payload = {name: b'policy fixture, not a browser executable'
               for name in ('pen_browser', 'pen-update-verify', 'browser-supervisor', 'libexec/browser-spawn')}
    payload['runtime-capabilities'] = b'gpu-private\n' if mali else b'cpu-clean\n'
    manifest = dict(engine='pen_browser', launcher='native_supervisor',
                    distribution_variant='gpu-private' if mali else 'cpu-clean',
                    runtime_features={'packaged_mali': bool(mali)},
                    gpu_kernel_policy='existing-device-only' if mali else 'not-packaged',
                    mali_redistribution=copy.deepcopy(mali),
                    gpu_library_scope={'default': 'scoped', 'scoped_accepted': True},
                    platform={'available': 'cooperative', 'hardware_accepted': True,
                              'input_integrity_accepted': True},
                    release_accepted=True, sandbox_accepted=True, public_delivery_blocked=None)
    # Non-executable policy fixtures, not a real upstream scan or legal approval.
    manifest['source'] = {'revision': 'a' * 40}
    manifest['unstripped_content_sha256'] = hashlib.sha256(b'unstripped fixture').hexdigest()
    manifest['engine_build'] = {'kind': 'completed_engine_build_v1',
                              'outputs': {'pen_browser': manifest['unstripped_content_sha256']}}
    originals = {'LICENSE': b'Engine fixture notice', 'third_party/LICENSE': b'Dependency fixture notice'}
    prefix = policy.ENGINE_NOTICES.removeprefix(policy.PREFIX)
    outputs = {'THIRD_PARTY_LICENSES.txt': b'Engine fixture notice\nDependency fixture notice'}
    outputs.update({'original-notices/' + name: value for name, value in originals.items()})
    notice = dict(kind='chromium-engine-license-audit-v1', discovery_complete=True,
        upstream_had_errors=False, target='//pen_browser', shipped_only=True,
        source_revision=manifest['source']['revision'], engine_build=manifest['engine_build'],
        license_files={name: dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data))
                       for name, data in originals.items()},
        components=[dict(name=name, url='https://fixture.invalid', license='MIT', files=[name]) for name in originals],
        outputs={name: hashlib.sha256(data).hexdigest() for name, data in outputs.items()})
    payload.update({prefix + name: data for name, data in outputs.items()})
    payload[prefix + 'notice-manifest.json'] = json.dumps(notice).encode()
    return payload, manifest


def startup_fixture():
    return dict(props=dict(browser_engine='chromium', development_no_sandbox=False, browser_distribution_target='generic',
        browser_diagnostics=False, browser_diagnostic_capture=False, browser_test_url='',
        browser_diagnostic_timeout_seconds=0, browser_gpu_startup_override=''))


def write_runtime(path, payload, manifest, startup=...):
    manifest = copy.deepcopy(manifest)
    manifest['files'] = [dict(path=name, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
                         for name, data in sorted(payload.items())]
    with zipfile.ZipFile(path, 'w') as archive:
        for name, data in payload.items():
            archive.writestr(policy.PREFIX + name, data)
        for name, data in legal_assets(PROJECT, set(payload), payload.__getitem__).items():
            archive.writestr(name, data)
        archive.writestr(policy.MANIFEST, json.dumps(manifest))
        if startup is ...:
            startup = startup_fixture()
            startup['props']['browser_distribution_target'] = (
                'mali-only' if manifest['distribution_variant'] == 'gpu-private' else 'generic')
        template = (PROJECT / 'src/pages/frame/terms.vue').read_text().split('</template>')[0]
        archive.writestr('frame.js', 'fixture: browserTermsV1 decideTerms mali-only ' + template)
        if startup is not None:
            archive.writestr(policy.APP_MANIFEST, startup if isinstance(startup,bytes) else json.dumps(startup))


class ArchiveTestCase(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.archive = self.root / 'fixture.amr'


class PublicArchivePolicyTests(ArchiveTestCase):
    def test_terms_revision_and_material_disclosures_are_required(self):
        payload, manifest = runtime_fixture()
        write_runtime(self.archive, payload, manifest)
        with zipfile.ZipFile(self.archive) as archive:
            original = archive.read('frame.js').decode()
        manifest['sandbox_accepted'] = False
        manifest['runtime_features']['packaged_mali'] = True
        startup = dict(development_no_sandbox=True, distribution_target='mali-only')
        for phrase in ('条款版本 1.1', '重点摘要', '需另行同意', '2 MiB', '停止记录或清空日志',
                       '更新服务器异常报告', '各有独立开关', '总开关', '来源 IP', '不跟随浏览器代理',
                       '检测默认关闭', '绕过代理直连', '未启用 Chromium 沙箱', 'Arm 授权 Mali GPU',
                       '自动回退不改变适用范围'):
            with self.subTest(phrase=phrase), zipfile.ZipFile(self.archive, 'w') as archive:
                archive.writestr('frame.js', original.replace(phrase, '1.0'))
                with self.assertRaisesRegex(ValueError, 'first-run disclosure'):
                    policy.check_disclosure(archive, {'frame.js': archive.getinfo('frame.js')},
                                            manifest, startup, dict(warnings=[], blockers=[]))

    def test_mali_permission_is_indexed_and_required_without_clearing_release_gates(self):
        payload, manifest = runtime_fixture()
        write_runtime(self.archive, payload, manifest)
        name = 'LICENSES/Pb-Mali-Linking-Exception-1.0.txt'
        raw = (PROJECT/name).read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        with zipfile.ZipFile(self.archive) as package:
            files = {k: package.read(k) for k in package.namelist()}
        key = 'assets/pb-legal/'+name
        self.assertEqual(files[key], raw)
        self.assertEqual(files['assets/pb-legal/texts/'+sha+'.txt'], raw)
        entries = json.loads(files['assets/pb-legal/index.json'])['entries']
        self.assertEqual([r['section'] for r in entries if r['sha256'] == sha], ['project'])
        for replacement in (None, b'wrong terms'):
            with zipfile.ZipFile(self.archive, 'w') as package:
                for path, data in files.items():
                    if path != key:
                        package.writestr(path, data)
                    elif replacement is not None:
                        package.writestr(key, replacement)
            with self.assertRaisesRegex(ValueError, 'license'):
                policy.inspect_archive(self.archive)

    def test_missing_update_verifier_is_rejected(self):
        payload, manifest = runtime_fixture()
        del payload['pen-update-verify']
        write_runtime(self.archive, payload, manifest)
        with self.assertRaisesRegex(ValueError, 'Missing production runtime entry: pen-update-verify'):
            policy.inspect_archive(self.archive)

    def test_cpu_policy_fixture_passes_but_no_flag_is_forged_for_real_artifacts(self):
        payload, manifest = runtime_fixture()
        write_runtime(self.archive, payload, manifest)
        result = policy.inspect_archive(self.archive)
        self.assertTrue(result['public_policy_passed'])
        self.assertIsNone(result['mali_redistribution'])
        self.assertEqual(result['archive_sha256'], hashlib.sha256(self.archive.read_bytes()).hexdigest())
        self.assertEqual(result['scope'], 'archive-integrity-and-declared-release-gates')

    def test_disclosed_sandbox_status_is_not_release_acceptance(self):
        payload, manifest = runtime_fixture()
        manifest['sandbox_accepted'] = False
        startup = startup_fixture()
        startup['props']['development_no_sandbox'] = True
        write_runtime(self.archive, payload, manifest, startup)
        report = policy.inspect_archive(self.archive)
        self.assertTrue(report['public_policy_passed'])
        self.assertFalse(report['sandbox_accepted'])
        self.assertFalse(report['miniapp_startup']['safe_configuration'])
        self.assertIn('Chromium sandbox disabled', report['warnings'])
        with zipfile.ZipFile(self.archive) as archive:
            with self.assertRaisesRegex(ValueError, 'first-run entry'):
                policy.check_disclosure(archive, {}, manifest, report['miniapp_startup'], report)
        with zipfile.ZipFile(self.archive,'w') as archive:
            archive.writestr('frame.js', 'startupNotice acknowledgeNotice Chromium')
            with self.assertRaisesRegex(ValueError, 'first-run disclosure'):
                policy.check_disclosure(archive, {'frame.js':archive.getinfo('frame.js')},
                                        manifest, report['miniapp_startup'], report)
        startup['props']['browser_distribution_target'] = 'mali-only'
        write_runtime(self.archive, payload, manifest, startup)
        with self.assertRaisesRegex(ValueError, 'distribution target'):
            policy.inspect_archive(self.archive)

    def test_incomplete_declared_gates_stay_blocked(self):
        payload, manifest = runtime_fixture()
        for changes in ({'release_accepted': False},
                        {'public_delivery_blocked': 'source audit incomplete'},
                        {'platform': {'available': 'cooperative', 'hardware_accepted': False}}):
            with self.subTest(changes=changes):
                write_runtime(self.archive, payload, dict(manifest, **changes))
                self.assertFalse(policy.inspect_archive(self.archive)['public_policy_passed'])

    def test_runtime_approval_flags_cannot_override_packaged_development_options(self):
        payload,manifest=runtime_fixture()
        cases=(('development_no_sandbox',True,'development no-sandbox'),
            ('browser_diagnostics',True,'browser diagnostics'),
            ('browser_diagnostic_capture',True,'diagnostic DRM capture'),
            ('browser_test_url','https://private.invalid/?token=NEVER_REPORT_THIS','diagnostic startup URL'),
            ('browser_diagnostic_timeout_seconds',600,'diagnostic lifetime deadline'),
            ('browser_gpu_startup_override','off','diagnostic GPU startup override'))
        for name,value,message in cases:
            startup=startup_fixture();startup['props'][name]=value
            write_runtime(self.archive,payload,manifest,startup)
            with self.subTest(name=name):
                result=policy.inspect_archive(self.archive)
                self.assertFalse(result['public_policy_passed'])
                self.assertFalse(result['miniapp_startup']['safe_configuration'])
                self.assertEqual(len(result['blockers']),1)
                self.assertIn(message,result['blockers'][0])
                self.assertNotIn('NEVER_REPORT_THIS',json.dumps(result))

    def test_missing_or_malformed_actual_startup_manifest_is_not_a_release(self):
        payload,manifest=runtime_fixture()
        for config in (None,{},dict(props=[]),dict(props=dict(browser_engine='wpe')),
            b'{"props":{"browser_engine":"chromium","browser_engine":"wpe"}}',b'not JSON',b''):
            write_runtime(self.archive,payload,manifest,config)
            with self.subTest(config=config),self.assertRaises(ValueError):policy.inspect_archive(self.archive)
        for key in startup_fixture()['props']:
            if key=='browser_engine':continue
            for wrong in (None,[],{},'false',1):
                config=startup_fixture();config['props'][key]=wrong
                if type(wrong) is type(startup_fixture()['props'][key]):continue
                write_runtime(self.archive,payload,manifest,config)
                with self.subTest(key=key,value=wrong),self.assertRaises(ValueError):policy.inspect_archive(self.archive)
        config=startup_fixture();config['props']['browser_diagnostic_timeout_seconds']=False
        write_runtime(self.archive,payload,manifest,config)
        with self.assertRaisesRegex(ValueError,'browser_diagnostic_timeout_seconds'):policy.inspect_archive(self.archive)
        write_runtime(self.archive,payload,manifest,b' '* (8*1024**2+1))
        with self.assertRaisesRegex(ValueError,'oversized MiniApp'):policy.inspect_archive(self.archive)

    def test_unused_source_configuration_cannot_mask_the_compiled_launch_properties(self):
        payload,manifest=runtime_fixture()
        startup=startup_fixture();startup['props']['development_no_sandbox']=True
        write_runtime(self.archive,payload,manifest,startup)
        with zipfile.ZipFile(self.archive,'a') as archive:
            archive.writestr('src/app.json',json.dumps(startup_fixture()))
        self.assertIn('development no-sandbox',policy.inspect_archive(self.archive)['blockers'][0])

    def test_release_flags_do_not_replace_engine_notices(self):
        payload, manifest = runtime_fixture()
        prefix = policy.ENGINE_NOTICES.removeprefix(policy.PREFIX)
        for name in list(payload):
            if name.startswith(prefix): del payload[name]
        write_runtime(self.archive, payload, manifest)
        result = policy.inspect_archive(self.archive)
        self.assertEqual(result['blockers'], ['GN engine third-party notices incomplete'])
        self.assertFalse(result['public_policy_passed'])

    def test_unpromoted_reader_is_not_approved_by_release_flags_or_hiding_metadata(self):
        for marker,payload_present in ((True,True),(True,False),(False,True)):
            payload,manifest=runtime_fixture()
            if marker:manifest['visibility_reader']='alpha-v1'
            if payload_present:payload['libexec/pen-alpha-reader']=b'not an approved helper'
            write_runtime(self.archive,payload,manifest)
            result=policy.inspect_archive(self.archive)
            self.assertFalse(result['public_policy_passed'])
            self.assertIn('Experimental CPU alpha reader is not public-release accepted',result['blockers'])

    def test_gpu_reader_requires_independent_acceptance_even_when_metadata_hidden(self):
        for name in (None,'libexec/pen-gpu-reader.so','visibility-gpu'):
            payload,manifest=runtime_fixture()
            if name is None:manifest['visibility_gpu']='gpu-v1'
            else:payload[name]=b'unpromoted GPU read experiment'
            write_runtime(self.archive,payload,manifest)
            result=policy.inspect_archive(self.archive)
            self.assertFalse(result['public_policy_passed'])
            self.assertIn('Experimental GPU visibility reader is not public-release accepted',result['blockers'])

    def test_repaint_experiments_cannot_be_promoted_by_declared_release_flags(self):
        payload,manifest=runtime_fixture()
        for trial in (7,11,13,True,'11','13'):
            for changes in (dict(repaint_window_trial_ms=trial),
                    dict(platform=dict(manifest['platform'],build=dict(repaint_window_trial_ms=trial))),
                    dict(platform=dict(manifest['platform'],build=dict(compile_command=['clang','-DPEN_REPAINT_WINDOW_TRIAL='+str(trial)])))):
                write_runtime(self.archive,payload,dict(manifest,**changes))
                result=policy.inspect_archive(self.archive)
                self.assertFalse(result['public_policy_passed'])
                self.assertIn('Experimental repaint window is not public-release accepted',result['blockers'])

    def test_malformed_repaint_arguments_fail_closed_even_with_python_optimization(self):
        payload,manifest=runtime_fixture()
        for command in (None,True,17,{},'clang -DPEN_REPAINT_WINDOW_TRIAL=11',[17],
                ['clang','-DPEN_REPAINT_WINDOW_TRIAL'],['clang','-DPEN_REPAINT_WINDOW_TRIAL=True'],
                ['clang','-DPEN_REPAINT_WINDOW_TRIAL='],['clang','-D','PEN_REPAINT_WINDOW_TRIAL=11']):
            candidate=copy.deepcopy(manifest);candidate['platform']['build']={'compile_command':command}
            write_runtime(self.archive,payload,candidate)
            with self.subTest(command=command):
                result=policy.inspect_archive(self.archive)
                self.assertFalse(result['public_policy_passed'])
                self.assertIn('Experimental repaint window is not public-release accepted',result['blockers'])
        for build in (None,False,[],17):
            candidate=copy.deepcopy(manifest);candidate['platform']['build']=build
            write_runtime(self.archive,payload,candidate)
            self.assertFalse(policy.inspect_archive(self.archive)['public_policy_passed'])

    def test_tile_raster_trial_cannot_hide_in_a_release_archive(self):
        for version,marker in (('cpu-tiles-v1',False),(None,True),('unknown',False),(False,False)):
            payload,manifest=runtime_fixture()
            if version is not None:manifest['tile_raster_trial']=version
            if marker:payload['tile-raster-policy']=b'cpu-tiles-v1\n'
            write_runtime(self.archive,payload,manifest)
            result=policy.inspect_archive(self.archive)
            self.assertFalse(result['public_policy_passed'])
            self.assertIn('Experimental tile raster policy is not public-release accepted',result['blockers'])

    def test_code_cache_trial_cannot_be_approved_by_manifest_release_flags(self):
        for version,marker in (('profile-v1',True),('profile-v1',False),(None,True)):
            payload,manifest=runtime_fixture()
            if version is not None:manifest['generated_code_cache_trial']=version
            if marker:payload['generated-code-cache-policy']=b'profile-v1\n'
            write_runtime(self.archive,payload,manifest)
            result=policy.inspect_archive(self.archive)
            self.assertIn('Generated code-cache trial is not public-release accepted',result['blockers'])

    def test_allocation_diagnostic_cannot_hide_behind_release_flags_or_missing_metadata(self):
        for name in (None, 'gbm-allocation-trace', 'libexec/libpen-gbm-allocation-trace.so'):
            payload, manifest = runtime_fixture()
            if name is None:manifest['gbm_allocation_trace']='bounded-v1'
            else:payload[name]=b'diagnostic fixture'
            write_runtime(self.archive, payload, manifest)
            with self.subTest(name=name):
                result=policy.inspect_archive(self.archive)
                self.assertFalse(result['public_policy_passed'])
                self.assertIn('GPU allocation diagnostics must not enter a public release',result['blockers'])

    def test_unpromoted_copy_is_blocked_even_without_metadata(self):
        for name in (None,'libexec/pen-vis-copy','visibility-transfer','libexec/visibility/librga.so.2'):
            payload,manifest=runtime_fixture()
            if name is None:manifest['visibility_transfer']='worker-v1'
            else:payload[name]=b'unpromoted experiment'
            write_runtime(self.archive,payload,manifest)
            result=policy.inspect_archive(self.archive)
            self.assertFalse(result['public_policy_passed'])
            self.assertIn('Experimental visibility copy is not public-release accepted',result['blockers'])

    def test_notice_discovery_source_and_file_bindings(self):
        original, manifest = runtime_fixture()
        prefix = policy.ENGINE_NOTICES.removeprefix(policy.PREFIX)
        key = prefix + 'notice-manifest.json'
        for field, value in (('discovery_complete', False), ('upstream_had_errors', True),
                ('source_revision', 'b' * 40), ('engine_build', {}), ('license_files', {}),
                ('components', []), ('outputs', {})):
            payload = dict(original); notice = json.loads(payload[key]); notice[field] = value
            payload[key] = json.dumps(notice).encode()
            write_runtime(self.archive, payload, manifest)
            with self.subTest(field=field), self.assertRaises(ValueError): policy.inspect_archive(self.archive)
        for name in ('THIRD_PARTY_LICENSES.txt', 'original-notices/LICENSE'):
            payload = dict(original); payload[prefix + name] = b'rehashed different notice'
            write_runtime(self.archive, payload, manifest)
            with self.subTest(name=name), self.assertRaises(ValueError): policy.inspect_archive(self.archive)

    def test_unlisted_or_aliased_notice_cannot_be_hidden_in_a_rehashed_bundle(self):
        original, manifest = runtime_fixture()
        prefix = policy.ENGINE_NOTICES.removeprefix(policy.PREFIX)
        for path in ('unlisted.txt', 'original-notices/extra-LICENSE'):
            write_runtime(self.archive, {**original, prefix + path: b'extra'}, manifest)
            with self.subTest(path=path), self.assertRaises(ValueError): policy.inspect_archive(self.archive)

    def test_supplemental_metadata_cannot_exclude_changed_or_extra_resource_paks(self):
        original, manifest = runtime_fixture()
        key = policy.ENGINE_NOTICES.removeprefix(policy.PREFIX) + 'notice-manifest.json'
        original['pen_browser.pak'] = b'non-GRIT policy resource fixture'
        notice = json.loads(original[key])
        notice['metadata_profile'] = dict(kind='pen-engine-license-profile-v1',
            source_revision=manifest['source']['revision'], profile_sha256='c' * 64)
        notice['resource_scope'] = dict(kind='pen-shipped-resource-scope-v1', complete=True,
            shipping_paks={'pen_browser.pak': hashlib.sha256(original['pen_browser.pak']).hexdigest()})
        original[key] = json.dumps(notice).encode()
        write_runtime(self.archive, original, manifest)
        self.assertTrue(policy.inspect_archive(self.archive)['public_policy_passed'])
        for name, data in (('pen_browser.pak', b'rehashed changed resources'), ('extra.pak', b'extra')):
            write_runtime(self.archive, {**original, name: data}, manifest)
            with self.subTest(name=name), self.assertRaises(ValueError): policy.inspect_archive(self.archive)

    def test_declared_engine_notice_binding_must_match_actual_bundle(self):
        payload, manifest = runtime_fixture()
        write_runtime(self.archive, payload, manifest)
        summary = policy.inspect_archive(self.archive)['engine_notices']
        manifest['engine_notices'] = summary
        write_runtime(self.archive, payload, manifest)
        self.assertTrue(policy.inspect_archive(self.archive)['public_policy_passed'])
        for claim in (None, dict(summary, components=999)):
            write_runtime(self.archive, payload, dict(manifest, engine_notices=claim))
            with self.subTest(claim=claim), self.assertRaises(ValueError): policy.inspect_archive(self.archive)

    def test_runtime_bytes_inventory_and_capabilities_are_not_just_claims(self):
        payload, manifest = runtime_fixture()
        for name, content in (('pen_browser', b'changed'), ('unlisted', b'new')):
            write_runtime(self.archive, payload, manifest)
            with warnings.catch_warnings(), zipfile.ZipFile(self.archive, 'a') as archive:
                warnings.simplefilter('ignore', UserWarning)
                archive.writestr(policy.PREFIX + name, content)
            with self.subTest(name=name), self.assertRaises(ValueError):
                policy.inspect_archive(self.archive)
        for changes in ({'mali_redistribution': {'grant': 'conditional-redistribution'}},
                        {'runtime_features': {'packaged_mali': True}},
                        {'distribution_variant': 'gpu-private'}, {'launcher': 'diagnostic_shell'}):
            write_runtime(self.archive, payload, dict(manifest, **changes))
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                policy.inspect_archive(self.archive)
        write_runtime(self.archive, {**payload, 'runtime-capabilities': b'gpu-private\n'}, manifest)
        with self.assertRaisesRegex(ValueError, 'marker'):
            policy.inspect_archive(self.archive)

    def test_path_aliases_links_special_entries_and_duplicates_are_rejected(self):
        for name in ('../outside', '/absolute', 'a\\b', 'a//b', 'a/./b', '.', 'a\nb'):
            with zipfile.ZipFile(self.archive, 'w') as archive:
                archive.writestr(name, b'not extracted')
            with self.subTest(name=name), self.assertRaises(ValueError):
                policy.inspect_archive(self.archive)
        for mode in (stat.S_IFLNK | 0o777, stat.S_IFIFO | 0o600):
            info = zipfile.ZipInfo('link-or-special')
            info.create_system = 3
            info.external_attr = mode << 16
            with zipfile.ZipFile(self.archive, 'w') as archive:
                archive.writestr(info, b'/outside')
            with self.subTest(mode=mode), self.assertRaisesRegex(ValueError, 'special'):
                policy.inspect_archive(self.archive)
        with warnings.catch_warnings(), zipfile.ZipFile(self.archive, 'w') as archive:
            warnings.simplefilter('ignore', UserWarning)
            archive.writestr('same', b'a')
            archive.writestr('same', b'b')
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            policy.inspect_archive(self.archive)

    def test_duplicate_json_fields_and_file_directory_collision_are_rejected(self):
        with zipfile.ZipFile(self.archive, 'w') as archive:
            archive.writestr(policy.MANIFEST, '{"release_accepted": false, "release_accepted": true}')
        with self.assertRaisesRegex(ValueError, 'Duplicate runtime JSON key'):
            policy.inspect_archive(self.archive)
        with zipfile.ZipFile(self.archive, 'w') as archive:
            archive.writestr('parent', b'file')
            archive.writestr('parent/child', b'not extracted')
        with self.assertRaisesRegex(ValueError, 'shadows'):
            policy.inspect_archive(self.archive)

    def test_crc_corruption_outside_runtime_is_not_accepted_as_an_intact_archive(self):
        with zipfile.ZipFile(self.archive, 'w') as archive:
            archive.writestr('README.md', b'crc-payload-unique')
        original = self.archive.read_bytes()
        self.assertEqual(original.count(b'crc-payload-unique'), 1)
        self.archive.write_bytes(original.replace(b'crc-payload-unique', b'crc-Payload-unique'))
        with self.assertRaises(zipfile.BadZipFile):
            policy.inspect_archive(self.archive)

    def test_unreviewed_modules_plugins_gpu_and_missing_manifest_are_rejected(self):
        for name in ('driver.ko', 'driver.ko.xz', 'driver.ko.zst',
                     'assets/wpe-runtime/gpu/modules/bifrost_kbase.ko',
                     'assets/browser-runtime/lib/libv4l-rkmpp.so',
                     'assets/wpe-runtime/gpu/mali/lib/libmali.so.1',
                     'assets/browser-runtime/pen_browser'):
            with zipfile.ZipFile(self.archive, 'w') as archive:
                archive.writestr(name, b'unreviewed fixture')
            with self.subTest(name=name), self.assertRaises(ValueError):
                policy.inspect_archive(self.archive)

    def test_real_node_entry_preserves_exit_codes_and_json_blockers(self):
        payload, manifest = runtime_fixture()
        manifest['sandbox_accepted'] = False
        write_runtime(self.archive, payload, manifest)
        result = subprocess.run(['node', str(PROJECT / 'scripts/verify_public_archive.mjs'),
                                 str(self.archive), '--json'], text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)['warnings'], ['Sandbox acceptance unverified'])
        manifest['release_accepted'] = False
        write_runtime(self.archive, payload, manifest)
        result = subprocess.run(['node', str(PROJECT / 'scripts/verify_public_archive.mjs'),
                                 str(self.archive), '--json'], text=True, capture_output=True)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertTrue(json.loads(result.stdout)['blockers'])
        manifest['release_accepted'] = True
        manifest['sandbox_accepted'] = True
        write_runtime(self.archive, payload, manifest)
        passed = subprocess.run(['node', str(PROJECT / 'scripts/verify_public_archive.mjs'),
                                 str(self.archive)], text=True, capture_output=True)
        self.assertEqual(passed.returncode, 0, passed.stderr)


MALI_STAGE = Path(os.environ['CHROMIUM_GPU_TEST_STAGE']).resolve(strict=True) if os.environ.get('CHROMIUM_GPU_TEST_STAGE') else None


@unittest.skipUnless(MALI_STAGE is not None,
                     'Set CHROMIUM_GPU_TEST_STAGE to a verified standalone Mali stage')
class LicensedMaliArchiveTests(ArchiveTestCase):
    def gpu_fixture(self):
        source = MALI_STAGE
        record = policy.collect_mali_inputs(source)
        payload, manifest = runtime_fixture(record)
        payload.update({name: (source / name).read_bytes() for name in record['files']})
        return payload, manifest

    def test_require_independent_helpers_and_stage(self):
        payload, manifest = self.gpu_fixture()
        write_runtime(self.archive, payload, manifest)
        with self.assertRaisesRegex(ValueError, 'local Mali build stage'):
            policy.inspect_archive(self.archive)
        for name in (policy.HELPER_RECEIPT, 'libexec/pen-gpu-probe'):
            write_runtime(self.archive, {**payload, name: b'wrong helper'}, manifest)
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Mali build evidence'):
                policy.inspect_archive(self.archive, mali_stage=MALI_STAGE)

    def test_license_verified_gpu_is_not_rejected_because_of_its_variant_name(self):
        payload, manifest = self.gpu_fixture()
        write_runtime(self.archive, payload, manifest)
        result = policy.inspect_archive(self.archive, mali_stage=MALI_STAGE)
        self.assertTrue(result['public_policy_passed'])
        self.assertEqual(result['mali_redistribution'], manifest['mali_redistribution'])
        self.assertFalse(result['mali_redistribution']['kernel_modules_covered'])

    def test_licensed_gpu_still_needs_hardware_and_source_acceptance(self):
        payload, manifest = self.gpu_fixture()
        manifest.update(release_accepted=False, sandbox_accepted=False,
                        platform={'available': 'cooperative', 'hardware_accepted': False},
                        gpu_library_scope={'default': 'scoped', 'scoped_accepted': False})
        write_runtime(self.archive, payload, manifest)
        result = policy.inspect_archive(self.archive, mali_stage=MALI_STAGE)
        self.assertFalse(result['public_policy_passed'])
        self.assertEqual(len(result['blockers']), 3)
        self.assertFalse(result['sandbox_accepted'])
        self.assertEqual(result['mali_redistribution']['grant'], 'conditional-redistribution')

    def test_rehashed_tampered_payload_and_forged_authorization_are_rejected(self):
        payload, manifest = self.gpu_fixture()
        for name in ('gpu/mali/lib/libmali.so.1',
                     'share/licenses/mali/END_USER_LICENCE_AGREEMENT.txt',
                     'share/licenses/mali/source.json'):
            write_runtime(self.archive, {**payload, name: b'rehashed unreviewed bytes'}, manifest)
            with self.subTest(name=name), self.assertRaises(subprocess.CalledProcessError):
                policy.inspect_archive(self.archive, mali_stage=MALI_STAGE)
        manifest['mali_redistribution']['whole_runtime_release_accepted'] = True
        write_runtime(self.archive, payload, manifest)
        with self.assertRaisesRegex(ValueError, 'authorization record'):
            policy.inspect_archive(self.archive, mali_stage=MALI_STAGE)

    def test_archive_path_replacement_during_real_license_verification_is_rejected(self):
        payload, manifest = self.gpu_fixture()
        write_runtime(self.archive, payload, manifest)
        replacement = self.root / 'replacement.amr'
        shutil.copyfile(self.archive, replacement)
        real = policy.collect_mali_inputs
        def replace_after_verification(root):
            result = real(root)
            replacement.replace(self.archive)
            return result
        with patch.object(policy, 'collect_mali_inputs', replace_after_verification):
            with self.assertRaisesRegex(ValueError, 'replaced'):
                policy.inspect_archive(self.archive, mali_stage=MALI_STAGE)

    def test_same_open_archive_mutation_is_also_rejected(self):
        payload, manifest = self.gpu_fixture()
        write_runtime(self.archive, payload, manifest)
        real = policy.collect_mali_inputs
        def touch_after_verification(root):
            result = real(root)
            saved = self.archive.stat()
            os.utime(self.archive, ns=(saved.st_atime_ns, saved.st_mtime_ns + 1000000))
            return result
        with patch.object(policy, 'collect_mali_inputs', touch_after_verification):
            with self.assertRaisesRegex(ValueError, 'changed'):
                policy.inspect_archive(self.archive, mali_stage=MALI_STAGE)


if __name__ == '__main__':
    unittest.main()
