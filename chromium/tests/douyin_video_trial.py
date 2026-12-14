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
"""Owned 30s homepage/video trial with an independent PSS guard."""
import argparse
import base64
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import threading
import time
from cdp_client import Client, get_json
from collect_gpu_scope import classify

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--serial', required=True)
    parser.add_argument('--runtime', required=True)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--limit-mib', type=int, default=640, choices=range(128, 641))
    parser.add_argument('--acknowledge-no-sandbox', action='store_true')
    parser.add_argument('--acknowledge-miniapp-pause', action='store_true')
    args = parser.parse_args()
    if not args.acknowledge_no_sandbox or not args.acknowledge_miniapp_pause:
        parser.error('Explicit diagnostic acknowledgements required')
    if not args.runtime.startswith('/userdisk/') or '..' in Path(args.runtime).parts:
        parser.error('Explicit bundle runtime required')
    os.umask(0o077)

    def adb(command, timeout=10):
        return subprocess.check_output(['adb','-s',args.serial,'shell',command],text=True,
            encoding='utf-8',errors='surrogateescape',stdin=subprocess.DEVNULL,
            timeout=timeout).replace('\r','').strip()

    def hosts():
        rows = {}
        for pid in adb('pidof miniapp').split():
            fields = adb('cat /proc/'+pid+'/stat').rsplit(')',1)[1].split()
            if fields[0] in ('T','Z'): raise RuntimeError('MiniApp not active')
            rows[pid] = fields[19]
        if not rows: raise RuntimeError('No live MiniApp')
        return rows

    if adb('uname -m')!='aarch64' or not adb('uname -n').startswith('YoudaoDictionaryPen-'):
        raise RuntimeError('Refusing non-ARM64 dictionary device')
    if adb('pidof pen_browser content_shell weston wpe-drm-minimal WPEWebProcess WPENetworkProcess'):
        raise RuntimeError('Existing browser active; not stopping it')
    original_hosts = hosts()
    config = json.loads(adb('cat /etc/miniapp/resources/cfg.json'))['screen']
    if (config['width'],config['height'],config['direction'],config.get('yoffset'))!=(960,266,270,107):
        raise RuntimeError('Preset only verified on 960x266/270/107')
    args.output.mkdir(parents=True,exist_ok=False)
    work = '/userdisk/'+args.output.name
    if adb('umask 077; mkdir '+shlex.quote(work)+' && echo CREATED')!='CREATED':
        raise RuntimeError('Fresh owned work directory required')
    for path in (HERE/'compare-session.sh',HERE.parent/'runtime/watch-session.sh',HERE.parent/'runtime/keep-screen.sh'):
        subprocess.run(['adb','-s',args.serial,'push',str(path),work+'/'+path.name],check=True,timeout=15)
    report = {'runtime':args.runtime,'workdir':work,'limit_mib':args.limit_mib,
        'limit_metric':'owned Chromium+Weston aggregate PSS; MiniApp excluded',
        'system_available_guard_mib':80,'samples':[],'phases':{},'clicked':False}
    lock = threading.Lock()
    done,tripped,stopped = threading.Event(),threading.Event(),threading.Event()
    process = page = browser = sampler = None
    forward = False
    previous,roles = {},{}

    def stop_owned():
        with lock:
            if stopped.is_set(): return
            stopped.set()
        receipt = shlex.quote(work+'/supervisor')
        adb(f'''if [ -f {receipt} ]; then
token=$(cat {receipt}); pid=${{token%%:*}}; birth=${{token#*:}}
case "$pid:$birth" in *[!0-9:]*|'') exit 2 ;; esac
if [ "$(awk '{{print $22}}' /proc/$pid/stat 2>/dev/null)" = "$birth" ]; then kill -TERM "$pid"; fi
fi''')

    def sample_loop():
        while not done.is_set():
            try:
                before = time.monotonic()
                root = shlex.quote(args.runtime.rstrip('/'))
                raw = adb(f'''for p in $(pidof pen_browser content_shell weston); do
case "$(readlink /proc/$p/exe)" in {root}/*)
echo PID=$p; cat /proc/$p/stat
grep -E '^(Rss|Pss|SwapPss):' /proc/$p/smaps_rollup
;; esac
done
grep -E '^(MemAvailable|SwapFree):' /proc/meminfo''')
                row = {'at':(before+time.monotonic())/2,'processes':{},'system':{}}
                current = None
                for line in raw.splitlines():
                    if line.startswith('PID='):
                        current={}; row['processes'][line[4:]]=current
                    elif current is not None and ' (' in line:
                        fields=line.rsplit(')',1)[1].split()
                        current.update(state=fields[0],birth=fields[19],ticks=int(fields[11])+int(fields[12]))
                    elif ':' in line:
                        key,value=line.split(':',1)
                        if key in ('MemAvailable','SwapFree'): row['system'][key]=int(value.split()[0])
                        elif current is not None: current[key]=int(value.split()[0])
                row['processes']={pid:p for pid,p in row['processes'].items() if p.get('state')!='Z' and 'Pss' in p}
                row['pss_kb']=sum(p['Pss'] for p in row['processes'].values())
                row['swap_pss_kb']=sum(p.get('SwapPss',0) for p in row['processes'].values())
                for pid,p in row['processes'].items():
                    identity=(pid,p['birth'])
                    if identity not in roles:
                        command=adb("tr '\\000' ' ' </proc/"+pid+'/cmdline')
                        roles[identity]=classify(command,adb('readlink /proc/'+pid+'/exe'))
                    p['role']=roles[identity]
                    prior=previous.get(identity)
                    if prior and row['at']>prior['at']:
                        p['cpu_one_core_percent']=(p['ticks']-prior['ticks'])/(row['at']-prior['at'])
                    previous[identity]={'at':row['at'],'ticks':p['ticks']}
                with lock: report['samples'].append(row)
                if row['pss_kb']>args.limit_mib*1024 or row['system']['MemAvailable']<80*1024:
                    report['guard']={'at':row['at'],'reason':'pss_limit' if row['pss_kb']>args.limit_mib*1024 else 'system_available',
                                     'pss_kb':row['pss_kb'],'available_kb':row['system']['MemAvailable']}
                    tripped.set(); stop_owned(); break
            except Exception as error:
                report.setdefault('sampling_errors',[]).append(str(error))
                tripped.set()
                try: stop_owned()
                except Exception as stop_error: report['guard_stop_error']=str(stop_error)
                break
            done.wait(max(0.1,1.5-(time.monotonic()-before)))

    def phase(name):
        start=time.monotonic(); report['phases'][name]={'start':start}
        while time.monotonic()-start<30 and not tripped.is_set():
            if process.poll() is not None: raise RuntimeError('Browser supervisor exited')
            time.sleep(0.1)
        report['phases'][name]['end']=time.monotonic()
        if tripped.is_set(): raise RuntimeError('Memory/sample guard terminated the trial')

    def picture(name):
        capture=page.call('Page.captureScreenshot',{'format':'png','fromSurface':True,'captureBeyondViewport':False})
        path=args.output/(name+'.png'); path.write_bytes(base64.b64decode(capture['data']))
        return str(path.resolve())

    try:
        command=' '.join(shlex.quote(p) for p in ['sh',work+'/compare-session.sh','chromium',args.runtime,work,'required','about:blank'])
        command=('env CHROMIUM_PEN_MEMORY_POLICY=baseline CHROMIUM_PEN_COMPILER_PROFILE=4-2 '
            'CHROMIUM_PEN_PRESSURE_POLICY=off CHROMIUM_PEN_GPU_LIBRARY_SCOPE=scoped '
            'CHROMIUM_PEN_DIAGNOSTICS=1 CHROMIUM_PEN_HIDE_TOOLBAR=1 CHROMIUM_MPP_MODE=auto '+command)
        process=subprocess.Popen(['adb','-s',args.serial,'shell',command+' > '+shlex.quote(work+'/trial.log')+' 2>&1'],
                                 stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        sampler=threading.Thread(target=sample_loop,daemon=True); sampler.start()
        subprocess.run(['adb','-s',args.serial,'forward','--no-rebind','tcp:19222','tcp:9222'],check=True,timeout=10)
        forward=True; deadline=time.monotonic()+20
        while True:
            try:
                target=next(t for t in get_json('http://127.0.0.1:19222/json/list') if t['type']=='page'); break
            except Exception:
                if time.monotonic()>deadline or tripped.is_set(): raise
                time.sleep(0.25)
        page=Client(target['webSocketDebuggerUrl'])
        browser=Client(get_json('http://127.0.0.1:19222/json/version')['webSocketDebuggerUrl'])
        page.call('Media.enable')
        page.call('Emulation.setUserAgentOverride',{'userAgent':
            'Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'acceptLanguage':'zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7','platform':'Linux aarch64'})
        page.call('Emulation.setDeviceMetricsOverride',{'width':1280,'height':355,'deviceScaleFactor':1,
            'mobile':False,'scale':0.75,'screenWidth':960,'screenHeight':266})
        page.call('Page.navigate',{'url':'https://www.douyin.com/jingxuan'})
        phase('homepage')
        try: report['homepage_image']=picture('homepage')
        except Exception as error: report['homepage_capture_error']=str(error)
        print(json.dumps({'step':'homepage_30s','image':report.get('homepage_image'),
            'capture_error':report.get('homepage_capture_error'),
            'command_file':str((args.output/'click.json').resolve())},ensure_ascii=False),flush=True)
        selection=None; deadline=time.monotonic()+45
        while time.monotonic()<deadline and not tripped.is_set():
            command_file=args.output/'click.json'
            if command_file.is_file():
                selection=json.loads(command_file.read_text()); break
            if process.poll() is not None: raise RuntimeError('Browser exited while choosing a video')
            time.sleep(0.1)
        if not selection or selection.get('abort'): raise RuntimeError('No verified video target; not clicking blindly')
        x,y=selection['x'],selection['y']
        if not 0<=x<1280 or not 0<=y<355: raise ValueError('Click outside CSS viewport')
        report['click']={'x':x,'y':y,'at':time.monotonic()}
        page.call('Input.dispatchMouseEvent',{'type':'mouseMoved','x':x,'y':y})
        page.call('Input.dispatchMouseEvent',{'type':'mousePressed','x':x,'y':y,'button':'left','clickCount':1})
        page.call('Input.dispatchMouseEvent',{'type':'mouseReleased','x':x,'y':y,'button':'left','clickCount':1})
        report['clicked']=True
        try: report['video_entry_image']=picture('video-entry')
        except Exception as error: report['video_entry_capture_error']=str(error)
        print(json.dumps({'step':'video_entry','image':report.get('video_entry_image'),
            'command_file':str((args.output/'video-confirm.json').resolve())},ensure_ascii=False),flush=True)
        confirmation=None; deadline=time.monotonic()+45
        while time.monotonic()<deadline and not tripped.is_set():
            command_file=args.output/'video-confirm.json'
            if command_file.is_file(): confirmation=json.loads(command_file.read_text()); break
            if process.poll() is not None: raise RuntimeError('Browser exited before video confirmation')
            time.sleep(0.1)
        if not confirmation or confirmation.get('abort'): raise RuntimeError('Video entry not confirmed')
        if 'x' in confirmation:
            x,y=confirmation['x'],confirmation['y']
            if not 0<=x<1280 or not 0<=y<355: raise ValueError('Confirmation outside viewport')
            report['video_confirmation']={'x':x,'y':y,'at':time.monotonic()}
            page.call('Input.dispatchMouseEvent',{'type':'mousePressed','x':x,'y':y,'button':'left','clickCount':1})
            page.call('Input.dispatchMouseEvent',{'type':'mouseReleased','x':x,'y':y,'button':'left','clickCount':1})
        phase('after_click')
        try: report['after_click_image']=picture('after-click')
        except Exception as error: report['after_click_capture_error']=str(error)
        try:
            report['videos']=page.call('Runtime.evaluate',{'expression':
                'Array.from(document.querySelectorAll("video")).map(v=>({paused:v.paused,time:v.currentTime,ready:v.readyState,width:v.videoWidth,height:v.videoHeight,total:v.getVideoPlaybackQuality().totalVideoFrames,error:v.error?v.error.code:null}))',
                'returnByValue':True})['result'].get('value')
        except Exception as error: report['video_query_error']=str(error)
        report['gpu']=browser.call('SystemInfo.getInfo')['gpu']['featureStatus']
    except Exception as error: report['error']=str(error)
    finally:
        if page: report['media_events']=page.events; page.close()
        if browser: browser.close()
        try:
            if process: stop_owned(); process.wait(timeout=35)
        except Exception as error: report['cleanup_error']=str(error)
        done.set()
        if sampler: sampler.join(timeout=12)
        if forward: subprocess.run(['adb','-s',args.serial,'forward','--remove','tcp:19222'],check=True,timeout=10)
        try:
            report['miniapp_restored']=hosts()==original_hosts
            report['remaining_processes']=adb('pidof pen_browser content_shell weston')
            report['log']=adb('cat '+shlex.quote(work+'/trial.log'))
        except Exception as error: report['final_audit_error']=str(error)
        (args.output/'result.json').write_text(json.dumps(report,indent=2,ensure_ascii=True))
        print(json.dumps({'step':'finished','error':report.get('error'),'guard':report.get('guard'),
            'clicked':report['clicked'],'restored':report.get('miniapp_restored'),'output':str(args.output.resolve())},ensure_ascii=False),flush=True)
    return 1 if report.get('error') or report.get('cleanup_error') or not report.get('miniapp_restored') else 0


if __name__=='__main__': raise SystemExit(main())
