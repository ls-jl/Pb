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
"""Production portal policy with mocked Chromium APIs and optional loopback curl transport."""
import argparse,os,shlex,subprocess,tempfile
import socketserver,ssl,threading
from collections import Counter
from contextlib import ExitStack,closing
from http.client import HTTPConnection
from pathlib import Path
from test_mpp_video_encoder_rates import method

P=Path(__file__).resolve().parents[2]

def loopback(binary,env,folder):
    host='127.0.0.1'
    counts=Counter()
    cert,key=Path(folder)/'proxy.pem',Path(folder)/'key.pem'
    subprocess.run(['openssl','req','-x509','-newkey','ec','-pkeyopt','ec_paramgen_curve:P-256',
        '-nodes','-days','1','-subj','/CN='+host,'-addext','subjectAltName=IP:'+host,
        '-keyout',key,'-out',cert],check=True,stderr=subprocess.PIPE,timeout=5)
    tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(cert,key)

    class Handler(socketserver.StreamRequestHandler):
        timeout=3
        def handle(self):
            kind=self.server.kind
            counts[kind]+=1
            if kind=='socks5':
                version,methods=self.rfile.read(2)
                assert version==5 and 0 in self.rfile.read(methods)
                self.wfile.write(b'\x05\x00')
                assert self.rfile.read(10)==b'\x05\x01\x00\x01\x7f\x00\x00\x01'+port.to_bytes(2,'big')
                if self.server.reject:
                    counts['socks5-refused']+=1
                self.wfile.write(bytes([5,5 if self.server.reject else 0,0,1])+bytes(6))
                if self.server.reject:
                    return
            target=url if kind in ('http','https') else '/probe'
            assert self.rfile.readline(1024)==f'GET {target} HTTP/1.1\r\n'.encode()
            forwarded=None
            while True:
                line=self.rfile.readline(1024)
                assert line
                if line.startswith(b'X-Fixture-Route: '):
                    forwarded=line.split()[1].decode()
                if line==b'\r\n':
                    break
            if kind=='origin':
                counts['via-'+forwarded if forwarded else 'direct']+=1
            status=204
            if self.server.reject:
                status=502
            elif kind!='origin':
                # Only forward this one request to the fixed loopback origin.
                with closing(HTTPConnection(host,port,timeout=2)) as origin:
                    origin.request('GET','/probe',headers={'X-Fixture-Route':kind})
                    status=origin.getresponse().status
            self.wfile.write(f'HTTP/1.1 {status} Fixture\r\nContent-Length: 0\r\nConnection: close\r\n\r\n'.encode())

    with ExitStack() as stack:
        servers={}
        for kind in ('origin','http','https','socks5'):
            server=stack.enter_context(socketserver.TCPServer((host,0),Handler))
            server.kind,server.reject=kind,False
            if kind=='https':
                server.socket=tls.wrap_socket(server.socket,server_side=True)
            servers[kind]=server
        port=servers['origin'].server_address[1]
        url=f'http://{host}:{port}/probe'
        endpoints={k:f'{k}://{host}:{s.server_address[1]}' for k,s in servers.items() if k!='origin'}
        output=subprocess.check_output([binary,'--loopback',*endpoints.values()],env=env,text=True,timeout=10)
        routes=dict(line.split() for line in output.splitlines())
        assert routes=={**endpoints,**dict.fromkeys(('direct','confirmed','bypass'),'direct'),
                        **dict.fromkeys(('off','unconfirmed','paused','pending'),'blocked')},routes
        for server in servers.values():
            thread=threading.Thread(target=server.serve_forever,args=(0.02,),daemon=True)
            thread.start()
            stack.callback(thread.join)
            stack.callback(server.shutdown)
        # Ignore user curl settings and environment proxies, including NO_PROXY.
        for name,route in routes.items():
            if route=='blocked':
                continue
            direct=route=='direct'
            for reject in ([False] if direct else [False,True]):
                before=counts.copy()
                if not direct:
                    servers[name].reject=reject
                result=subprocess.run(['curl','-q','--silent','--fail','--max-time','3',
                    '--proxy-cacert',cert,'--noproxy','','--proxy','' if direct else route,
                    '--write-out','%{response_code}',url],env={'PATH':os.environ['PATH']},
                    capture_output=True,text=True,timeout=5)
                expected=Counter() if direct else Counter({name:1})
                if reject and name=='socks5':
                    expected['socks5-refused']+=1
                if not reject:
                    expected['origin']+=1
                    expected['direct' if direct else 'via-'+name]+=1
                assert counts-before==expected,(name,reject,counts-before)
                if reject:
                    assert result.returncode!=0 and result.stdout==('000' if name=='socks5' else '502'),result
                else:
                    assert result.returncode==0 and result.stdout=='204',result
        print('Loopback passed (curl fixture, NOT Chromium network stack):',dict(counts),
              '3 rejected proxy attempts, 0 origin hits on rejection')

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--loopback',action='store_true',
                    help='Exercise CheckRoute with curl and local HTTP, TLS proxy and SOCKS5 servers (requires openssl)')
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
fixture=fixture.replace('PRODUCTION_ROUTING','\n'.join(method(portal,signature) for signature in (
    'std::optional<std::string> Portal::ResolveEndpoint(', 'bool Portal::AllowsNativeAuto(',
    'bool Portal::NeedsDirectConfirmation(', 'std::optional<std::string> Portal::CheckRoute(',
    'void Portal::Invalidate(', 'void Portal::OnProxyConfigChanged(', 'void Portal::Suspend(')))
glib=shlex.split(subprocess.check_output(['pkg-config','--cflags','--libs','glib-2.0'],text=True))
with tempfile.TemporaryDirectory(prefix='pb-portal-') as folder:
    unit=Path(folder)/'test.cc';binary=Path(folder)/'test';unit.write_text(fixture)
    subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-I',str(P/'chromium/embedder'),
        str(unit),*glib,'-o',str(binary)],check=True,timeout=60)
    env=dict(os.environ,ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1')
    if args.loopback:
        loopback(binary,env,folder)
    else:
        subprocess.run([str(binary)],check=True,timeout=10,env=env)
assert 'FixedPortalProxy(*endpoint,&config)' in portal and 'initial_proxy_config=config' in portal
proxy=(P/'chromium/embedder/pen_proxy_config.cc').read_text()
fixed=method(portal,'bool FixedPortalProxy(')
assert 'SetSingleProxyServer' in fixed and 'AddRulesToSubtractImplicit' in fixed
assert '*result = *portal_route_' in proxy and 'route_.config=config' in portal
assert 'GetDefaultUrl()' in portal and 'base::Seconds(30)' in portal and 'base::Seconds(5)' in portal
assert 'RemoveNetworkConnectionObserver(this)' in portal and 'InvalidateWeakPtrs()' in portal
patch=(P/'chromium/patches/1010-bounded-captive-portal-probes.patch').read_text()
assert 'base::Seconds(8)' in patch and '256 * 1024' in patch
added='\n'.join(line for line in patch.splitlines() if line.startswith('+') and not line.startswith('+++'))
assert 'landing_url' not in added
login=(P/'chromium/embedder/pen_portal_login.cc').read_text()
assert 'BrowserContext::Create(path,true' in login and '{"proxy_mode","manual"}' in login
assert 'PinPortalRoute(route.config)' in login and 'route.invalidated.Add' in login
assert 'automatic_recheck_=!route.one_shot' in login and 'if(automatic_recheck_)recheck_.Run()' in login
assert 'keyboard_.reset();Observe(nullptr)' in login and 'contents_.reset()' in login and 'context_.reset()' in login
menus=(P/'chromium/embedder/pen_window_session.cc').read_text()
assert 'portal_->Stop()' in method(menus,'void Window::Exit(')
assert 'portal_->Suspend()' in method(menus,'bool Window::BeginRestart(')
assert 'ApplyNetworkPolicy()' in method(menus,'void Window::CancelRestart(')
print('Portal routing, stale callbacks, guest isolation and cleanup passed; transport is mocked')
print('Upstream classifier passed' if args.source else
      'Upstream classifier NOT RUN: set CHROMIUM_SOURCE or pass --source with the pinned checkout')
