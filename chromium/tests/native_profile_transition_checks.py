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
"""Native Profile taps while a suite-owned SQLite writer lock delays IO."""
import hashlib
from contextlib import contextmanager
import json
import posixpath
from pathlib import Path
import re
import shlex
import subprocess
import time

from miniapp_rotation_trial import raw_point


def prepare_writer_helper(project,output,remote,adb,shell,evidence):
    helper=output/'profile-transition-fixture';sdk=Path('/srv/Pb-build/sdk/debian12-arm64')
    subprocess.run(['clang++-18','--target=aarch64-buildroot-linux-gnu',
        '--gcc-toolchain=/srv/Pb-build/sdk/toolchains/aarch64--glibc--stable-2018.11-1',
        '--sysroot='+str(sdk),'-fuse-ld=lld-18','-std=c++17','-O2','-Wall','-Wextra','-Werror',
        '-I'+str(project/'chromium/embedder'),'-I'+str(sdk/'usr/include/glib-2.0'),
        '-I'+str(sdk/'usr/lib/aarch64-linux-gnu/glib-2.0/include'),
        str(project/'chromium/tests/profile_transition_fixture.cc'),str(project/'chromium/embedder/pen_browser_store.cc'),
        '-lsqlite3','-lglib-2.0','-o',str(helper)],check=True)
    subprocess.run(['node',str(project/'scripts/verify_elf_abi.mjs'),str(helper)],check=True)
    q=shlex.quote;executable=remote+'/profile-transition-fixture'
    adb('push',helper,executable);shell('chmod 755 '+q(executable))
    evidence['writer_helper']={'source_sha256':hashlib.sha256((project/'chromium/tests/profile_transition_fixture.cc').read_bytes()).hexdigest(),
        'store_sha256':hashlib.sha256((project/'chromium/embedder/pen_browser_store.cc').read_bytes()).hexdigest(),
        'store_header_sha256':hashlib.sha256((project/'chromium/embedder/pen_browser_store.h').read_bytes()).hexdigest(),
        'binary_sha256':hashlib.sha256(helper.read_bytes()).hexdigest(),'seeding_requested':False}
    return executable


def prepare_transition_fixture(project,output,remote,work,runtime,url,adb,shell,evidence,legacy=False):
    executable=prepare_writer_helper(project,output,remote,adb,shell,evidence)
    evidence['writer_helper']['seeding_requested']=True
    q=shlex.quote
    shell('mkdir -p '+q(work)+'; chmod 700 '+q(work))
    seeded=shell('LD_LIBRARY_PATH='+q(runtime+'/lib')+' '+q(executable)+' seed '+q(work+'/chromium')+' '+q(url)+(' legacy' if legacy else '')+'; echo SEED_STATUS:$?').strip()
    assert seeded=='PROFILE_TRANSITION_FIXTURE_READY\nSEED_STATUS:0',seeded
    evidence['profile_transition_seed']={'helper_sha256':evidence['writer_helper']['binary_sha256'],
        'production_store_fixture':True,'not_profile_creation_ui_acceptance':True,'profiles':[1,2,3],'legacy_delete_intent_seeded':legacy}
    return executable


@contextmanager
def held_writer(shell,work,runtime,remote,helper,serial,output,phase,evidence,wait):
    q=shlex.quote;ready=remote+'/writer-'+phase+'.ready';stop=remote+'/writer-'+phase+'.stop'
    pid='';birth='';writer=None;released=False
    writer_log=(output/('writer-'+phase+'.log')).open('w')
    try:
        command='LD_LIBRARY_PATH='+q(runtime+'/lib')+' exec '+q(helper)+' lock '+q(work+'/chromium/browser.sqlite3')+' '+q(ready)+' '+q(stop)
        writer=subprocess.Popen(['adb','-s',serial,'shell',command],stdin=subprocess.DEVNULL,
            stdout=writer_log,stderr=subprocess.STDOUT,text=True)
        def locked():
            if writer.poll() is not None:raise AssertionError('Writer exited before READY: '+str(writer.returncode))
            return shell('cat '+q(ready)+' 2>/dev/null || true').strip()
        raw=wait(locked,'No actual SQLite writer lock')
        pid=str(json.loads(raw)['pid']);assert pid.isdecimal()
        birth=shell("awk '{print $22}' /proc/"+pid+'/stat').strip()
        actual=shell('readlink /proc/'+pid+'/exe').strip();expected=shell('readlink -f '+q(helper)).strip()
        assert posixpath.normpath(actual)==posixpath.normpath(expected),(actual,expected)
        record={'phase':phase,'pid':int(pid),'birth':birth,'exe':actual,'foreground_adb_owner':writer.pid,'ready_after_lock':True}
        evidence.setdefault('profile_writer_identities',[]).append(record)
        def release():
            nonlocal released
            if released:return
            shell('touch '+q(stop));writer.wait(timeout=3)
            record['exit_code']=writer.returncode
            assert writer.returncode==0,'Owned lock helper did not finish by normal rollback'
            released=True
        yield release
    finally:
        shell('touch '+q(stop))
        if writer:
            try:writer.wait(timeout=3)
            except subprocess.TimeoutExpired:writer.terminate();writer.wait(timeout=3)
        writer_log.close()
        if pid:
            deadline=time.monotonic()+2
            while time.monotonic()<deadline:
                stat=shell('cat /proc/'+pid+'/stat 2>/dev/null || true').strip()
                if not stat or stat[stat.rfind(')')+2:].split()[0]=='Z':break
                time.sleep(.05)
            else:
                if (shell("awk '{print $22}' /proc/"+pid+'/stat 2>/dev/null || true').strip()==birth and
                    shell('readlink /proc/'+pid+'/exe 2>/dev/null || true').strip()==actual):shell('kill -TERM '+pid)


def run_profile_transition_checks(shell,inject,work,runtime,remote,helper,owner,session,evidence,serial,output):
    q=shlex.quote
    def tap(x,y):
        x,y=raw_point(x,y,960,266,270,(113,378,0,960));inject(f'tap {x} {y}')
    def wait(predicate,label):
        deadline=time.monotonic()+12
        while time.monotonic()<deadline:
            value=predicate()
            if value:return value
            time.sleep(.05)
        raise AssertionError(label)
    def log():return shell('cat '+q(work+'/chromium.log'))
    def loaded():
        matches=re.findall(r'Pen session loaded profile=(\d+) tabs=',log())
        return int(matches[-1]) if matches else None
    def ready():return shell('cat '+q(work+'/browser-ready')).strip()==session and shell('cat '+q(work+'/input-enabled')).strip()=='1'
    assert loaded()==1,'Fresh transition fixture is not in DEFAULT'
    tap(920,22);tap(427,195);time.sleep(.2)
    with held_writer(shell,work,runtime,remote,helper,serial,output,'race',evidence,wait) as release:
        began=time.monotonic()
        tap(480,164)  # LEFT. The owned writer lock keeps its async commit pending.
        tap(480,220)  # RIGHT must not enqueue a second profile write.
        evidence['profile_transition_race']={'first':2,'second':3,'writer_lock':True,
            'tap_and_release_seconds':round(time.monotonic()-began,3)}
        release()
        assert evidence['profile_transition_race']['tap_and_release_seconds']<1.5,'Collector exceeded the normal 2s SQLite busy timeout'
        wait(lambda:loaded() in (2,3) and ready(),'Profile transition did not restart ready')
        active=loaded();evidence['profile_transition_race']['observed_profile']=active
        assert active==2,'Second tap replaced the first pending Profile transition: '+str(evidence['profile_transition_race'])
        assert shell("awk '{print $22}' /proc/"+owner['pid']+'/stat').strip()==owner['starttime']
        evidence['profile_transition_race']['verified']=True
    tap(920,22);tap(427,195);time.sleep(.2)
    marker='Pen restart pending code=75'
    pending_count=log().count(marker)
    with held_writer(shell,work,runtime,remote,helper,serial,output,'timeout',evidence,wait) as release:
        began=time.monotonic();tap(480,220)
        wait(lambda:log().count(marker)==pending_count+1,'No single pending restart for timeout case')
        wait(lambda:'Pen list panel=10 ' in log().rsplit(marker,1)[-1],'Failed switch did not rebuild its UI')
        assert loaded()==2 and ready(),'Failed switch changed Profile or stopped the browser'
        query="SELECT value FROM meta WHERE key='active_profile_id'"
        assert shell('sqlite3 -readonly '+q(work+'/chromium/browser.sqlite3')+' '+q(query)).strip()=='2'
        evidence['profile_transition_retry']={'failure_wait_seconds':round(time.monotonic()-began,3),
            'active_profile_after_busy':2,'browser_stayed_ready':True}
        release()
    tap(480,220)
    wait(lambda:loaded()==3 and ready(),'A failed pending transition did not unlock controls for retry')
    assert shell("awk '{print $22}' /proc/"+owner['pid']+'/stat').strip()==owner['starttime']
    evidence['profile_transition_retry'].update(retry_profile=3,verified=True)


def run_profile_mode_failure_checks(shell,inject,work,session,evidence):
    q=shlex.quote
    def tap(x,y):
        x,y=raw_point(x,y,960,266,270,(113,378,0,960));inject(f'tap {x} {y}')
    def log():return shell('cat '+q(work+'/chromium.log'))
    def loaded():
        rows=re.findall(r'Pen session loaded profile=(\d+) tabs=',log())
        return int(rows[-1]) if rows else None
    assert loaded()==1
    assert shell('sqlite3 -readonly '+q(work+'/chromium/browser.sqlite3')+' '+q('SELECT count(*) FROM profiles WHERE id=2')).strip()=='1','Legacy intent deleted retained Profile data'
    shell('mkdir -m 700 '+q(work+'/profile-mode'))
    tap(920,22);tap(427,195);time.sleep(.2)
    tap(480,164)
    marker='Pen restart pending code=75';deadline=time.monotonic()+12
    while time.monotonic()<deadline:
        text=log()
        ready=shell('cat '+q(work+'/browser-ready')).strip()==session
        if ready and (loaded()==2 or marker in text and 'Pen list panel=10 ' in text.rsplit(marker,1)[-1]):break
        time.sleep(.1)
    query="SELECT value FROM meta WHERE key='active_profile_id'"
    active=shell('sqlite3 -readonly '+q(work+'/chromium/browser.sqlite3')+' '+q(query)).strip()
    result={'loaded_profile':loaded(),'database_profile':int(active),'legacy_sidecar_directory':True,'ready':ready}
    evidence['profile_mode_publication']=result
    assert result['loaded_profile']==result['database_profile']==2 and ready, 'Profile choice split across database and sidecar: '+str(result)
    mode=shell('sqlite3 -readonly '+q(work+'/chromium/browser.sqlite3')+' '+q("SELECT value FROM meta WHERE key='session_profile_mode'")).strip()
    assert mode=='persistent','Profile choice has no authoritative committed mode'
    result['mode']=mode;result['verified']=True
    database=q(work+'/chromium/browser.sqlite3')
    trigger='pen_test_deny_profile_mode'
    assert shell('sqlite3 -readonly '+database+' '+q("SELECT count(*) FROM sqlite_schema WHERE name='"+trigger+"'")).strip()=='0'
    shell('sqlite3 '+database+' '+q("CREATE TRIGGER "+trigger+" BEFORE INSERT ON meta WHEN NEW.key='session_profile_mode' BEGIN SELECT RAISE(ABORT,'owned test mode failure'); END"))
    try:
        tap(920,22);tap(427,195);time.sleep(.2)
        count=log().count(marker);tap(480,220);deadline=time.monotonic()+12
        while time.monotonic()<deadline:
            text=log()
            if text.count(marker)==count+1 and 'Pen list panel=10 ' in text.rsplit(marker,1)[-1]:break
            time.sleep(.1)
        active=shell('sqlite3 -readonly '+database+' '+q(query)).strip()
        assert loaded()==2 and active=='2','Failed mode transaction changed active Profile'
        mode=shell('sqlite3 -readonly '+database+' '+q("SELECT value FROM meta WHERE key='session_profile_mode'")).strip()
        assert mode=='persistent'
        evidence['profile_mode_rollback']={'profile':2,'mode':mode,'constraint_injection':True,'ready':shell('cat '+q(work+'/browser-ready')).strip()==session}
        assert evidence['profile_mode_rollback']['ready']
    finally:shell('sqlite3 '+database+' '+q('DROP TRIGGER '+trigger))
    tap(480,220);deadline=time.monotonic()+12
    while time.monotonic()<deadline:
        if loaded()==3 and shell('cat '+q(work+'/browser-ready')).strip()==session:break
        time.sleep(.1)
    assert loaded()==3,'Rolled-back Profile choice did not permit a normal retry'
    assert shell('sqlite3 -readonly '+database+' '+q('SELECT count(*) FROM profiles WHERE id=2')).strip()=='1','Legacy deletion intent removed retained data after restart'
    evidence['profile_mode_rollback'].update(retry_profile=3,legacy_profile_retained=True,verified=True)


def run_profile_home_checks(shell,inject,work,runtime,remote,helper,owner,session,evidence,serial,output,mode):
    assert mode in ('released','held')
    q=shlex.quote
    def log():return shell('cat '+q(work+'/chromium.log'))
    def wait(predicate,label):
        deadline=time.monotonic()+8
        while time.monotonic()<deadline:
            value=predicate()
            if value:return value
            time.sleep(.025)
        raise AssertionError(label)
    def tap(x,y):
        x,y=raw_point(x,y,960,266,270,(113,378,0,960));inject(f'tap {x} {y}')
    assert re.findall(r'Pen session loaded profile=(\d+) tabs=',log())==['1']
    tap(920,22);tap(427,195);time.sleep(.2)
    before=log().count('Pen restart pending code=75')
    with held_writer(shell,work,runtime,remote,helper,serial,output,'home-'+mode,evidence,wait) as release:
        tap(480,164)
        wait(lambda:log().count('Pen restart pending code=75')==before+1,'No pending Profile selection before Home')
        started=time.monotonic()
        shell('miniapp_cli start 8080222437664451 index')
        wait(lambda:'Pen native control: orderly host shutdown' in log(),'Home did not reach the real browser shutdown handler')
        if mode=='released':release()
        def gone():
            raw=shell('cat /proc/'+owner['pid']+'/stat 2>/dev/null || true').strip()
            return not raw or raw[raw.rfind(')')+2:].split()[0]=='Z'
        wait(gone,'Pending Profile write prevented bounded Home exit')
        elapsed=time.monotonic()-started
        if mode=='held':release()
    text=log()
    loaded=re.findall(r'Pen session loaded profile=(\d+) tabs=',text)
    assert loaded==['1'],'A stale Profile completion restarted the stopped browser'
    assert shell('cat '+q(work+'/browser-session')).strip()==session
    assert not shell('pidof pen_browser weston browser-supervisor || true').strip()
    database=q(work+'/chromium/browser.sqlite3')
    active=shell('sqlite3 -readonly '+database+' '+q("SELECT value FROM meta WHERE key='active_profile_id'")).strip()
    assert active==('2' if mode=='released' else '1'),(mode,active)
    assert shell('sqlite3 -readonly '+database+' '+q('PRAGMA quick_check')).strip()=='ok'
    assert shell('sqlite3 -readonly '+database+' '+q('SELECT group_concat(id) FROM profiles ORDER BY id')).strip()=='1,2,3'
    assert shell('sqlite3 -readonly '+database+' '+q('SELECT count(*) FROM tabs WHERE profile_id=1')).strip()=='1'
    evidence['profile_home']={'mode':mode,'home_seconds':round(elapsed,3),'loaded_profiles':loaded,
        'active_profile':int(active),'same_session':True,'database_intact':True,'no_stale_restart':True}
