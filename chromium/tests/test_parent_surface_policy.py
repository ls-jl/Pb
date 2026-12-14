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
from pathlib import Path
import os,shutil,subprocess,sys,tempfile,unittest
from test_mpp_video_encoder_rates import method
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from parent_surface_policy import DEFINE,platform_enabled,verify_launch,verify_runtime

class Parent(unittest.TestCase):
    def test_native_lease_snapshot_clock_order(self):
        project=Path(__file__).resolve().parents[2]
        source=(project/'jsapi/src/jsapi_browser/BrowserParentSurface.cpp').read_text()
        fixture=(project/'chromium/tests/parent_lease_snapshot_fixture.cc').read_text()
        fixture=fixture.replace('PRODUCTION_ALLOWED',method(source,' bool allowed()'))
        with tempfile.TemporaryDirectory() as tmp:
            unit=Path(tmp)/'snapshot.cc';unit.write_text(fixture);binary=Path(tmp)/'snapshot'
            subprocess.run(['c++','-std=c++20','-Wall','-Wextra','-Werror',
                '-I'+str(project/'chromium/tests'),
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',str(unit),'-o',str(binary)],check=True)
            subprocess.run([str(binary)],check=True,timeout=10,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
    def test_retired_composition_workarounds_are_absent(self):
        project=Path(__file__).resolve().parents[2]
        source=(project/'jsapi/src/jsapi_browser/BrowserParentSurface.cpp').read_text()
        drm=(project/'jsapi/src/jsapi_browser/BrowserParentDrm.c').read_text()
        for retired in ('CompositionGuard','configureCompositionGuard','pen-parent-guard',
                        'pen_parent_drm_cursor_limits','MFD_CLOEXEC','wl_shm','lease-snapshot-5'):
            self.assertNotIn(retired,source+drm)
    def test_native_surface_regions_and_allocation_failure(self):
        project=Path(__file__).resolve().parents[2]
        source=(project/'jsapi/src/jsapi_browser/BrowserParentSurface.cpp').read_text()
        fixture=(project/'chromium/tests/parent_surface_regions_fixture.cc').read_text()
        fixture=fixture.replace('PRODUCTION_REGIONS',method(source,'bool configureSurfaceRegions('))
        fixture=fixture.replace('PRODUCTION_SUBSURFACE',method(source,'void configureSubsurface('))
        self.assertIn('configureSubsurface(api,sub,parent,x,y)',source)
        self.assertIn('configureSurfaceRegions(api,b.compositor,surface,width,height)',source)
        self.assertLess(source.index('if(!surface){status("child-create-failed")'),
                        source.index('sub=api.make(b.subcompositor'))
        with tempfile.TemporaryDirectory() as tmp:
            unit=Path(tmp)/'regions.cc';unit.write_text(fixture);binary=Path(tmp)/'regions'
            subprocess.run(['c++','-std=c++20','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                str(unit),'-o',str(binary)],check=True)
            subprocess.run([str(binary)],check=True,timeout=10,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
    def candidate(self):
        return dict(engine='pen_browser',distribution_variant='gpu-private',
            platform=dict(available='cooperative',build=dict(parent_surface_trial=True,compile_command=[DEFINE])))
    def test_bound_marker_and_bounded_launch(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);manifest=self.candidate()
            with self.assertRaises(AssertionError):verify_runtime(root,manifest)
            (root/'parent-surface-policy').write_text('trial-v3\n')
            (root/'parent-surface-policy').chmod(0o644)
            self.assertTrue(verify_runtime(root,manifest))
            verify_launch(manifest,True,600)
            for d,t in ((False,600),(True,0),(True,True),(True,3601)):
                with self.assertRaises(AssertionError):verify_launch(manifest,d,t)
    def test_no_unbound_define(self):
        for value in (dict(parent_surface_trial=True,compile_command=[]),
                      dict(parent_surface_trial=False,compile_command=[DEFINE]),
                      dict(parent_surface_trial=True,compile_command=[DEFINE,DEFINE])):
            with self.assertRaises(AssertionError):platform_enabled(value)
    def test_wire_and_transform_sanitizers(self):
        project=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as tmp:
            binary=Path(tmp)/'wire'
            subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror',
                '-DPEN_PARENT_SURFACE_TRIAL=1',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                str(project/'chromium/tests/pen-parent-wire-test.c'),'-o',str(binary)],check=True)
            subprocess.run([str(binary)],check=True,timeout=10,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
    @unittest.skipUnless(os.environ.get('PEN_TEST_WAYLAND_HEADERS'),'Set PEN_TEST_WAYLAND_HEADERS for actual producer state tests')
    def test_producer_acknowledgement_lifecycle(self):
        project=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for header in Path(os.environ['PEN_TEST_WAYLAND_HEADERS']).glob('wayland-*.h'):
                shutil.copy2(header,root/header.name)
            binary=root/'state'
            subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-I'+str(root),
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                str(project/'chromium/tests/pen-parent-state-test.c'),
                '-l:libwayland-server.so.0','-lpthread','-o',str(binary)],check=True)
            subprocess.run([str(binary)],check=True,timeout=10,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))

if __name__=='__main__':unittest.main()
