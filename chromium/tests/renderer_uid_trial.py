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
import hashlib,json,os,re,secrets,shlex,subprocess,sys,time,urllib.request,websocket
from pathlib import Path
base=Path(sys.argv[1]).resolve(strict=True)
if not re.fullmatch(r'renderer-uid\.[A-Za-z0-9]{8,32}',base.name) or not __debug__:
    raise ValueError("expected fresh renderer-uid.<nonce> evidence directory and enabled checks")
nonce=base.name.split('.')[1]
root='/userdisk/secondary/pb-isolate-'+nonce
def adb(*args):
    return subprocess.check_output(['adb','-s','MEA2300009007113',*args],text=True,timeout=12).strip()
def sh(script):
    s=adb('shell','sh -ec '+shlex.quote('cd '+root+'\ntest "$(cat .owner)" = '+nonce+'\n'+script+'\necho PB_DONE'))
    if not s.endswith('PB_DONE'):raise RuntimeError(s[:250])
    return s[:-7].strip()
def cleanup():
    print(sh("""for name in browser pool http; do
      test -f $name.pid || continue
      p=$(cat $name.pid)
      case "$name" in browser) exe=runtime/pen_seed;; pool) exe=bridge
        if test "$(readlink /proc/$p/exe)" = "$PWD/runtime/pen_seed"; then exe=runtime/pen_seed; fi;;
        http) exe=fixture;; esac
      if test -e /proc/$p/exe; then
        test "$(readlink /proc/$p/exe)" = "$PWD/$exe"
        test "$(awk '{print $5}' /proc/$p/stat)" = "$p"
        kill -TERM "$p"
      fi
    done
    sleep 1
    for p in /proc/[0-9]*; do
      exe=$(readlink "$p/exe" || true)
      case "$exe" in "$PWD"/bridge|"$PWD"/runtime/pen_browser|"$PWD"/runtime/pen_seed)
        group=$(awk '{print $5}' "$p/stat")
        if test "$group" = "$(cat pool.pid 2>/dev/null)" || test "$group" = "$(cat browser.pid)"; then
          kill -TERM "${p##*/}" || true
        fi;;
      esac
    done
    for p in /proc/[0-9]*; do
      exe=$(readlink "$p/exe" || true)
      case "$exe" in "$PWD"/*) echo busy; exit 1;; esac
    done
    rm -f renderer.sock browser.pid pool.pid http.pid
    rm -rf work tmp slot-58721 slot-58722 slot-58723 slot-58724 slot-58725 slot-58726 slot-58727 slot-58728
    echo cleaned"""))
def trial(mode,result):
    global sock
    assert sh('cat /proc/device-tree/model').strip('\x00\n')=='Rockchip RK3562 Y02 LP4 V10 Board'
    assert sh('cat /sys/class/backlight/backlight/bl_power')=='0'
    sh('hal-screen keep >/dev/null')
    hashes={f:hashlib.sha256((base/f).read_bytes()).hexdigest() for f in ('fixture','bridge','launch.sh')}
    if mode=='warm' or (base/'trial-files.json').exists():
        frozen=json.loads((base/'trial-files.json').read_text())
        for name in ('runtime/pen_browser','runtime/pen_seed'):
            hashes[name]=frozen[name]
    for f,h in hashes.items():
        assert sh('sha256sum '+f).split()[0]==h
    result.update(mode=mode,inputs=hashes)
    started=time.monotonic()
    print(sh('sh launch.sh '+mode+' '+secrets.token_hex(16)))
    for i in range(28):
        try:
            page=next(p for p in json.load(urllib.request.urlopen('http://127.0.0.1:49327/json/list',timeout=.5)) if p.get('url')=='about:blank')
            break
        except Exception:time.sleep(.3)
    else:raise ValueError('no test page')
    sock=websocket.create_connection(page['webSocketDebuggerUrl'],timeout=8,suppress_origin=True)
    marks={}
    seq=0
    def read():
        msg=json.loads(sock.recv())
        if msg.get('method')=='Tracing.dataCollected':
            for v in msg['params']['value']:
                if v.get('name') in ('pb-uid-top','pb-uid-child'):
                    marks[v['name']]=v['pid']
        return msg
    def call(method,**params):
        nonlocal seq
        seq+=1
        sock.send(json.dumps(dict(id=seq,method=method,params=params)))
        while True:
            msg=read()
            if msg.get('id')==seq:
                if 'error' in msg:raise ValueError(str(msg['error'])[:200])
                return msg['result']
    def js(expr):
        return call('Runtime.evaluate',expression=expr,returnByValue=True,awaitPromise=True)['result'].get('value')
    call('Page.navigate',url='http://127.0.0.1:49325/top')
    for i in range(30):
        values=js('[document.title,window.proof]')
        if values and values[1]: break
        time.sleep(.15)
    result['proof']=values
    result['host_to_both_results_ms']=round(1000*(time.monotonic()-started),1)
    view=sock
    info=json.load(urllib.request.urlopen('http://127.0.0.1:49327/json/version',timeout=2))
    trace=websocket.create_connection(info['webSocketDebuggerUrl'],timeout=8,suppress_origin=True)
    sock=trace
    call('Tracing.start',categories='blink.user_timing',transferMode='ReportEvents')
    sock=view
    for _ in range(4):
        js("performance.mark('pb-uid-top');frames[0].postMessage('mark','http://localhost:49325');true")
        time.sleep(.2)
    sock=trace
    call('Tracing.end')
    while read().get('method')!='Tracing.tracingComplete':pass
    trace.close()
    sock=view
    result['marks']=marks
    result['browser']=int(sh('cat browser.pid'))
    def answer(seed):
        for j in range(200000):seed=(1664525*seed+1013904223)&0xffffffff
        return (seed+13+2**31)%2**32-2**31
    assert values==['top:'+str(answer(1)),'child:'+str(answer(2))],values
    assert len(set(marks.values()))==2,marks
    uids=[]
    result['proc']={}
    for pid in [result['browser'],*marks.values()]:
        assert type(pid)==int and pid>1
        raw=sh(f'readlink /proc/{pid}/exe; grep -E "^(Uid|Gid|CapEff|CapBnd|CapPrm|CapInh|Groups|NoNewPrivs):" /proc/{pid}/status')
        result['proc'][pid]=raw
        expected='pen_seed'
        assert raw.splitlines()[0]==root+'/runtime/'+expected
        fields={x.split(':')[0]:x.split()[1:] for x in raw.splitlines()[1:]}
        uid=int(fields['Uid'][0])
        uids.append(uid)
        assert fields['Uid']==fields['Gid']==[str(uid)]*4 and not fields['Groups']
        assert fields['NoNewPrivs']==['1'] and all(int(fields[k][0],16)==0 for k in ('CapEff','CapInh','CapBnd','CapPrm'))
    assert uids[0]==58720 and (len(set(uids))==3 and all(58721<=x<=58728 for x in uids[1:]) if mode in ('split','warm') else set(uids)=={58720})
    result['uids']=uids
    if mode in ('split','warm'):
        pool=sh('grep "^uid-" browser.log' if mode=='warm' else 'cat pool.log')
        slots=int(os.environ.get('PB_TRIAL_SLOTS','8'))
        assert 2<=slots<=8
        for pid,uid in zip(marks.values(),uids[1:]):
            assert f'uid-files pid={pid} uid={uid} own=1 denied={slots}' in pool
            assert f'renderer={pid} uid={uid}' in pool
            if mode=='warm':
                assert f'uid-prewarm renderer={pid} uid={uid}' in pool
    result['status']='identity-pass'
    print('identity',uids,marks)
    workload=(Path(__file__).parent/'fixtures'/'uid-workload.js').read_text()
    sock.settimeout(14)
    for what in ['scroll','game']:
        sh('hal-screen keep >/dev/null')
        result[what]=js('('+workload+')("'+what+'")')
        print(what,result[what],flush=True)
        assert result[what]['visible']=='visible' and result[what]['score']>0
    result['pss']=sh("""for p in /proc/[0-9]*; do
      case "$(readlink "$p/exe" 2>/dev/null)" in "$PWD"/bridge|"$PWD"/runtime/pen_browser|"$PWD"/runtime/pen_seed)
        awk '/^Pss:|^SwapPss:/{sum+=$2;n++}END{if(n==2)print sum;else exit 1}' "$p/smaps_rollup";;
      esac
    done""")
    result['pss_kib']=sum(map(int,result['pss'].split()))
    assert sh('cat /sys/class/backlight/backlight/bl_power')=='0'
    for pid in marks.values():
        sample=sh(f"grep -E '^(Pss|SwapPss|Shared_Dirty|Shared_Clean|Private_Dirty|Private_Clean):' /proc/{pid}/smaps_rollup")
        result.setdefault('renderer_memory_kib',{})[pid]={row.split(':')[0]:int(row.split()[1]) for row in sample.splitlines()}
    result['status']='workload-pass'
def run(mode,name):
    global sock
    sock=None
    result={}
    assert not sh('pidof pen_browser || true')
    adb('forward','--no-rebind','tcp:49327','tcp:49326')
    try:
        trial(mode,result)
    finally:
        try:
            if sock:sock.close()
            for f in ['browser','pool','http']:
                data=sh(f'if test -f {f}.log; then tail -25 {f}.log; fi')
                (base/(name+'-'+f+'.log')).write_text(data)
        finally:
            try:
                adb('forward','--remove','tcp:49327')
            finally:
                try:
                    cleanup()
                    result['cleaned']=True
                finally:
                    (base/(name+'.json')).write_text(json.dumps(result,indent=2))
if __name__=='__main__':
    mode,name=sys.argv[2:]
    if mode not in ('base','split','direct','warm') or not re.fullmatch('[a-z]+[0-9]+',name) or (base/(name+'.json')).exists():
        raise ValueError("expected base, direct, split or warm, and fresh result identifier")
    run(mode,name)
