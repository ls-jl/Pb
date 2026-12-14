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
"""Private bounded X7 comparison; never touches user data or dispatches input."""
import argparse
import base64
import hashlib
import http.server
import json
import os
import re
import shlex
import subprocess
import threading
import time
import urllib.parse
from pathlib import Path

from cdp_client import Client, get_json
from comparison_metrics import summary
from memory_trace import MemoryTrace

HERE = Path(__file__).resolve().parent
UA = ('Mozilla/5.0 (Linux; Android 12; Pixel 5) AppleWebKit/537.36 '
      '(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36')
DESKTOP_UA = ('Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 '
              '(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36')
parser = argparse.ArgumentParser()
parser.add_argument('--serial', required=True)
parser.add_argument('--host', required=True, help='Explicit host LAN address reachable by the pen')
parser.add_argument('--chromium', required=True)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--trials', type=int, choices=range(1, 4), default=3)
parser.add_argument('--site', action='store_true', help='100s read-only Douyin home instead of local scroll')
parser.add_argument('--workload', choices=('scroll', 'source', 'activity','compile','game','webrtc','media','storage'), default='scroll')
parser.add_argument('--memory-policy', choices=('auto','balanced','baseline'), default='auto')
parser.add_argument('--compiler-profile', choices=('4-2','2-1','1-1'), default='4-2')
parser.add_argument('--pressure-policy', choices=('on','off'), default='on')
parser.add_argument('--gpu-library-scope', choices=('global', 'scoped'), default='global')
parser.add_argument('--require-pressure-policy',action='store_true')
parser.add_argument('--warm', action='store_true', help='Run a warm-profile repeat after each cold trial')
parser.add_argument('--paths', nargs='+', choices=('chromium-gpu', 'chromium-cpu'),
                    default=['chromium-gpu', 'chromium-cpu'])
parser.add_argument('--acknowledge-no-sandbox', action='store_true')
parser.add_argument('--acknowledge-miniapp-pause', action='store_true')
args = parser.parse_args()
if not args.acknowledge_no_sandbox or not args.acknowledge_miniapp_pause:
    parser.error('Explicit no-sandbox and temporary MiniApp-pause acknowledgements are required')
os.umask(0o077)
args.output.mkdir(parents=True, exist_ok=False)
events = {}
lock = threading.Lock()


def adb(command, timeout=15):
    return subprocess.check_output(['adb', '-s', args.serial, 'shell', command],
                                   text=True, timeout=timeout).replace('\r', '').strip()


def host_identity():
    identities = {}
    for pid in adb('pidof miniapp').split():
        if not pid.isdecimal():
            raise RuntimeError('Invalid host PID')
        raw = adb(f'cat /proc/{pid}/stat')
        fields = raw[raw.rfind(')') + 2:].split()
        if fields[0] in ('T', 'Z'):
            raise RuntimeError('MiniApp was not resumed')
        identities[pid] = fields[19]
    if not identities:
        raise RuntimeError('No live MiniApp')
    return identities


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *unused):
        pass

    def do_GET(self):
        parsed = urllib.parse.urlsplit(self.path)
        if parsed.path=='/test-720p30.mp4':
            data=Path('/srv/Pb-build/Pb/fixtures/test-720p30.mp4').read_bytes()
            content_type='video/mp4'
        elif parsed.path == '/payload.js':
            try:
                index = int(urllib.parse.parse_qs(parsed.query)['index'][0])
                if not 0 <= index < 20:
                    raise ValueError('index')
            except (KeyError, ValueError):
                self.send_error(400)
                return
            prefix = f'function penPayload_{index}() {{ /* pen-marker-{index} '.encode()
            suffix = f' */ return {index}; }}'.encode()
            length = 2 * 1024 * 1024 - len(prefix) - len(suffix)
            padding = (b'Parkable deterministic source ' * (length // 30 + 1))[:length]
            data = prefix + padding + suffix
            content_type = 'text/javascript; charset=utf-8'
        elif parsed.path=='/webgl-scene.js':
            data=(HERE/'fixtures/webgl-scene.js').read_bytes()
            content_type='text/javascript; charset=utf-8'
        elif parsed.path=='/compile-payload.js':
            lines=['window.penHotFunctions=[];']
            for index in range(32):
                body=''.join(f'x=(Math.imul(x,1664525)+{1013904223+index+step})|0;' for step in range(32))
                lines.append(f'penHotFunctions.push(function penHot{index}(x){{x=x|0;{body}return x;}});')
            data='\n'.join(lines).encode()
            content_type='text/javascript; charset=utf-8'
        elif parsed.path in ('/benchmark.html', '/source-memory.html'):
            name = {'scroll':'compare-scroll.html','source':'source-memory.html',
                    'activity':'activity-memory.html','compile':'runtime-performance.html',
                    'game':'runtime-performance.html','webrtc':'webrtc-memory.html',
                    'media':'media-memory.html','storage':'storage-memory.html'}[args.workload]
            if parsed.path=='/source-memory.html': name='source-memory.html'
            data = (HERE / 'fixtures' / name).read_bytes()
            content_type = 'text/html; charset=utf-8'
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header('Content-Type', content_type)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        case, phase = query.get('case', [''])[0], query.get('phase', [''])[0]
        size = int(self.headers.get('Content-Length', '0'))
        with lock:
            valid = case in events
        if not valid or phase not in ('start', 'busy_end', 'finish') or not 0 < size < 10000:
            self.send_error(400)
            return
        value = json.loads(self.rfile.read(size))
        with lock:
            events[case][phase] = {'at': time.monotonic(), 'data': value}
        self.send_response(204)
        self.end_headers()


def sample(engine, runtime):
    if engine != 'chromium':
        raise ValueError('Only Chromium trials are supported')
    names = 'content_shell pen_browser weston'
    root = shlex.quote(runtime)
    command = f'''for p in $(pidof {names}); do
case "$(readlink /proc/$p/exe)" in {root}/*)
echo PID=$p
cat /proc/$p/stat
grep -E '^(Rss|Pss|Swap|SwapPss):' /proc/$p/smaps_rollup
;; esac
done
grep -E '^(MemAvailable|SwapFree):' /proc/meminfo'''
    before = time.monotonic()
    raw = adb(command + '\necho CPU_FREQ=$(cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq 2>/dev/null)')
    result = {'at': (before + time.monotonic()) / 2, 'processes': {}, 'system': {}}
    process = None
    for line in raw.splitlines():
        if line.startswith('PID='):
            process = {}
            result['processes'][line[4:]] = process
        elif line.startswith('CPU_FREQ='):
            frequency=line.split('=',1)[1]
            result['cpu_freq_khz']=int(frequency) if frequency.isdigit() else None
        elif process is not None and ' (' in line:
            fields = line[line.rfind(')') + 2:].split()
            process.update(state=fields[0], birth=fields[19], ticks=int(fields[11]) + int(fields[12]))
        elif ':' in line:
            key, value = line.split(':', 1)
            if key in ('MemAvailable', 'SwapFree'):
                result['system'][key] = int(value.split()[0])
            elif process is not None:
                process[key] = int(value.split()[0])
    result['processes'] = {p: v for p, v in result['processes'].items()
                           if v.get('state') != 'Z' and 'Pss' in v}
    result['pss_kb'] = sum(v['Pss'] for v in result['processes'].values())
    result['swap_pss_kb'] = sum(v.get('SwapPss', 0) for v in result['processes'].values())
    return result


def stop(work, process):
    for name in ('runtime-supervisor','supervisor'):
        path = shlex.quote(work + '/'+name)
        receipt=adb(f'''if [ -f {path} ]; then
token=$(cat {path}); pid=${{token%%:*}}; birth=${{token#*:}}
case "$pid:$birth" in *[!0-9:]*|'') exit 2 ;; esac
if [ "$(awk '{{print $22}}' /proc/$pid/stat 2>/dev/null)" = "$birth" ]; then kill -TERM "$pid" && echo PEN_SIGNALED; fi
fi''')
        if receipt=='PEN_SIGNALED': break
    process.wait(timeout=35)


def run_trial(engine, mode, index, server, warm_profile=None):
    runtime = args.chromium
    case = f'{engine}-{mode}-{index}'
    if warm_profile:
        case += '-warm'
    work = '/userdisk/' + args.output.name + '-' + case
    with lock:
        events[case] = {}
    if adb('umask 077; mkdir ' + shlex.quote(work) + ' && echo PEN_CREATED') != 'PEN_CREATED':
        raise RuntimeError('Fresh trial directory could not be created')
    if warm_profile:
        if not warm_profile.startswith('/userdisk/' + args.output.name + '-'):
            raise RuntimeError('Warm state must belong to this suite')
        if adb('cp -a ' + shlex.quote(warm_profile + '/profile') + ' ' +
               shlex.quote(work + '/profile') + ' && echo PEN_COPIED') != 'PEN_COPIED':
            raise RuntimeError('Could not copy the exited cold trial profile')
    for path in (HERE / 'compare-session.sh', HERE.parent / 'runtime/watch-session.sh',
                 HERE.parent/'runtime/keep-screen.sh'):
        subprocess.run(['adb', '-s', args.serial, 'push', str(path), work + '/' + path.name],
                       check=True, stdout=subprocess.DEVNULL, timeout=15)
    if args.site:
        adb("printf '[settings]\\nsite_profile=desktop\\n' > " + shlex.quote(work + '/browser-state.ini'))
    host = 'pen-a.test' if args.workload=='activity' else args.host
    url = 'https://www.douyin.com/jingxuan' if args.site else (
        f'http://{host}:{server.server_port}/benchmark.html?case={case}&workload={args.workload}')
    if args.workload=='activity':
        url += '&peer='+urllib.parse.quote(f'http://pen-b.test:{server.server_port}',safe='')
    if args.workload == 'storage' and warm_profile:
        url += '&warm=1'
    launch_url = 'about:blank' if engine == 'chromium' else url
    command = ' '.join(shlex.quote(part) for part in
        ['sh', work + '/compare-session.sh', engine, runtime, work, mode, launch_url])
    if (args.site or args.workload in ('media','webrtc')) and engine == 'chromium':
        command = 'env CHROMIUM_MPP_MODE=auto ' + command
    if engine == 'chromium':
        command = ('env CHROMIUM_PEN_MEMORY_POLICY=' + args.memory_policy +
                   ' CHROMIUM_PEN_GPU_LIBRARY_SCOPE=' + args.gpu_library_scope +
                   ' CHROMIUM_PEN_DIAGNOSTICS=1 CHROMIUM_PEN_HIDE_TOOLBAR=1' +
                   ' CHROMIUM_PEN_COMPILER_PROFILE=' + args.compiler_profile +
                   ' CHROMIUM_PEN_PRESSURE_POLICY=' + args.pressure_policy + ' ' + command)
        if args.workload=='activity':
            command='env CHROMIUM_TEST_HOST_ADDRESS='+shlex.quote(args.host)+' '+command
    command += ' > ' + shlex.quote(work + '/trial.log') + ' 2>&1'
    launched_at=time.monotonic()
    process = subprocess.Popen(['adb', '-s', args.serial, 'shell', command],
                               stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    page = browser = trace = None
    forward = False
    result = {'engine': engine, 'mode': mode, 'trial': index, 'samples': [], 'url': url,
              'no_input_dispatched': True, 'includes_miniapp': False}
    result['mpp_mode'] = ('auto' if args.site or args.workload in ('media','webrtc') else 'off') if engine == 'chromium' else 'production-default'
    result.update(memory_policy=args.memory_policy, compiler_profile=args.compiler_profile,
                  gpu_library_scope=args.gpu_library_scope,
                  pressure_policy=args.pressure_policy,workload=args.workload,
                  warm=bool(warm_profile), workdir=work,launched_at=launched_at)
    try:
        if engine == 'chromium':
            subprocess.run(['adb', '-s', args.serial, 'forward', '--no-rebind', 'tcp:19222', 'tcp:9222'],
                           check=True, capture_output=True, timeout=10)
            forward = True
            deadline = time.monotonic() + 20
            while True:
                try:
                    target = next(p for p in get_json('http://127.0.0.1:19222/json/list') if p['type'] == 'page')
                    break
                except Exception:
                    if time.monotonic() > deadline or process.poll() is not None:
                        raise
                    time.sleep(0.5)
            page = Client(target['webSocketDebuggerUrl'])
            if args.workload in ('media','webrtc'): page.call('Media.enable')
            if args.workload=='activity':
                browser=Client(get_json('http://127.0.0.1:19222/json/version')['webSocketDebuggerUrl'])
                trace=MemoryTrace(browser)
                result['diagnostic_trace']=True
            page.call('Emulation.setUserAgentOverride', {'userAgent': DESKTOP_UA if args.site else UA,
                'acceptLanguage': 'zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7', 'platform': 'Linux aarch64'})
            if args.site:
                page.call('Emulation.setDeviceMetricsOverride', {'width':1280,'height':355,
                    'deviceScaleFactor':1,'mobile':False,'scale':0.75,'screenWidth':960,'screenHeight':266})
            page.call('Page.navigate', {'url': url})
        deadline = time.monotonic() + (100 if args.site or args.workload in ('source','activity') else 60 if args.workload in ('compile','storage') else 35)
        while time.monotonic() < deadline:
            value = sample(engine, runtime)
            result['samples'].append(value)
            with lock:
                result.update(events[case])
            if trace:
                now=time.monotonic()
                for label,phase in (('busy','start'),('idle','busy_end')):
                    if phase in result and label not in trace.dumps and now-result[phase]['at']>=8:
                        trace.dump(label)
            if value['system']['MemAvailable'] < 80 * 1024:
                raise RuntimeError('Available memory below 80MiB; ending owned trial')
            if result.get('finish') or process.poll() is not None:
                break
            time.sleep(2 if not args.site else 5)
        if not args.site and not result.get('finish'):
            raise RuntimeError('No completed benchmark report')
        if args.workload=='webrtc':
            rtc=result['finish']['data']
            if rtc.get('frames',0)<60 or rtc.get('received')!=8 or rtc.get('echoed')!=8 or rtc.get('connection')!='connected':
                raise RuntimeError('Synthetic WebRTC media/DataChannel regression failed')
        if args.workload=='media':
            media=result['finish']['data']
            if media.get('frames',0)<120 or media.get('width')!=1280 or media.get('height')!=720 or media.get('error'):
                raise RuntimeError('Local H264 decoded-frame regression failed')
        if args.workload == 'storage':
            stored = result['finish']['data']
            if not stored.get('current') or stored.get('persistedBefore') != bool(warm_profile):
                raise RuntimeError('Cookie/LocalStorage persistence or fresh Profile isolation failed')
        if page:
            if trace:
                result['source_dumps']=trace.finish(args.output/(case+'.trace.json'))
                trace=None
                totals={label:sum(row.get('uncompressed_size',0) for row in rows)
                        for label,rows in result['source_dumps'].items()}
                result['oopif_targets']=browser.call('Target.getTargets')['targetInfos']
                if not any(t['type']=='iframe' and 'pen-b.test' in t['url'] for t in result['oopif_targets']):
                    raise RuntimeError('Cross-site iframe did not run as an OOPIF target')
                if totals.get('busy',0)<39*1024*1024:
                    raise RuntimeError('Source was compressed while another renderer was active')
                if args.memory_policy=='balanced' and totals.get('idle',totals['busy'])>totals['busy']-32*1024*1024:
                    raise RuntimeError('Source parking did not resume after rendering became idle')
            if browser is None:
                browser = Client(get_json('http://127.0.0.1:19222/json/version')['webSocketDebuggerUrl'])
            gpu = browser.call('SystemInfo.getInfo')['gpu']
            result['gpu'] = {'devices':gpu.get('devices'), 'features':gpu.get('featureStatus')}
            if mode=='required' and gpu.get('featureStatus', {}).get('gpu_compositing') != 'enabled':
                raise RuntimeError('The requested Chromium GPU page compositor is not enabled')
            if mode == 'required':
                collected = subprocess.check_output(['python3', str(HERE / 'collect_gpu_scope.py'),
                    '--serial', args.serial, '--runtime', runtime, '--scope', args.gpu_library_scope],
                    text=True, timeout=30)
                result['gpu_scope_maps'] = json.loads(collected)
            result['page_state'] = page.call('Runtime.evaluate', {'expression':
                '({ready:document.readyState,width:innerWidth,height:innerHeight,title:document.title,url:location.origin+location.pathname})',
                'returnByValue':True})
            if args.workload in ('source','activity'):
                result['source_restored'] = page.call('Runtime.evaluate', {
                    'expression':'window.verifyParkedSource()', 'awaitPromise':True,
                    'returnByValue':True})['result'].get('value')
                if result['source_restored'] is not True:
                    raise RuntimeError('Parked source restoration failed')
            if args.workload in ('compile','game'):
                result['graphics_check']=page.call('Runtime.evaluate',{'expression':'window.penGraphicsCheck()',
                    'returnByValue':True})['result'].get('value')
                graphics=result['graphics_check'] or {}
                if graphics.get('error')!=0 or sum(graphics.get('pixel',[])[:3])<100:
                    raise RuntimeError('WebGL fixture rendered blank/invalid pixels')
            result['renderer_v8_flags']={}
            for pid in result['samples'][-1]['processes']:
                command=adb(f"tr '\\000' ' ' < /proc/{pid}/cmdline")
                if re.search(r'(^|\s)--type=renderer(\s|$)',command):
                    tf=re.search(r'--concurrent[-_]turbofan[-_]max[-_]threads=(\d+)',command)
                    mag=re.search(r'--concurrent[-_]maglev[-_]max[-_]threads=(\d+)',command)
                    if tf and mag:
                        result['renderer_v8_flags'][pid]=('--concurrent-turbofan-max-threads='+tf[1]+
                            ' --concurrent-maglev-max-threads='+mag[1])
            shot = page.call('Page.captureScreenshot', {'format':'png'})
            (args.output / (case + '.png')).write_bytes(base64.b64decode(shot['data']))
    except Exception as error:
        result['error'] = str(error)
    finally:
        if trace:
            try: trace.finish(args.output/(case+'.partial.trace.json'))
            except Exception as error: result['trace_cleanup_error']=str(error)
        if page:
            result['media_events']=page.events
            page.close()
        if browser:
            browser.close()
        try:
            stop(work, process)
        except Exception as error:
            result.setdefault('error','Owned trial cleanup failed')
            result['cleanup_error']=str(error)
        if forward:
            subprocess.run(['adb','-s',args.serial,'forward','--remove','tcp:19222'], check=True, timeout=10)
        result['log'] = adb('cat ' + shlex.quote(work + '/trial.log'))
        if engine=='chromium':
            if args.memory_policy in ('baseline','balanced') and ('resolved='+args.memory_policy) not in result['log']:
                result['error']='Requested memory policy did not resolve as expected'
            if 'unrecognized flag' in result['log'].lower():
                result['error']='V8 rejected a compiler flag'
            if args.require_pressure_policy:
                expected=args.pressure_policy=='on' and 'resolved=balanced' in result['log']
                observed='Pen pressure sampler interval_ms=2000' in result['log']
                if expected!=observed:
                    result.setdefault('error','Pressure evaluator did not match requested policy')
            if args.compiler_profile!='4-2' or 'Pen compiler budget' in result['log']:
                expected='4-2' if 'resolved=baseline' in result['log'] else args.compiler_profile
                tf,mag=expected.split('-')
                flags=result.get('renderer_v8_flags',{})
                if not flags or any('--concurrent-turbofan-max-threads='+tf not in line or
                                    '--concurrent-maglev-max-threads='+mag not in line for line in flags.values()):
                    result.setdefault('error','Compiler profile did not reach actual Renderer arguments')
        result['summary'] = summary(result)
        (args.output / (case + '.json')).write_text(json.dumps(result, indent=2))
    if host_identity() != original_hosts:
        raise RuntimeError('MiniApp identity changed')
    if adb('pidof content_shell pen_browser weston wpe-drm-minimal WPEWebProcess WPENetworkProcess'):
        raise RuntimeError('Trial processes remain; not continuing')
    if any(line.split()[0] in ('bifrost_kbase','x7_gpu_dt_enable') for line in adb('cat /proc/modules').splitlines()):
        raise RuntimeError('GPU modules remain; not continuing')
    print(json.dumps({'case':case,'summary':result['summary'],'error':result.get('error')}, ensure_ascii=False), flush=True)
    if result.get('error') and not args.site:
        raise RuntimeError(case + ': ' + result['error'])
    return result


if adb('uname -m') != 'aarch64' or not adb('uname -n').startswith('YoudaoDictionaryPen-'):
    raise SystemExit('Refusing non-ARM64 or non-dictionary device')
cfg = json.loads(adb('cat /etc/miniapp/resources/cfg.json'))['screen']
if (cfg['width'],cfg['height'],cfg['direction'],cfg.get('yoffset')) != (960,266,270,107):
    raise SystemExit('This preset is only validated for the 960x266/270/107 SKU')
for runtime in (args.chromium,):
    if not runtime.startswith('/userdisk/') or '..' in Path(runtime).parts:
        raise SystemExit('Require explicit bundle-owned runtime paths')
if adb('pidof content_shell pen_browser weston wpe-drm-minimal WPEWebProcess WPENetworkProcess'):
    raise SystemExit('Existing browser active; not stopping it')
original_hosts = host_identity()
server = http.server.ThreadingHTTPServer((args.host, 0), Handler)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
results = []
try:
    for index in range(1, args.trials + 1):
        selected = {'chromium-gpu':('chromium','required'),
                    'chromium-cpu':('chromium','off')}
        order = [selected[path] for path in args.paths]
        if index % 2 == 0:
            order.reverse()
        for engine, mode in order:
            cold = run_trial(engine, mode, index, server)
            results.append(cold)
            if args.warm:
                if engine != 'chromium':
                    raise RuntimeError('Warm-profile copy is currently Chromium-only')
                results.append(run_trial(engine, mode, index, server, cold['workdir']))
            time.sleep(3)
finally:
    server.shutdown()
    server.server_close()
    thread.join()
    try: restored=host_identity()==original_hosts
    except Exception: restored=False
    (args.output / 'suite.json').write_text(json.dumps({'results':[
        {'engine':r['engine'],'mode':r['mode'],'trial':r['trial'],'summary':r['summary']} for r in results],
        'host_identity_restored':restored,
        'fixture_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                          for p in (HERE/'fixtures').glob('*.html')},
        'limits':['CPU is one-core %, CLK_TCK=100; very short-lived or newly created children are excluded.',
                  'Page update/RAF measurements are not physical presentation FPS.',
                  'Chromium includes Weston; WPE uses direct DRM. MiniApp excluded and paused for both.',
                  'Fresh Profiles do not flush OS caches; live-site responses are not deterministic.',
                  'DevTools Network response collection and forced GC are not enabled.']}, indent=2))
