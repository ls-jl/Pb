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
import copy
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT/'chromium'))
from tile_raster_policy import VERSION, MARKER, verify_manifest, verify_runtime, verify_launch, observed_gpu_path
from miniapp_rotation_trial import verify_tile_raster_archive


class TileRasterTests(unittest.TestCase):
    def manifest(self):
        source = 'chromium/runtime/pen-supervisor.cc'
        return dict(tile_raster_trial=VERSION, engine='pen_browser', distribution_variant='gpu-private',
            platform=dict(available='cooperative'),
            helper_inputs={source: hashlib.sha256((PROJECT/source).read_bytes()).hexdigest()})

    def test_default_and_bounded_launch_are_distinct_from_cpu_fallback(self):
        self.assertIsNone(verify_manifest({}))
        manifest = self.manifest()
        self.assertEqual(verify_launch(manifest, 'auto', True, 600), VERSION)
        for key, value in (('tile_raster_trial', False), ('tile_raster_trial', 'unknown'),
                           ('engine', 'content_shell'), ('distribution_variant', 'cpu-clean'),
                           ('wayland_sync_file', True), ('wayland_frame_clock', 'monotonic-v1'),
                           ('repaint_window_trial_ms', 7)):
            with self.subTest(key=key, value=value), self.assertRaises(AssertionError):
                verify_manifest(dict(manifest, **{key:value}))
        for gpu, diagnostic, lease, override in (('off', True, 600, ''), ('auto', False, 600, ''),
                    ('auto', True, 0, ''), ('auto', True, True, ''), ('auto', True, 3601, ''), ('auto', True, 600, 'off')):
            with self.assertRaises(AssertionError): verify_launch(manifest, gpu, diagnostic, lease, override)

    def test_marker_is_exact_regular_private_and_bound_to_manifest(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); marker = root/MARKER; manifest = self.manifest()
            self.assertIsNone(verify_runtime(root, {}))
            with self.assertRaises(AssertionError): verify_runtime(root, manifest)
            marker.write_text(VERSION+'\n'); marker.chmod(0o644)
            self.assertEqual(verify_runtime(root, manifest), VERSION)
            with self.assertRaises(AssertionError): verify_runtime(root, {})
            for value in (VERSION, 'unknown\n', VERSION+'\njunk'):
                marker.write_text(value)
                with self.assertRaises(AssertionError): verify_runtime(root, manifest)
            marker.write_text(VERSION+'\n'); marker.chmod(0o666)
            with self.assertRaises(AssertionError): verify_runtime(root, manifest)
            marker.unlink(); marker.symlink_to(root/'absent')
            with self.assertRaises(AssertionError): verify_runtime(root, {})
            marker.unlink(); os.mkfifo(marker)
            with self.assertRaises(AssertionError): verify_runtime(root, manifest)

    def test_real_argv_and_features_must_retain_mali_composition_webgl_and_canvas(self):
        info = dict(featureStatus=dict(gpu_compositing='enabled', webgl='enabled',
                                      **{'2d_canvas':'enabled'}, rasterization='enabled_force'))
        self.assertEqual(observed_gpu_path(None, info, 'pen_browser --enable-gpu-rasterization')['tile_raster'], 'gpu')
        cpu = copy.deepcopy(info); cpu['featureStatus']['rasterization'] = 'disabled_software'
        command = 'pen_browser --disable-gpu-rasterization --gpu-launcher=/fixture'
        self.assertEqual(observed_gpu_path(VERSION, cpu, command)['compositor'], 'gpu')
        for bad in ('pen_browser', command+' --enable-gpu-rasterization', command+' --disable-gpu-rasterization'):
            with self.assertRaises(AssertionError): observed_gpu_path(VERSION, cpu, bad)
        for feature in ('gpu_compositing', 'webgl', '2d_canvas', 'rasterization'):
            broken = copy.deepcopy(cpu); broken['featureStatus'][feature] = 'disabled_software' if feature != 'rasterization' else 'enabled_force'
            with self.assertRaises(AssertionError): observed_gpu_path(VERSION, broken, command)

    def test_actual_packager_refuses_before_missing_jsapi_or_native_work(self):
        script = PROJECT/'chromium/build_miniapp.py'
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); (root/'session-policy').write_text('lifetime-v1\n')
            manifest = self.manifest(); manifest.update(session_policy='lifetime-v1', gpu_kernel_policy='existing-device-only')
            (root/'runtime-manifest.json').write_text(json.dumps(manifest))
            for flags in ([], ['--diagnostics','--diagnostic-timeout-seconds','0'], ['--diagnostics','--gpu-mode','off']):
                with patch.object(sys, 'argv', [str(script),'--runtime',str(root),'--jsapi',str(root/'absent'),
                        '--without-log-upload',*flags]), patch.object(subprocess,'run') as calls:
                    with self.assertRaisesRegex(AssertionError, 'bounded Mali tile diagnostics'):
                        runpy.run_path(str(script), run_name='__main__')
                    calls.assert_not_called()

    def test_assembly_refuses_wrong_engine_cpu_and_mixed_clock_before_output(self):
        script = PROJECT/'chromium/assemble_runtime.py'
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary)/'uncreated'
            for flags in (['--engine','content_shell','--platform','cooperative'],
                          ['--engine','pen_browser','--platform','cooperative','--variant','cpu-clean'],
                          ['--engine','pen_browser','--platform','cooperative','--wayland-frame-clock','monotonic-v1'],
                          ['--engine','pen_browser','--platform','cooperative','--repaint-window-trial','11']):
                result = subprocess.run([sys.executable,str(script),'--private','--cpu-tile-raster-trial',*flags],
                    text=True,capture_output=True,timeout=5,env=dict(os.environ,CHROMIUM_PEN_ROOT=str(output)))
                self.assertNotEqual(result.returncode,0)
                self.assertIn('isolated Mali composition',result.stderr)
                self.assertFalse(output.exists())

    def test_archive_requires_marker_and_actual_supervisor_source_without_adb(self):
        with tempfile.TemporaryDirectory() as temporary:
            archive = Path(temporary)/'test.amr'; manifest = self.manifest()
            for change, marker in (({}, True), ({}, False), ({'tile_raster_trial':None}, True),
                                    ({'helper_inputs':{'chromium/runtime/pen-supervisor.cc':'0'*64}}, True)):
                raw = json.dumps(dict(manifest, **change)).encode()
                with zipfile.ZipFile(archive, 'w') as package:
                    package.writestr('assets/browser-runtime/runtime-manifest.json', raw)
                    if marker: package.writestr('assets/browser-runtime/'+MARKER, VERSION+'\n')
                receipt = dict(tile_raster_trial=dict(manifest,**change)['tile_raster_trial'], runtime_manifest_sha256=hashlib.sha256(raw).hexdigest())
                if not change and marker:
                    self.assertEqual(verify_tile_raster_archive(archive, receipt), VERSION)
                    with self.assertRaises(AssertionError): verify_tile_raster_archive(archive, dict(receipt, tile_raster_trial=None))
                else:
                    with self.assertRaises(AssertionError): verify_tile_raster_archive(archive, receipt)


if __name__ == '__main__': unittest.main()
