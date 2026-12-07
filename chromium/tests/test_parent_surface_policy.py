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
    def test_readonly_cursor_capability_queries(self):
        project=Path(__file__).resolve().parents[2]
        candidates=[Path(os.environ['PEN_TEST_DRM_HEADERS'])] if os.environ.get('PEN_TEST_DRM_HEADERS') else [Path('/usr/include/drm'),Path('/usr/include/libdrm')]
        headers=next((path for path in candidates if (path/'drm.h').is_file()),None)
        if headers is None:self.skipTest('Set PEN_TEST_DRM_HEADERS to the pinned DRM UAPI header directory')
        fixture=(project/'chromium/tests/parent_drm_caps_fixture.c').read_text()
        fixture=fixture.replace('PRODUCTION_DRM',(project/'jsapi/src/jsapi_browser/BrowserParentDrm.c').read_text())
        with tempfile.TemporaryDirectory() as tmp:
            include=Path(tmp)/'drm';include.mkdir()
            for header in headers.glob('*.h'):shutil.copy2(header,include/header.name)
            unit=Path(tmp)/'caps.c';unit.write_text(fixture);binary=Path(tmp)/'caps'
            subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror',
                '-I'+tmp,
                '-I'+str(project/'jsapi/src/jsapi_browser'),
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',str(unit),'-o',str(binary)],check=True)
            subprocess.run([str(binary)],check=True,timeout=10,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
    def test_native_composition_guard_and_failed_allocations(self):
        project=Path(__file__).resolve().parents[2]
        source=(project/'jsapi/src/jsapi_browser/BrowserParentSurface.cpp').read_text()
        fixture=(project/'chromium/tests/parent_composition_guard_fixture.cc').read_text()
        for placeholder,signature in (
            ('PRODUCTION_REGIONS','bool configureSurfaceRegions('),
            ('PRODUCTION_SUBSURFACE','void configureSubsurface('),
            ('PRODUCTION_GUARD','struct CompositionGuard {'),
            ('PRODUCTION_RELEASE','void immutableReleased('),
            ('PRODUCTION_CONFIGURE','bool configureCompositionGuard(')):
            fixture=fixture.replace(placeholder,method(source,signature)+(';' if placeholder=='PRODUCTION_GUARD' else ''))
        self.assertIn('guard.reset(api)',source)
        self.assertIn('cursorLimit=std::max(cursorWidth,cursorHeight)',source)
        with tempfile.TemporaryDirectory() as tmp:
            unit=Path(tmp)/'guard.cc';unit.write_text(fixture);binary=Path(tmp)/'guard'
            subprocess.run(['c++','-std=c++20','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',str(unit),'-o',str(binary)],check=True)
            subprocess.run([str(binary)],check=True,timeout=10,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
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
