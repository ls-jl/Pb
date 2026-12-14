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
"""The verified-firmware observer is a diagnostic, never an admission bypass."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
import copy
from framework_state_observation_checks import assess_observations, assess_view_geometry, decode_observation

PROJECT = Path(__file__).resolve().parents[2]


class FrameworkProbeTests(unittest.TestCase):
    def test_actual_relocated_firmware_resolver_checks_whole_functions(self):
        with tempfile.TemporaryDirectory() as directory:
            binary=Path(directory)/'profiles'
            subprocess.run(['g++','-std=c++11','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',
                str(Path(__file__).with_name('framework_firmware_profile_test.cc')),'-ldl','-o',str(binary)],
                check=True,timeout=30)
            subprocess.run([str(binary)],check=True,timeout=10,env=dict(os.environ,
                ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))

    def test_view_receipt_requires_complete_typed_geometry_and_owner(self):
        observations = [dict(state=dict(ready=True, sequence=1)),
            dict(seq=1, index=0, window=dict(type='floating', left=0, top=0))]
        rows = [dict(v=1, s=1, ok=True, done=True, n=2),
            dict(v=1, s=1, i=0, g=[0, -1, 0, 0, 1162, 568, 48]),
            dict(v=1, s=1, i=0, a=[0, 1, 1, 0, 0, 0]),
            dict(v=1, s=1, i=0, k='container'),
            dict(v=1, s=1, i=1, g=[0, 0, 1, 194, 28, 180, 8]),
            dict(v=1, s=1, i=1, a=[0, 1, 1, 0, 0, 1]),
            dict(v=1, s=1, i=1, k='leaf')]
        result = assess_view_geometry(rows, observations)
        leaf = result['background_descendants'][0]
        self.assertEqual((leaf['x'], leaf['y'], leaf['width'], leaf['height']), (194, 1190, 180, 8))
        self.assertFalse(result['production_arbitration_accepted'])
        for fault in ('missing', 'duplicate', 'unsupported', 'truncated', 'cycle', 'foreign_owner', 'foreign_sequence'):
            changed = copy.deepcopy(rows)
            if fault == 'missing': changed.pop()
            elif fault == 'duplicate': changed.append(copy.deepcopy(rows[-1]))
            elif fault == 'unsupported': changed[0]['ok'] = False
            elif fault == 'truncated': changed[0]['done'] = False
            elif fault == 'cycle': changed[4]['g'][1] = 1
            elif fault == 'foreign_owner': changed[4]['g'][0] = 1
            else: changed[0]['s'] = 2
            with self.subTest(fault=fault), self.assertRaises((AssertionError, KeyError)):
                assess_view_geometry(changed, observations)

    def test_view_geometry_reader_is_bounded_and_does_not_create_decor(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / 'geometry-test'
            subprocess.run(['g++', '-std=c++11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                str(Path(__file__).with_name('framework_view_geometry_test.cc')),
                '-ldl', '-o', str(binary)], check=True, timeout=30)
            subprocess.run([str(binary)], check=True, timeout=10, env=dict(os.environ,
                ASAN_OPTIONS='abort_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))

    def test_actual_vue_logger_fits_firmware_record_limit_and_decodes(self):
        source = (Path(__file__).with_name('miniapp-framework-probe.vue')).read_text()
        script = source.split('<script>', 1)[1].split('</script>', 1)[0]
        script = '\n'.join(line for line in script.splitlines() if not line.startswith('import '))
        script = script.replace('export default', 'const component =')
        run = '''
let callback, snapshot;
const output = [];
const framework = { poll: () => JSON.stringify(snapshot) };
const config = { props: { probe_tag: '1234567890123456789' } };
const textareaProbe = {};
const setInterval = fn => { callback = fn; return 1; };
const console = { warn: line => output.push(line) };
''' + script + '''
component.mounted.call({});
const hooks = [];
const owner = { $refs: { probe: { onShow: () => hooks.push('show'), onHide: () => hooks.push('hide') } } };
component.methods.onShow.call(owner);
component.methods.onHide.call(owner);
component.methods.onShow.call({});
if (hooks.join(',') !== 'show,hide') throw new Error('Wrapper lost page lifecycle forwarding');
for (const [role, focus] of [['page','_ZTVN6falcon13FalconVWindowE'],
  ['keyboard','_ZTVN2im13FalconIMPanelE'], ['control-center','_ZTVN6falcon12SettingPanelE']]) {
  snapshot = { ready: true, sequence: output.length + 1, observed_us: 999999999999,
    ui_tid: 123456, ime_height: 590, focus,
    tree_supported: true, tree_complete: true,
    views: [{ index: 0, window: 1, parent: -1, depth: 0, left: -1210, top: -1210,
      width: 568, height: 1210, color: 4294967295, alpha: 1, visible: 1,
      clickable: 0, longClickable: 0, background: 1, type: 'X'.repeat(80) }],
    windows: [{ type: focus, left: -1210, top: -1210, layer: 10200, flags: 3,
      width: 568, height: 1210 }] };
  callback();
}
process.stdout.write(JSON.stringify(output));
'''
        result = subprocess.run(['node', '--input-type=module', '-e', run], capture_output=True,
            text=True, check=True, timeout=5)
        lines = json.loads(result.stdout)
        self.assertEqual(len(lines), 18)
        for line in lines:
            self.assertLessEqual(len(line.encode()), 180, line)
            if line.startswith('FRAMEWORK_VIEW_PROBE '):
                parsed = json.loads(line.split('FRAMEWORK_VIEW_PROBE ', 1)[1])
                self.assertEqual(parsed['t'], '1234567890123456789')
                continue
            parsed = decode_observation(json.loads(line.split('FRAMEWORK_UI_PROBE ', 1)[1]))
            self.assertEqual(parsed['tag'], '1234567890123456789')
            if 'window' in parsed:
                self.assertEqual((parsed['window']['width'], parsed['window']['height']), (568, 1210))

    def test_geometry_is_optional_but_malformed_dimensions_are_rejected(self):
        raw = dict(v=1, t='fixture', s=1, i=0, w=dict(k='floating', x=0, y=0, l=100, f=3))
        self.assertNotIn('width', decode_observation(raw)['window'])
        for invalid in (None, True, '568', -1, 16385):
            for key in ('w', 'h'):
                with self.subTest(invalid=invalid, key=key), self.assertRaises(AssertionError):
                    decode_observation(dict(raw, w=dict(raw['w'], **{key: invalid})))

    def test_observation_requires_complete_real_window_transitions(self):
        rows = []
        for sequence, roles in enumerate((['page', 'floating'], ['page', 'control-center'],
                ['page', 'keyboard'], ['page', 'floating']), 1):
            focus = next((role for role in roles if role in ('control-center', 'keyboard')), 'page')
            rows.append(dict(state=dict(ready=True, sequence=sequence, ui_tid=123,
                observed_us=sequence * 250000, windowCount=len(roles), focus=focus, ime_height=590)))
            for index, role in enumerate(roles):
                rows.append(dict(seq=sequence, index=index, window=dict(type=role, flags=3 if role=='floating' else 0)))
        result = assess_observations(rows, 123)
        self.assertTrue(result['height_is_not_visibility'])
        self.assertFalse(result['production_arbitration_accepted'])
        self.assertFalse(result['terminal_reason_observed'])
        for mutate in ('missing_window', 'no_count', 'foreign_thread', 'no_keyboard', 'same_sequence', 'wrong_focus'):
            changed = copy.deepcopy(rows)
            if mutate == 'missing_window': changed.pop()
            elif mutate == 'no_count': del changed[0]['state']['windowCount']
            elif mutate == 'foreign_thread': changed[0]['state']['ui_tid'] = 124
            elif mutate == 'no_keyboard': changed = [row for row in changed if row.get('seq', row.get('state', {}).get('sequence')) != 3]
            elif mutate == 'same_sequence': changed[3]['state']['sequence'] = 1
            else: changed[0]['state']['focus'] = 'keyboard'
            with self.subTest(mutate=mutate), self.assertRaises((AssertionError, KeyError)):
                assess_observations(changed, 123)

    def test_actual_reader_rejects_unknown_abi_and_stale_owner(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / 'probe-test'
            # SDK Handler RTTI is not linked in this isolated getter test. The
            # discarded UI-posting sections are exercised on the real UI looper,
            # not certified by disabling the vptr sanitizer here.
            subprocess.run(['g++', '-std=c++11', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
                '-fsanitize=address,undefined', '-fno-sanitize=vptr', '-fno-pie', '-no-pie',
                '-ffunction-sections', '-fdata-sections', '-Wl,--gc-sections',
                '-isystem', str(PROJECT / 'jsapi/iot-miniapp-sdk/include'),
                str(Path(__file__).with_name('framework_state_probe_test.cc')),
                '-ldl', '-pthread', '-o', str(binary)], check=True, timeout=30)
            result = subprocess.run([str(binary)], text=True, capture_output=True, check=True,
                timeout=10, env=dict(os.environ, ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',
                    UBSAN_OPTIONS='halt_on_error=1'))
            self.assertIn('stale-owner rejection passed', result.stdout)

    def test_wrong_firmware_stops_before_install_or_any_device_mutation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / 'fixture.amr'
            with zipfile.ZipFile(archive, 'w') as package:
                package.writestr('libs/libjsapi_framework_probe_12345.so', b'not-a-device-library')
            (root / 'package-receipt.json').write_text(json.dumps(dict(kind='isolated_textarea_probe',
                mode='textarea', archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
                framework_probe_sha256=hashlib.sha256(b'not-a-device-library').hexdigest())))
            commands = root / 'commands'
            fake = root / 'adb'
            fake.write_text('#!' + sys.executable + '\n' +
                'import json,sys\nfrom pathlib import Path\n' +
                'p=Path(' + repr(str(commands)) + ')\n' +
                'with p.open("a") as f:f.write(json.dumps(sys.argv[1:])+"\\n")\n' +
                'command=sys.argv[-1]\n' +
                'if command=="uname -m":print("aarch64")\n' +
                'elif command=="hostname":print("YoudaoDictionaryPen-fixture")\n' +
                'elif command=="sha256sum /usr/lib/libfalcon.so":print("wrong /usr/lib/libfalcon.so")\n' +
                'else:raise SystemExit(99)\n')
            fake.chmod(0o755)
            output = root / 'evidence'
            result = subprocess.run([sys.executable, str(Path(__file__).with_name('textarea_component_trial.py')),
                '--serial', 'fake-only', '--archive', str(archive), '--injector', str(root / 'missing'),
                '--output', str(output), '--framework-probe'], text=True, capture_output=True,
                timeout=10, env=dict(os.environ, PATH=str(root) + os.pathsep + os.environ['PATH']))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Unverified native UI ABI', result.stderr)
            self.assertFalse(output.exists())
            self.assertEqual([json.loads(line)[-1] for line in commands.read_text().splitlines()],
                ['uname -m', 'hostname', 'sha256sum /usr/lib/libfalcon.so'])


if __name__ == '__main__':
    unittest.main()
