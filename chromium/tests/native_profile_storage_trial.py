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
"""Bounded full-engine filesystem faults in fresh owned data, with MiniApp untouched."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import sqlite3
import stat
import subprocess
import time

from native_session_restore_trial import SERIALS,digest
from remote_shell import checked_shell

PROJECT=Path(__file__).resolve().parents[2]
FAULTS=('site-link','site-dangling','site-file','key-empty','key-short','key-long',
        'key-fifo','key-link','key-hardlink','key-directory','key-public','key-owner')


def database_rows(dump):
    # Only sqlite3-generated dumps of this suite's synthetic database enter here.
    # REPLACE of an unchanged meta value can move its rowid/dump order at startup.
    with sqlite3.connect(':memory:') as database:
        database.executescript(dump)
        schema=database.execute('SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name').fetchall()
        tables=database.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
        assert [row[0] for row in tables]==['bookmarks','meta','profile_settings','profiles','sqlite_sequence','tab_navigation','tabs','visits']
        rows={}
        for (name,) in tables:
            columns=database.execute('PRAGMA table_info("'+name+'")').fetchall()
            rows[name]=database.execute('SELECT * FROM "'+name+'" ORDER BY '+','.join(str(i+1) for i in range(len(columns)))).fetchall()
        return dict(schema=schema,rows=rows)


def space_budget(runtime,seed,baseline=None):
    payload=0
    for path in (runtime,*runtime.rglob('*')):
        info=path.lstat()
        assert stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode),'Linked/special test runtime'
        payload+=((info.st_size+4095)//4096*4096) if stat.S_ISREG(info.st_mode) else 4096
    if baseline:payload+=(baseline.joinpath('pen_browser').stat().st_size+4095)//4096*4096
    payload+=(len(FAULTS)+bool(baseline))*((seed.stat().st_size+4095)//4096*4096)
    # No WebView/media is reached. Keep a bounded cache/log allowance and the
    # same 512MiB flash reserve used by the real-source capture fixture.
    reserve,allowance=512*1024**2,64*1024**2
    return dict(payload_bytes=payload,log_cache_allowance=allowance,reserve_bytes=reserve,
        required_bytes=payload+allowance+reserve)


def validate_inputs(runtime,seed,baseline=None):
    manifest=json.loads((runtime/'runtime-manifest.json').read_text())
    assert manifest['engine']=='pen_browser' and manifest['distribution_variant']=='cpu-clean'
    files={item['path']:item['sha256'] for item in manifest['files']}
    assert digest(runtime/'pen_browser')==files['pen_browser'],'Stale engine'
    names=('pen_browser_context.cc','pen_browser_context.h','pen_browser_main_parts.cc','pen_cookie_key.h')
    for name in names:
        assert digest(PROJECT/'chromium/embedder'/name)==manifest['embedder_inputs']['pen_browser/'+name], 'Stale Profile implementation'
    assert seed.is_file() and not seed.is_symlink()
    with sqlite3.connect(seed.resolve().as_uri()+'?mode=ro',uri=True) as database:
        assert database.execute('PRAGMA quick_check').fetchall()==[('ok',)]
        assert database.execute('PRAGMA user_version').fetchone()==(1,)
        assert database.execute('SELECT count(*) FROM tabs').fetchone()==(2,)
        assert database.execute('SELECT count(*) FROM profiles').fetchone()==(2,)
        assert database.execute("SELECT value FROM meta WHERE key='session_profile_mode'").fetchall()==[('persistent',)]
    if baseline:
        previous=json.loads((baseline/'runtime-manifest.json').read_text())
        old={item['path']:item['sha256'] for item in previous['files']}
        assert previous['engine']=='pen_browser' and digest(baseline/'pen_browser')==old['pen_browser']
        assert old['pen_browser']!=files['pen_browser']
        for name in files:
            if name.endswith(('.pak','.dat','.bin')):
                assert files[name]==old.get(name),'Baseline engine needs different resources'
    return manifest


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial',choices=SERIALS,required=True)
    parser.add_argument('--runtime',type=Path,required=True)
    parser.add_argument('--seed',type=Path,required=True)
    parser.add_argument('--baseline-runtime',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    validate_inputs(args.runtime,args.seed,args.baseline_runtime)
    args.output.mkdir(mode=0o700,parents=True,exist_ok=False)
    q=shlex.quote;remote='/userdisk/pen-profile-storage-'+str(time.time_ns())
    evidence=dict(kind='real_headless_profile_storage_faults',serial=args.serial,remote=remote,
        passed=False,cleaned=False,cases=[],engine_sha256=digest(args.runtime/'pen_browser'),
        manifest_sha256=digest(args.runtime/'runtime-manifest.json'),seed_sha256=digest(args.seed),
        inputs={str(path.relative_to(PROJECT)):digest(path) for path in (
            Path(__file__),PROJECT/'chromium/tests/profile_storage_seed.cc',PROJECT/'chromium/embedder/pen_browser_store.cc')},
        limits='Whole ARM64 headless error startup, not GPU, UI, Cookie persistence, sandbox or malicious concurrent root-path replacement acceptance.')
    created=False

    def adb(*parts,timeout=30):
        return subprocess.check_output(['adb','-s',args.serial,*map(str,parts)],text=True,
            stdin=subprocess.DEVNULL,stderr=subprocess.STDOUT,timeout=timeout).replace('\r','')
    def shell(command,timeout=30):return checked_shell(command,lambda wrapped:adb('shell',wrapped,timeout=timeout)).strip()
    def identity():
        pid=shell('pidof miniapp');assert re.fullmatch('[1-9][0-9]*',pid)
        return dict(pid=pid,birth=shell("awk '{print $22}' /proc/"+pid+'/stat'),
            boot=shell('cat /proc/sys/kernel/random/boot_id'),taint=shell('cat /proc/sys/kernel/tainted'),
            display=shell('cat /sys/class/backlight/backlight/bl_power'))
    def owned():
        command='for p in /proc/[0-9]*; do e=$(readlink "$p/exe") || continue; case "$e" in '+q(remote+'/runtime/pen_browser')+'|'+q(remote+'/runtime/pen-baseline')+') printf "%s|%s|" "${p##*/}" "$e"; awk \'{print $22}\' "$p/stat";; esac; done'
        rows=shell(command)
        return [line.split('|') for line in rows.splitlines() if line]
    def settle():
        for _ in range(40):
            if not owned():return True
            time.sleep(.05)
        return False
    def cleanup_children():
        for signal in ('TERM','KILL'):
            for pid,exe,birth in owned():
                assert pid.isdigit() and birth.isdigit()
                shell('test "$(readlink /proc/'+pid+'/exe)" = '+q(exe)+' && test "$(awk \'{print $22}\' /proc/'+pid+'/stat)" = '+q(birth)+' && kill -'+signal+' '+pid+' || true')
            if settle():return True
        return False
    def snapshot(paths):
        result={}
        for path in paths:
            text=shell('if test -L '+q(path)+'; then stat -c "%f|%a|%u|%g|%h|%s|%i" '+q(path)+'; readlink '+q(path)+
                '; elif test -e '+q(path)+'; then stat -c "%f|%a|%u|%g|%h|%s|%i" '+q(path)+
                '; if test -f '+q(path)+'; then sha256sum '+q(path)+'; fi; else printf absent; fi')
            result[path.removeprefix(remote+'/')]=text
        return result
    def trial(name,baseline=False,repeat=1):
        case=remote+'/cases/'+name;site=case+'/chromium/profiles/p1/site-data';foreign=case+'/foreign';key=site+'/CookieKey'
        shell('mkdir -m700 '+q(case)+' '+q(case+'/chromium'))
        adb('push',args.seed,case+'/chromium/browser.sqlite3')
        shell('chmod 600 '+q(case+'/chromium/browser.sqlite3')+'; mkdir -m700 '+q(case+'/chromium/profiles')+' '+q(case+'/chromium/profiles/p1'))
        fault='site-link' if baseline else name
        paths=[site,foreign,foreign+'/marker',foreign+'/CookieKey']
        if fault.startswith('site-'):
            if fault=='site-file':shell('printf retained-site > '+q(site))
            else:
                if fault=='site-link':shell('mkdir -m755 '+q(foreign)+'; printf retained-outside > '+q(foreign+'/marker'))
                shell('ln -s '+q(foreign)+' '+q(site))
        else:
            shell('mkdir -m700 '+q(site));paths+=[key,case+'/retained-key']
            if fault=='key-fifo':shell('mkfifo -m600 '+q(key))
            elif fault=='key-directory':shell('mkdir -m700 '+q(key))
            else:
                size={'key-empty':0,'key-short':3,'key-long':33}.get(fault,32)
                destination=case+'/retained-key' if fault in ('key-link','key-hardlink') else key
                shell('umask 077; printf %s '+q('k'*size)+' > '+q(destination))
                if fault=='key-link':shell('ln -s '+q(destination)+' '+q(key))
                elif fault=='key-hardlink':shell('ln '+q(destination)+' '+q(key))
                elif fault=='key-public':shell('chmod 644 '+q(key))
                elif fault=='key-owner':shell('chown 65534 '+q(key))
        database_command='sqlite3 -readonly '+q(case+'/chromium/browser.sqlite3')
        dump=database_command+' .dump'
        version_before=shell(database_command+' "PRAGMA user_version"')
        database_before=shell(dump);files_before=snapshot(paths)
        (args.output/(name+'-before.sql')).write_text(database_before+'\n')
        observations=[]
        for index in range(repeat):
            assert not owned(),'Do not overlap engine cases'
            if index==0:shell('mkdir -m700 '+' '.join(q(case+'/'+part) for part in ('home','cache','config','tmp')))
            command=' '.join(q(arg) for arg in (remote+'/runtime/'+('pen-baseline' if baseline else 'pen_browser'),
                '--no-sandbox','--disable-gpu','--disable-software-rasterizer','--disable-dev-shm-usage',
                '--ozone-platform=headless','--pen-memory-policy=baseline','--pen-workdir='+case,
                '--user-data-dir='+case+'/user-data','--pen-panel-width=936','--pen-panel-height=280'))
            log=case+'/engine-'+str(index)+'.log';began=time.monotonic()
            code=shell('ulimit -c 0; umask 077; export HOME='+q(case+'/home')+' XDG_CACHE_HOME='+q(case+'/cache')+
                ' XDG_CONFIG_HOME='+q(case+'/config')+' TMPDIR='+q(case+'/tmp')+' LD_PRELOAD= LD_LIBRARY_PATH='+q(remote+'/runtime/lib')+
                '; if timeout -k 3 8 '+command+' > '+q(log)+' 2>&1; then code=0; else code=$?; fi; printf "%s" "$code"',timeout=20)
            elapsed=time.monotonic()-began;text=shell('cat '+q(log))
            (args.output/(name+'-'+str(index)+'.log')).write_text(text+'\n')
            natural=settle();assert natural,'Error startup left owned children'
            observation=dict(exit=int(code),elapsed_seconds=round(elapsed,3),children_exited_naturally=natural,
                correct_profile_loaded='Pen session loaded profile=1 tabs=2' in text,
                storage_error='Pen profile storage unavailable; original data retained' in text)
            observations.append(observation)
            if not baseline and not (code=='76' and observation['storage_error'] and observation['correct_profile_loaded']):break
        files_after=snapshot(paths);database_after=shell(dump)
        (args.output/(name+'-after.sql')).write_text(database_after+'\n')
        before_rows,after_rows=database_rows(database_before),database_rows(database_after)
        version_after=shell(database_command+' "PRAGMA user_version"')
        record=dict(name=name,baseline=baseline,observations=observations,database_rows_unchanged=before_rows==after_rows,
            user_version_before=version_before,user_version_after=version_after,
            raw_dump_equal=database_before==database_after,
            database_rows_sha256=hashlib.sha256(json.dumps(after_rows,sort_keys=True).encode()).hexdigest(),files_before=files_before,files_after=files_after,
            files_unchanged=files_before==files_after)
        evidence['cases'].append(record)
        assert record['database_rows_unchanged'],'Failure changed the browser schema or data'
        assert version_before==version_after=='1','Failure changed the schema version'
        if baseline:
            assert not record['files_unchanged'] and observations[0]['exit'] not in (0,76,124,137),'Baseline did not reproduce the side effect/crash'
        else:
            assert record['files_unchanged'],'Failure changed or removed original storage'
            assert all(row['exit']==76 and row['storage_error'] and row['correct_profile_loaded'] for row in observations),observations
    try:
        assert shell('uname -m')=='aarch64' and shell('id -u')=='0'
        assert not shell('pidof pen_browser browser-supervisor weston wpe-drm-minimal WPEWebProcess WPENetworkProcess || true')
        evidence['before']=identity()
        evidence['space_budget']=space_budget(args.runtime,args.seed,args.baseline_runtime)
        evidence['available_bytes']=int(shell("df -Pk /userdisk | tail -n1 | awk '{print $4}'"))*1024
        assert evidence['available_bytes']>=evidence['space_budget']['required_bytes'],'Retain the calculated payload/log allowance and 512MiB device reserve'
        shell('umask 077; test ! -e '+q(remote)+' -a ! -L '+q(remote)+' && mkdir '+q(remote));created=True
        shell('mkdir -m700 '+q(remote+'/cases'))
        adb('push',args.runtime,remote+'/runtime',timeout=180)
        assert shell('sha256sum '+q(remote+'/runtime/pen_browser')).split()[0]==evidence['engine_sha256']
        if args.baseline_runtime:
            adb('push',args.baseline_runtime/'pen_browser',remote+'/runtime/pen-baseline',timeout=180)
            evidence['baseline_engine_sha256']=digest(args.baseline_runtime/'pen_browser')
            assert shell('sha256sum '+q(remote+'/runtime/pen-baseline')).split()[0]==evidence['baseline_engine_sha256']
            trial('baseline-site-link',baseline=True)
        for name in FAULTS:trial(name,repeat=2 if name in ('site-link','key-short','key-fifo') else 1)
        evidence['passed']=True
    finally:
        if created:
            evidence['cleanup_children_ok']=cleanup_children()
            if evidence['cleanup_children_ok']:
                shell('rm -rf '+q(remote));assert shell('test ! -e '+q(remote)+' && printf absent')=='absent'
                evidence['cleaned']=True
        evidence['after']=identity()
        evidence['framework_unchanged']=all(evidence.get('before',{}).get(key)==evidence['after'][key]
            for key in ('pid','birth','boot','taint'))
        with (args.output/'receipt.json').open('x') as stream:json.dump(evidence,stream,indent=2);stream.write('\n')
    assert evidence['cleaned'] and evidence['framework_unchanged']
    print(json.dumps({key:evidence[key] for key in ('serial','passed','cleaned','framework_unchanged')},indent=2))


if __name__=='__main__':main()
