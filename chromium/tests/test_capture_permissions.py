# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from native_capture_consent_checks import validate_capture_consent_cleanup
from test_mpp_video_encoder_rates import method

ROOT = Path(__file__).resolve().parents[1]


class CapturePermissionTests(unittest.TestCase):
    def test_native_motion_permission_does_not_grant_capture(self):
        source=(ROOT/'embedder/pen_capture_permissions.cc').read_text()
        fixture=r'''
#include <cassert>
#include <memory>
#include <string>
#include <string_view>
struct GURL {std::string text;};
namespace blink::mojom {
enum class PermissionName {SENSORS,AUDIO_CAPTURE,VIDEO_CAPTURE,OTHER};
enum class PermissionStatus {ASK,DENIED,GRANTED};
struct PermissionDescriptor {PermissionName name;bool extension=false;};
using PermissionDescriptorPtr=std::shared_ptr<PermissionDescriptor>;
}
using Status=blink::mojom::PermissionStatus;
namespace content {
struct RenderFrameHost {bool foreground=true;};
struct PermissionResult {Status status;explicit PermissionResult(Status value):status(value){}};
}
namespace network {bool IsUrlPotentiallyTrustworthy(const GURL& url){return url.text=="https://public.test";}}
bool Eligible(content::RenderFrameHost* frame){return frame && frame->foreground;}
SENSOR_PERMISSION
unsigned Mask(const blink::mojom::PermissionDescriptorPtr& p){return p && !p->extension && p->name==blink::mojom::PermissionName::AUDIO_CAPTURE?1:0;}
struct CapturePermissions {
 unsigned allowed_mask_=3;
 const char* Reason(content::RenderFrameHost*,unsigned){return "capture_ask";}
 Status GetPermissionStatus(const blink::mojom::PermissionDescriptorPtr&,const GURL&,const GURL&);
 content::PermissionResult GetPermissionResultForCurrentDocument(const blink::mojom::PermissionDescriptorPtr&,content::RenderFrameHost*,bool);
};
ORIGIN_STATUS
DOCUMENT_STATUS
int main(){
  using Name=blink::mojom::PermissionName;
  CapturePermissions permissions;content::RenderFrameHost frame;
  auto sensor=std::make_shared<blink::mojom::PermissionDescriptor>();sensor->name=Name::SENSORS;
  GURL secure{"https://public.test"},insecure{"http://public.test"};
  assert(permissions.GetPermissionStatus(sensor,secure,secure)==Status::GRANTED);
  assert(permissions.GetPermissionStatus(sensor,insecure,secure)==Status::DENIED);
  assert(permissions.GetPermissionStatus(sensor,secure,insecure)==Status::DENIED);
  assert(permissions.GetPermissionResultForCurrentDocument(sensor,&frame,false).status==Status::GRANTED);
  frame.foreground=false;
  assert(permissions.GetPermissionResultForCurrentDocument(sensor,&frame,false).status==Status::DENIED);
  sensor->extension=true;assert(!SensorPermission(sensor));
  assert(permissions.GetPermissionStatus(sensor,secure,secure)==Status::DENIED);
  sensor->extension=false;sensor->name=Name::AUDIO_CAPTURE;
  assert(permissions.GetPermissionStatus(sensor,secure,secure)==Status::ASK);
  sensor->name=Name::OTHER;assert(permissions.GetPermissionStatus(sensor,secure,secure)==Status::DENIED);
}
'''
        for key,signature in [('SENSOR_PERMISSION','bool SensorPermission('),
                              ('ORIGIN_STATUS','blink::mojom::PermissionStatus CapturePermissions::GetPermissionStatus('),
                              ('DOCUMENT_STATUS','content::PermissionResult CapturePermissions::GetPermissionResultForCurrentDocument(')]:
            fixture=fixture.replace(key,method(source,signature))
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory);(path/'test.cc').write_text(fixture)
            subprocess.run(['c++','-std=c++20','-Wall','-Wextra','-Werror','-O1',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',str(path/'test.cc'),'-o',str(path/'test')],check=True)
            subprocess.run([str(path/'test')],check=True)

    def test_production_authority_clock_follows_the_file_read_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / 'capture-host-clock'
            subprocess.run(['c++', '-std=c++17', '-Wall', '-Wextra', '-Werror',
                '-O1', '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                '-I' + str(ROOT / 'shared'), str(ROOT / 'tests/capture_host_clock_test.cc'),
                '-o', str(binary)], check=True, timeout=30)
            subprocess.run([str(binary)], check=True, timeout=10, env=dict(os.environ,
                ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))

    def test_production_capture_route_owner_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / 'capture-route'
            subprocess.run(['c++', '-std=c++17', '-Wall', '-Wextra', '-Werror',
                '-O1', '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                '-I' + str(ROOT / 'shared'), str(ROOT / 'tests/capture_route_test.cc'),
                '-o', str(binary)], check=True, timeout=30)
            subprocess.run([str(binary)], check=True, timeout=10, env=dict(os.environ,
                ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
    def test_production_host_admission_and_stream_ledger_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / 'capture-sessions'
            subprocess.run(['c++', '-std=c++17', '-Wall', '-Wextra', '-Werror',
                '-O1', '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                '-I' + str(ROOT / 'embedder'), '-I' + str(ROOT / 'shared'),
                str(ROOT / 'tests/capture_sessions_test.cc'), str(ROOT / 'embedder/pen_capture_device_state.cc'),
                '-pthread', '-o', str(binary)], check=True, timeout=30)
            subprocess.run([str(binary)], check=True, timeout=10, env=dict(os.environ,
                ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
    def test_home_completion_is_required_not_just_a_finished_prompt(self):
        def candidate():
            return dict(ui_checks_completed=True,data_capture_accepted=False,pending_at_home='7',
                automatic_permission_prompt=dict(native_prompt='1',granted=False),checks=[
                dict(kind='main-microphone',allow=False),dict(kind='main-microphone',allow=True),
                dict(kind='iframe-microphone'),dict(kind='iframe-destroyed'),dict(kind='navigation'),dict(kind='timeout')])
        log=('Pen capture consent opened id=1 audio=1 video=0\n'
             'Pen capture consent completed id=1 accepted=0\n'
             'Pen capture preflight result allowed=1\nPen capture consent completed id=7 accepted=0\n')
        value=candidate();validate_capture_consent_cleanup(value,log)
        self.assertTrue(value['verified'] and value['home_cancelled'])
        for wrong in ('',log.replace('accepted=0','accepted=1'),log+log,
            log.replace('id=7','id=8'),log.replace('allowed=1','allowed=0')):
            with self.subTest(log=wrong),self.assertRaises(AssertionError):
                validate_capture_consent_cleanup(candidate(),wrong)

    def test_production_lease_and_prompt_completion_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory) / 'capture-grant'
            subprocess.run(['c++', '-std=c++17', '-Wall', '-Wextra', '-Werror',
                '-O1', '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                '-I' + str(ROOT / 'embedder'), str(ROOT / 'tests/capture_grant_test.cc'),
                '-o', str(binary)], check=True, timeout=30)
            subprocess.run([str(binary)], check=True, timeout=10, env=dict(os.environ,
                ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',
                UBSAN_OPTIONS='halt_on_error=1'))


if __name__ == '__main__':
    unittest.main()
