"""Production captive-portal classification/policy with mocked transport."""
import argparse,os,subprocess,tempfile
from pathlib import Path
from test_mpp_video_encoder_rates import method

P=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--source',type=Path,default=os.environ.get('CHROMIUM_SOURCE'),
                    help='Pinned Chromium checkout; optional for source-only policy checks')
args=parser.parse_args()
portal=(P/'chromium/embedder/pen_portal.cc').read_text()
fixture=(P/'chromium/tests/portal_fixture.cc').read_text()
classifier=''
if args.source:
    core=(args.source/'components/captive_portal/core/captive_portal_detector.cc').read_text()
    classifier='#define PEN_TEST_UPSTREAM_CLASSIFIER 1\n'+method(core,'void CaptivePortalDetector::GetCaptivePortalResultFromResponse(')
fixture=fixture.replace('PRODUCTION_CLASSIFIER',classifier)
fixture=fixture.replace('PRODUCTION_COMPLETE',method(portal,'void Portal::Complete('))
fixture=fixture.replace('PRODUCTION_LOGIN_URL',method(portal,'bool PortalLoginUrl('))
with tempfile.TemporaryDirectory(prefix='pb-portal-') as folder:
    unit=Path(folder)/'test.cc';binary=Path(folder)/'test';unit.write_text(fixture)
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie',str(unit),'-o',str(binary)],check=True,timeout=60)
    subprocess.run([str(binary)],check=True,timeout=10,env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
assert 'initial_proxy_config=net::ProxyConfigWithAnnotation::CreateDirect()' in portal
assert 'GetDefaultUrl()' in portal and 'base::Seconds(30)' in portal and 'base::Seconds(5)' in portal
assert 'RemoveNetworkConnectionObserver(this)' in portal and 'InvalidateWeakPtrs()' in portal
patch=(P/'chromium/patches/1010-bounded-captive-portal-probes.patch').read_text()
assert 'base::Seconds(8)' in patch and '256 * 1024' in patch
added='\n'.join(line for line in patch.splitlines() if line.startswith('+') and not line.startswith('+++'))
assert 'landing_url' not in added
login=(P/'chromium/embedder/pen_portal_login.cc').read_text()
assert 'BrowserContext::Create(path,true' in login and '{"proxy_mode","direct"}' in login
assert 'keyboard_.reset();Observe(nullptr)' in login and 'contents_.reset()' in login and 'context_.reset()' in login
menus=(P/'chromium/embedder/pen_window_session.cc').read_text()
assert 'portal_->Stop()' in method(menus,'void Window::Exit(')
assert 'portal_->SetEnabled(false)' in method(menus,'bool Window::BeginRestart(')
assert 'portal_->SetEnabled(PreferenceEnabled' in method(menus,'void Window::CancelRestart(')
print('Portal policy, stale callbacks, direct guest isolation and cleanup passed; transport is mocked')
print('Upstream classifier passed' if args.source else
      'Upstream classifier NOT RUN: set CHROMIUM_SOURCE or pass --source with the pinned checkout')
