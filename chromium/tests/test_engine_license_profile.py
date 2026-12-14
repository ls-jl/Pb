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
"""Exercise real route/resource checks with explicitly non-GRIT fixtures."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine_license_profile import COUNTERPARTS, prepare_profile, relative_path, unique_object, validate_routes, verify_counterparts, verify_resource_scope


class ProfileTests(unittest.TestCase):
    def test_keyboard_edit_profile_does_not_change_upstream_notice_decisions(self):
        root=Path(__file__).resolve().parents[1]
        old=json.loads((root/'licenses/engine-metadata-d309-update-bridge.json').read_text())
        new=json.loads((root/'licenses/engine-metadata-d309-keyboard-edit.json').read_text())
        before,after=old.pop('source_files'),new.pop('source_files')
        self.assertEqual(old,new)
        self.assertEqual(set(after)-set(before),{'pen_browser/pen_keyboard_grapheme.h',
                                                'pen_browser/pen_centered_ime.mojom'})
        self.assertEqual({k for k in before if before[k]!=after[k]}, {'pen_browser/BUILD.gn'})
        self.assertEqual(after['pen_browser/pen_centered_ime.mojom'],
                         '1b5d2451f7162470d9742fe54b30ca37ac03f529daeb1de9cbd451ea23e3970b')
        self.assertEqual(after['pen_browser/BUILD.gn'],
                         'f66527dfed17c4d7028b4bf82e02d3f6bcbcb12f6b08dd969a4d8caa6a00dadf')
        self.assertEqual(after['pen_browser/pen_keyboard_grapheme.h'],
                         '8333ab3f7f731d061400ec1693549a9b274f601edc32366a3f522476dc959f09')
    def test_internal_update_profile_only_binds_the_reviewed_native_row_interface(self):
        root=Path(__file__).resolve().parents[1]
        old=json.loads((root/'licenses/engine-metadata-d309-keyboard-edit.json').read_text())
        new=json.loads((root/'licenses/engine-metadata-d309-internal-update.json').read_text())
        before,after=old.pop('source_files'),new.pop('source_files')
        self.assertEqual(old,new)
        self.assertEqual(set(before),set(after))
        self.assertEqual({name for name in before if before[name]!=after[name]},
                         {'pen_browser/pen_centered_ime.mojom'})
        self.assertEqual(after['pen_browser/pen_centered_ime.mojom'],
                         '35f44c19dd8df8021a34336f39425f8af86ef1836db6b24acae94a6863c41ed0')
        self.assertEqual(after['pen_browser/BUILD.gn'],
                         'f66527dfed17c4d7028b4bf82e02d3f6bcbcb12f6b08dd969a4d8caa6a00dadf')
        self.assertEqual(after['pen_browser/pen_keyboard_grapheme.h'],
                         '8333ab3f7f731d061400ec1693549a9b274f601edc32366a3f522476dc959f09')
    def test_uid_profile_preserves_original_sources_and_notice_routes(self):
        root=Path(__file__).resolve().parents[1]
        old=json.loads((root/'licenses/engine-metadata-d309-native-ota-ui.json').read_text())
        new=json.loads((root/'licenses/engine-metadata-d309-local-extensions-uid.json').read_text())
        before,after=old.pop('source_files'),new.pop('source_files')
        self.assertEqual(old,new)
        self.assertEqual(set(after)-set(before),{'pen_browser/pen_process_resources.h',
                                                'pen_browser/pen-process-identity.h',
                                                'pen_browser/pen-keyboard-region.h',
                                                'pen_browser/pen_keyboard_edge_contacts.h',
                                                'pen_browser/pen_keyboard_edge_contacts.cc'})
        self.assertEqual({name for name in before if before[name]!=after[name]},
                         {'pen_browser/BUILD.gn','pen_browser/pen_centered_ime.mojom',
                          'third_party/blink/public/web/web_pen_internal_page.h'})
        self.assertEqual(after['pen_browser/BUILD.gn'],
                         '480d484cd887c7d7bb3892363083a2c4776e3957632c24d63834fb7c041a63f8')
        for name,path in {'pen_process_resources.h':'embedder/pen_process_resources.h',
                          'pen-process-identity.h':'shared/pen-process-identity.h',
                          'pen-keyboard-region.h':'shared/pen-keyboard-region.h',
                          'pen_keyboard_edge_contacts.h':'embedder/pen_keyboard_edge_contacts.h',
                          'pen_keyboard_edge_contacts.cc':'embedder/pen_keyboard_edge_contacts.cc',
                          'pen_keyboard_grapheme.h':'embedder/pen_keyboard_grapheme.h'}.items():
            data = subprocess.check_output(['git','show',
                'ddcb54e4a0d16efe886e5460f95aad4f564ec902:chromium/'+path],cwd=root)
            if name in ('pen-process-identity.h', 'pen-keyboard-region.h'):
                # Reconstruct only the historical header; the current profile
                # independently binds the exact bytes shipped today.
                notice = b'SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative'
                self.assertIn(notice, data.splitlines()[0])
                data = data.replace(notice, b'SPDX-License-Identifier: MIT', 1)
            self.assertEqual(after['pen_browser/'+name],hashlib.sha256(data).hexdigest())
    def test_profile_proxy_only_adds_owned_network_policy_and_gn_sources(self):
        root=Path(__file__).resolve().parents[1]
        old=json.loads((root/'licenses/engine-metadata-d309-live-rotation.json').read_text())
        new=json.loads((root/'licenses/engine-metadata-d309-profile-proxy.json').read_text())
        before,after=old.pop('source_files'),new.pop('source_files')
        self.assertEqual(old,new)
        added={'pen_browser/pen_proxy_config.cc','pen_browser/pen_proxy_config.h',
               'pen_browser/pen_proxy_endpoint.h'}
        self.assertEqual(set(after)-set(before),added)
        self.assertEqual({name for name in before if before[name]!=after[name]},
                         {'pen_browser/BUILD.gn'})
        # This reviewed historical profile must not track future local edits.
        expected={
            'pen_browser/BUILD.gn':'42e0fdd9ec3842bc04572e76cf9023f9dbc934ecfcf5f6b123cce0eaa837f9e6',
            'pen_browser/pen_proxy_config.h':'281abfaf90e6d5a7e3a907d6afb1a2fb8a0877143e0e083b5c9c3bd16158e381',
            'pen_browser/pen_proxy_config.cc':'ed1be4e5123700235c475409520133b76d34f0973081bbcb2c92c1c8ce97e661',
            'pen_browser/pen_proxy_endpoint.h':'fb3848b14d1a467d188986c57bc15c2c83f4399db74c9de8085d2598220759f7',
        }
        self.assertEqual({name:after[name] for name in added|{'pen_browser/BUILD.gn'}},expected)

    def test_current_window_profile_binds_every_declared_owned_overlay_source(self):
        from stage_embedder import inputs
        root=Path(__file__).resolve().parents[1]
        previous=json.loads((root/'licenses/engine-metadata-d309-window121.json').read_text())
        profile=json.loads((root/'licenses/engine-metadata-d309-capsule-origin.json').read_text())
        allowed={'pen_browser/'+name for name in ('pen_window.h','pen_window_internal.cc',
            'pen_window_menus.cc','pen_internal_history.h','pen_internal_page.cc',
            'pen_ui_model.h','pen_strings.cc','pen_capsule.h')}
        self.assertEqual({key for key,value in profile['source_files'].items()
            if value!=previous['source_files'].get(key)},allowed)
        for key in previous.keys() - {'source_files'}:
            self.assertEqual(profile[key],previous[key])
        for name,digest in previous['source_files'].items():
            if not name.startswith('pen_browser/'):
                self.assertEqual(profile['source_files'][name],digest)
        current=inputs()
        bilingual=json.loads((root/'licenses/engine-metadata-d309-bilingual.json').read_text())
        self.assertEqual({k:v for k,v in profile.items() if k!='source_files'},
                         {k:v for k,v in bilingual.items() if k!='source_files'})
        # Replaying old notice changes requires the original input hashes,
        # not the live hashes of implementation revisions.
        reviewed=json.loads(subprocess.check_output(['git','show',
            'f1830823acbe097f256e13c859a83fa00d5bf65e:docs/licensing/header-review.json'],
            cwd=root.parent))['files']
        native=json.loads((root.parent/'docs/licensing/native-bsd-review.json').read_bytes())['files']
        later=json.loads((root.parent/'docs/licensing/bsd-followup.json').read_bytes())['files']
        snapshot=json.loads((root.parent/'docs/licensing/bsd-snapshots.json').read_bytes())
        latest={**snapshot['files'], **snapshot['mixed']}
        closeout=json.loads((root.parent/'docs/licensing/bsd-closeout.json').read_bytes())
        final={**closeout['files'], **closeout['mixed']}
        changes={v['before']:v['after'] for n,v in reviewed.items()
                 if n not in native and n not in later and n not in latest and n not in final}
        self.assertEqual(bilingual['source_files'],{
            k:changes.get(v,v) if k.startswith('pen_browser/') else v
            for k,v in profile['source_files'].items()})
        profile=json.loads((root/'licenses/engine-metadata-d309-native-origin.json').read_text())
        pins={v['before']:v['after'] for v in native.values()}
        self.assertEqual(profile,dict(bilingual,source_files={
            k:pins.get(v,v) if k.startswith('pen_browser/') else v
            for k,v in bilingual['source_files'].items()}))
        prior=profile
        profile=json.loads((root/'licenses/engine-metadata-d309-bsd-followup.json').read_text())
        updates={n.replace('chromium/embedder/','pen_browser/'):v for n,v in later.items()}
        expected=prior['source_files'].copy()
        for name in expected.keys() & updates.keys():
            self.assertEqual(expected[name],updates[name]['before'])
            expected[name]=updates[name]['after']
        self.assertEqual(profile,dict(prior,source_files=expected))
        for suffix,batch in [('snapshots',latest),('closeout',final)]:
            prior=profile
            profile=json.loads((root/f'licenses/engine-metadata-d309-bsd-{suffix}.json').read_text())
            expected=prior['source_files'].copy()
            for path,row in batch.items():
                name=path.replace('chromium/embedder/','pen_browser/')
                if name in expected:
                    self.assertEqual(expected[name],row['before'])
                    expected[name]=row['after']
            self.assertEqual(profile,dict(prior,source_files=expected))
        prior=profile
        profile=json.loads((root/'licenses/engine-metadata-d309-privacy.json').read_text())
        updated={'pen_browser/pen_'+name for name in (
            'proxy_config.h','proxy_config.cc','announcements.h','announcements.cc',
            'window.cc','window.h','window_menus.cc','window_session.cc','window_update.cc','strings.cc')}
        expected=prior['source_files'].copy()
        for name in updated:
            self.assertNotEqual(expected[name],current[name][1])
            expected[name]=current[name][1]
        self.assertEqual(profile,dict(prior,source_files=expected))
        owned={name:digest for name,digest in profile['source_files'].items() if name.startswith('pen_browser/')}
        self.assertTrue(set(previous['source_files']) <= set(profile['source_files']))
        self.assertTrue({n for n in current if n.startswith('pen_browser/pen_window')} <= owned.keys())
        self.assertIn('pen_browser/pen_keyboard_edit.cc', owned)
        for name,digest in owned.items():
            self.assertIn(name,current)
            self.assertEqual(digest,current[name][1],name)

    def test_native_ota_ui_profile_only_adds_the_owned_dom_interface(self):
        root=Path(__file__).resolve().parents[1]
        old=json.loads((root/'licenses/engine-metadata-d309-internal-update.json').read_text())
        new=json.loads((root/'licenses/engine-metadata-d309-native-ota-ui.json').read_text())
        before,after=old.pop('source_files'),new.pop('source_files')
        self.assertEqual(old,new)
        self.assertEqual(set(after)-set(before),{'third_party/blink/public/web/web_pen_internal_page.h'})
        self.assertEqual({name for name in before if before[name]!=after[name]},
                         {'pen_browser/pen_centered_ime.mojom'})
        self.assertEqual(after['pen_browser/pen_centered_ime.mojom'],
                         '35a3c81f6fdc6e740d1d03818bd87aff932067efd2b3e0b9752ac073501511a3')
        self.assertEqual(after['third_party/blink/public/web/web_pen_internal_page.h'],
                         'a33611533962960dca258bf5dada4c58bc1896ffe675f11a8d84256b9035bfb1')
    def test_live_rotation_profile_only_rebinds_calibration_row_fields(self):
        root=Path(__file__).resolve().parents[1]
        old=json.loads((root/'licenses/engine-metadata-d309-local-extensions-uid.json').read_text())
        new=json.loads((root/'licenses/engine-metadata-d309-live-rotation.json').read_text())
        before,after=old.pop('source_files'),new.pop('source_files')
        self.assertEqual(old,new)
        self.assertEqual(set(before),set(after))
        self.assertEqual({name for name in before if before[name]!=after[name]},
                         {'pen_browser/pen_centered_ime.mojom',
                          'third_party/blink/public/web/web_pen_internal_page.h'})
        self.assertEqual(after['pen_browser/pen_centered_ime.mojom'],
                         '07acac64466ab9bef4b20e9cf6ef134992a5d430f143faad72fe97d3e61f576f')
        with tempfile.TemporaryDirectory() as temporary:
            for name in ('0820-native-internal-page-presentation.patch',
                         '0890-document-bound-internal-images.patch',
                         '0930-native-orientation-calibration-diagram.patch'):
                subprocess.run(['git','apply',
                    '--include=third_party/blink/public/web/web_pen_internal_page.h',
                    str(root/'patches'/name)],cwd=temporary,check=True)
            header=Path(temporary)/'third_party/blink/public/web/web_pen_internal_page.h'
            self.assertEqual(after['third_party/blink/public/web/web_pen_internal_page.h'],
                             hashlib.sha256(header.read_bytes()).hexdigest())
    def test_tab_navigation_profile_only_rebinds_the_reviewed_local_gn_source(self):
        root=Path(__file__).resolve().parents[1]
        old=json.loads((root/'licenses/engine-metadata-d309-memory-system.json').read_text())
        new=json.loads((root/'licenses/engine-metadata-d309-tab-navigation.json').read_text())
        self.assertEqual(set(old),set(new))
        for key in old.keys()-{'source_files'}:self.assertEqual(old[key],new[key],key)
        a,b=old['source_files'],new['source_files']
        self.assertEqual(set(a),set(b))
        self.assertEqual([key for key in a if a[key]!=b[key]],['pen_browser/BUILD.gn'])
        self.assertEqual(b['pen_browser/BUILD.gn'],'5ef6ebdf0b394b5630ae4fd9e7721b3721f524387d88dbf7a79e34d677a2d369')

    def test_session_restore_profile_only_binds_the_new_local_gn_source(self):
        root=Path(__file__).resolve().parents[1]
        old=json.loads((root/'licenses/engine-metadata-d309-tab-navigation.json').read_text())
        new=json.loads((root/'licenses/engine-metadata-d309-session-restore.json').read_text())
        self.assertEqual(set(old),set(new))
        for key in old.keys()-{'source_files'}:self.assertEqual(old[key],new[key],key)
        a,b=old['source_files'],new['source_files']
        self.assertEqual(set(a),set(b))
        self.assertEqual([key for key in a if a[key]!=b[key]],['pen_browser/BUILD.gn'])
        self.assertEqual(b['pen_browser/BUILD.gn'],'83ef9ef5299da0d512d892cfa535e878c003f75369c7e334f8e618b30a0920c5')

    def test_local_keyboard_profile_preserves_its_historical_gn_without_rewriting_old_profiles(self):
        root=Path(__file__).resolve().parents[1]
        old=json.loads((root/'licenses/engine-metadata-d309-tab-navigation.json').read_text())
        new=json.loads((root/'licenses/engine-metadata-d309-local-keyboard.json').read_text())
        self.assertEqual(set(old),set(new))
        for key in old.keys()-{'source_files'}:self.assertEqual(old[key],new[key],key)
        a,b=old['source_files'],new['source_files']
        self.assertEqual(set(a),set(b))
        self.assertEqual([key for key in a if a[key]!=b[key]],['pen_browser/BUILD.gn'])
        self.assertEqual(b['pen_browser/BUILD.gn'],'d3fdea6ddf8dcd11b21cfe53d57d725f57d521b813e81eb66446b72410d8f3dc')
        self.assertIn('"input_method:pen_pinyin"',(root/'embedder/BUILD.gn').read_text())

    def test_extensions_profile_binds_its_reviewed_gn_and_explicit_upstream_resources(self):
        root=Path(__file__).resolve().parents[1]
        old=json.loads((root/'licenses/engine-metadata-d309-local-keyboard.json').read_text())
        new=json.loads((root/'licenses/engine-metadata-d309-extensions.json').read_text())
        self.assertEqual(set(old),set(new))
        for key in old.keys()-{'source_files','resource_scope'}:
            self.assertEqual(old[key],new[key],key)
        a,b=old['source_files'],new['source_files']
        self.assertEqual([key for key in a if a[key]!=b[key]],['pen_browser/BUILD.gn'])
        self.assertEqual(b['pen_browser/BUILD.gn'],'8e1211656ac80a3634a9d242da3720d5db0328eeb498101351686ccd9d3181b8')
        self.assertEqual(set(b)-set(a),{
            'extensions/browser/api/BUILD.gn','extensions/extensions_resources.grd',
            'extensions/renderer/resources/extensions_renderer_resources.grd',
            'chrome/renderer/resources/BUILD.gn','chrome/renderer/resources/extensions/BUILD.gn',
            'chrome/renderer/resources/extensions/action_custom_bindings.js',
            'mojo/public/js/mojo_bindings_resources.grd'})
        for key in old['resource_scope'].keys()-{'shipping_paks'}:
            self.assertEqual(old['resource_scope'][key],new['resource_scope'][key])
        self.assertEqual(set(new['resource_scope']['shipping_paks']),{'pen_browser.pak'})
        self.assertNotEqual(old['resource_scope']['shipping_paks'],new['resource_scope']['shipping_paks'])

    def test_updates_profile_preserves_its_recorded_gn_and_notices(self):
        root=Path(__file__).resolve().parents[1]
        old=json.loads((root/'licenses/engine-metadata-d309-extensions.json').read_text())
        new=json.loads((root/'licenses/engine-metadata-d309-updates.json').read_text())
        self.assertEqual(set(old),set(new))
        for key in old.keys()-{'source_files'}:
            self.assertEqual(old[key],new[key],key)
        a,b=old['source_files'],new['source_files']
        self.assertEqual(set(a),set(b))
        self.assertEqual([key for key in a if a[key]!=b[key]],['pen_browser/BUILD.gn'])
        self.assertEqual(b['pen_browser/BUILD.gn'],'66c237056d68235911be43ceef385d965909389b0f05d5b89612e1cda0c98deb')

    def test_camera_profile_preserves_its_gn_without_changing_notices(self):
        root=Path(__file__).resolve().parents[1]
        old=json.loads((root/'licenses/engine-metadata-d309-updates.json').read_text())
        new=json.loads((root/'licenses/engine-metadata-d309-camera-orientation.json').read_text())
        self.assertEqual(set(old),set(new))
        for key in old.keys()-{'source_files'}:
            self.assertEqual(old[key],new[key],key)
        a,b=old['source_files'],new['source_files']
        self.assertEqual(set(a),set(b))
        self.assertEqual([key for key in a if a[key]!=b[key]],['pen_browser/BUILD.gn'])
        self.assertEqual(b['pen_browser/BUILD.gn'],'3d0d623384c842ed45096b7305396599cf1f4c95da8086e3e7c2ff70413d522a')

    def test_resume_profile_preserves_historical_gn_and_notices(self):
        root=Path(__file__).resolve().parents[1]
        old=json.loads((root/'licenses/engine-metadata-d309-camera-orientation.json').read_text())
        new=json.loads((root/'licenses/engine-metadata-d309-update-resume.json').read_text())
        self.assertEqual(set(old),set(new))
        for key in old.keys()-{'source_files'}:
            self.assertEqual(old[key],new[key],key)
        a,b=old['source_files'],new['source_files']
        self.assertEqual(set(a),set(b))
        self.assertEqual([key for key in a if a[key]!=b[key]],['pen_browser/BUILD.gn'])
        self.assertEqual(b['pen_browser/BUILD.gn'],'fad0d8a790279df7b672e985cbfe618918d0171a10d99a763c344107feaef105')

    def test_webgl_timing_profile_preserves_historical_gn_without_changing_notices(self):
        root=Path(__file__).resolve().parents[1]
        old=json.loads((root/'licenses/engine-metadata-d309-update-resume.json').read_text())
        new=json.loads((root/'licenses/engine-metadata-d309-webgl-sync-timing.json').read_text())
        self.assertEqual(set(old),set(new))
        for key in old.keys()-{'source_files'}:
            self.assertEqual(old[key],new[key],key)
        a,b=old['source_files'],new['source_files']
        self.assertEqual(set(a),set(b))
        self.assertEqual([key for key in a if a[key]!=b[key]],['pen_browser/BUILD.gn'])
        self.assertEqual(b['pen_browser/BUILD.gn'],'c94c8a49f2978a48bf7ac1f3b29462b4b02e1352f85b300d13056e79bf9301a4')

    def test_upload_reclaim_profile_adds_no_notice_exemptions(self):
        root=Path(__file__).resolve().parents[1]
        old=json.loads((root/'licenses/engine-metadata-d309-update-resume.json').read_text())
        new=json.loads((root/'licenses/engine-metadata-d309-gpu-upload-reclaim.json').read_text())
        self.assertEqual(set(old),set(new))
        for key in old.keys()-{'source_files'}:
            self.assertEqual(old[key],new[key],key)
        self.assertEqual(set(old['source_files']),set(new['source_files']))
        self.assertEqual([key for key in old['source_files'] if old['source_files'][key]!=new['source_files'][key]],
                         ['pen_browser/BUILD.gn'])
        self.assertEqual(new['source_files']['pen_browser/BUILD.gn'],
                         '77462e1f2ea776f74fd95372c34565ec6164539d333baadbf2c96b5c666bc71b')

    def test_historical_penchat_keyboard_profile_keeps_its_reviewed_gn(self):
        root=Path(__file__).resolve().parents[1]
        old=json.loads((root/'licenses/engine-metadata-d309-gpu-upload-reclaim.json').read_text())
        new=json.loads((root/'licenses/engine-metadata-d309-penchat-keyboard.json').read_text())
        self.assertEqual(set(old),set(new))
        for key in old.keys()-{'source_files'}:
            self.assertEqual(old[key],new[key],key)
        a,b=old['source_files'],new['source_files']
        self.assertEqual(set(a),set(b))
        self.assertEqual([key for key in a if a[key]!=b[key]],['pen_browser/BUILD.gn'])
        self.assertEqual(b['pen_browser/BUILD.gn'],
                         '42d957dc8cd822a6f6520221dde4a2b80c53f0279357de6dbd27a889105e8339')

    def setUp(self):
        self.routes = {
            'lss': dict(type='source_set', defines=['CRASHPAD_LSS_SOURCE_EXTERNAL'],
                        sources=['//third_party/crashpad/crashpad/third_party/lss/lss.h']),
            'zlib': dict(type='group', deps=['//third_party/zlib:zlib']),
            'rust': dict(type='group', deps=['//third_party/rust/temporal_capi/v0_2:lib']),
            'trace': dict(type='action', script='//third_party/catapult/tracing/bin/generate_about_tracing_contents'),
        }

    def test_routes_are_not_inferred_from_names(self):
        validate_routes(self.routes)
        for key, field, value in (('lss', 'defines', ['CRASHPAD_LSS_SOURCE_EMBEDDED']),
                ('lss', 'sources', ['embedded-header']), ('zlib', 'type', 'static_library'),
                ('rust', 'deps', ['//unreviewed:crate']), ('trace', 'script', '//foreign-generator')):
            rows = copy.deepcopy(self.routes); rows[key][field] = value
            with self.subTest(key=key, field=field), self.assertRaises(ValueError): validate_routes(rows)

    def test_counterpart_coverage_uses_actual_notice_files_and_crate(self):
        correction = dict(required_counterparts=copy.deepcopy(COUNTERPARTS))
        components = [dict(directory='third_party/rust/temporal_capi/v0_2')]
        files = dict.fromkeys(COUNTERPARTS['license_files'])
        verify_counterparts(correction, components, files)
        for missing in files:
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                verify_counterparts(correction, components, {name: None for name in files if name != missing})
        with self.assertRaises(ValueError): verify_counterparts(correction, [], files)

    def test_paths_and_duplicate_profile_fields_fail_closed(self):
        for path in ('../outside', '/absolute', 'a//b', 'a\\b', 'a\nb'):
            with self.subTest(path=path), self.assertRaises(ValueError): relative_path(path)
        with self.assertRaises(ValueError): unique_object([('revision', 'a'), ('revision', 'b')])

    def resource_fixture(self):
        temporary = tempfile.TemporaryDirectory(); self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        excluded = root / 'out/dictpen-arm64/gen/content/browser/tracing/tracing_resources.pak'
        excluded.parent.mkdir(parents=True); excluded.write_bytes(b'not-a-real-grit-pack')
        shipped = root / 'out/dictpen-arm64/pen_browser.pak'; shipped.write_bytes(b'fixture-shipping-pack')
        scope = dict(excluded_pack=excluded.relative_to(root).as_posix(),
            excluded_sha256=hashlib.sha256(excluded.read_bytes()).hexdigest(), excluded_ids=[10, 11],
            shipping_paks={'pen_browser.pak': hashlib.sha256(shipped.read_bytes()).hexdigest()})
        values = {str(excluded): SimpleNamespace(resources={10: b'trace-html', 11: b'trace-js'}),
                  str(shipped): SimpleNamespace(resources={20: b'user-facing-content'})}
        return root, {'resource_scope': scope}, values

    def test_exclusion_requires_real_checked_pack_inventory(self):
        root, profile, values = self.resource_fixture()
        result = verify_resource_scope(root, profile, values.__getitem__)
        self.assertTrue(result['complete'])
        self.assertEqual(result['shipping_resource_counts'], {'pen_browser.pak': 1})

    def test_shipped_id_or_content_under_another_id_is_not_excluded(self):
        for resources in ({10: b'other-content'}, {21: b'trace-js'}):
            root, profile, values = self.resource_fixture()
            values[str(root / 'out/dictpen-arm64/pen_browser.pak')].resources = resources
            with self.subTest(resources=resources), self.assertRaises(ValueError):
                verify_resource_scope(root, profile, values.__getitem__)

    def test_changed_packs_ids_or_unreviewed_extra_pack_are_refused(self):
        for change in ('shipping', 'excluded', 'ids', 'extra'):
            root, profile, values = self.resource_fixture()
            if change in ('shipping', 'excluded'):
                target = root / ('out/dictpen-arm64/pen_browser.pak' if change == 'shipping' else profile['resource_scope']['excluded_pack'])
                target.write_bytes(b'changed bytes')
            elif change == 'ids': profile['resource_scope']['excluded_ids'] = [10, 12]
            else: profile['resource_scope']['shipping_paks']['another.pak'] = '0' * 64
            with self.subTest(change=change), self.assertRaises(ValueError):
                verify_resource_scope(root, profile, values.__getitem__)

    def full_fixture(self):
        root, resources, values = self.resource_fixture()
        data = json.loads((Path(__file__).resolve().parents[1] / 'licenses/engine-metadata-d309.json').read_text())
        for name in data['source_files']:
            path = root / name; path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('fixture source only: ' + name)
            data['source_files'][name] = hashlib.sha256(path.read_bytes()).hexdigest()
        data['resource_scope'] = resources['resource_scope']
        path = root / 'profile.json'; path.write_text(json.dumps(data))
        parser = SimpleNamespace(__file__=str(root / 'tools/grit/grit/format/data_pack.py'),
                                 ReadDataPack=values.__getitem__)
        def git(args, **kwargs):
            checkout = Path(args[2])
            return str(checkout) + '\n' if args[-1] == '--show-toplevel' else data['subrepositories'][checkout.relative_to(root).as_posix()] + '\n'
        return root, path, data, parser, git

    def test_real_prepare_binds_all_inputs_without_changing_source(self):
        root, path, data, parser, git = self.full_fixture()
        before = {name: (root / name).read_bytes() for name in data['source_files']}
        with patch('engine_license_profile.subprocess.check_output', side_effect=git), \
             patch('engine_license_profile.subprocess.run'), \
             patch('engine_license_profile.describe_routes', return_value=self.routes), \
             patch('engine_license_profile.importlib.import_module', return_value=parser):
            overrides, record, scope = prepare_profile(root, path, '/fixture/gn', data['source_revision'])
        self.assertEqual(set(overrides), set(data['resolutions']))
        self.assertEqual(record['profile_sha256'], hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertTrue(scope['complete'])
        self.assertTrue(all((root / name).read_bytes() == value for name, value in before.items()))

    def test_changed_source_wrong_revision_or_new_proto_refused(self):
        for change in ('source', 'gn', 'revision', 'proto'):
            root, path, data, _, git = self.full_fixture()
            revision = data['source_revision']
            if change == 'source': (root / 'LICENSE').write_text('unreviewed source')
            elif change == 'gn': (root / 'pen_browser/BUILD.gn').write_text('unreviewed GN source')
            elif change == 'revision': revision = 'b' * 40
            else: (root / 'third_party/perfetto/protos/third_party/android/new.proto').write_text('unreviewed proto')
            with patch('engine_license_profile.subprocess.check_output', side_effect=git), \
                 patch('engine_license_profile.subprocess.run'), \
                 patch('engine_license_profile.describe_routes', side_effect=AssertionError('No route query before source admission')):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    prepare_profile(root, path, '/fixture/gn', revision)

    def test_foreign_revision_dirty_checkout_and_unreviewed_exclusion_refused(self):
        for change in ('git_revision', 'dirty', 'excluded'):
            root, path, data, _, git = self.full_fixture()
            if change == 'excluded':
                data['resolutions']['third_party/crashpad/crashpad/third_party/lss']['metadata']['Shipped'] = 'no'
                path.write_text(json.dumps(data))
            def checked_git(args, **kwargs):
                return '0' * 40 if change == 'git_revision' and args[-1] == 'HEAD' else git(args, **kwargs)
            with patch('engine_license_profile.subprocess.check_output', side_effect=checked_git), \
                 patch('engine_license_profile.subprocess.run', side_effect=
                       subprocess.CalledProcessError(1, ['git', 'diff', '--quiet']) if change == 'dirty' else None), \
                 patch('engine_license_profile.describe_routes', side_effect=AssertionError('Unadmitted source must not reach GN')):
                with self.subTest(change=change), self.assertRaises(subprocess.CalledProcessError if change == 'dirty' else ValueError):
                    prepare_profile(root, path, '/fixture/gn', data['source_revision'])


if __name__ == '__main__': unittest.main()
