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
"""Independent bounded file observation; never a source of capture authority."""
from pathlib import Path
import hashlib
import math
import shlex
import subprocess
from native_process_sample import stat_identity


def summarize_host_observations(text):
    """First-seen publication ages, not continuous freshness or input latency."""
    lines=text.splitlines()
    assert len(text)<=2*1024*1024 and 3<=len(lines)<=6002,'Unbounded/incomplete host observation log'
    assert lines[0].startswith('READY ') and lines[0][6:].isdecimal() and lines[-1]=='STOPPED'
    fields={'mono','wall','allowed','valid','observed','state','gate','read_us','authority_observed'}
    samples=[];previous=0;last_observed=0;regressions=expired=0;ages={}
    for line in lines[1:-1]:
        parts=line.split();assert parts[0]=='SAMPLE' and len(parts)==len(fields)+1,'Invalid host observation row'
        pairs=[part.split('=') for part in parts[1:]]
        assert all(len(pair)==2 and pair[1].isdecimal() for pair in pairs)
        row={key:int(value) for key,value in pairs};assert set(row)==fields and len(row)==len(pairs)
        assert row['mono']>previous and row['allowed'] in (0,1) and row['valid'] in (0,1)
        assert row['state'] in (0,1,2) and row['gate'] in (0,48,49)
        previous=row['mono'];samples.append(row)
        if row['valid'] and row['observed']:
            regressions+=int(bool(last_observed) and row['observed']<last_observed)
            last_observed=row['observed']
        clear=row['valid'] and row['state']==1 and row['gate']==49
        age=row['mono']-row['observed']
        if clear and row['observed'] and age>500000:expired+=1
        if (clear and row['allowed'] and row['authority_observed']==row['observed'] and
                row['observed'] and 0<=age<=500000):
            ages.setdefault(row['observed'],age)
    assert ages,'No coherent fresh authority observations; absence is not zero latency'
    values=sorted(ages.values())
    quantile=lambda p:values[max(0,math.ceil(len(values)*p)-1)]
    return dict(samples=len(samples),unique_fresh_publications=len(values),expired_clear_samples=expired,
        observed_regressions=regressions,
        first_seen_age_us=dict(p50=quantile(.5),p95=quantile(.95),maximum=max(values)),
        maximum_read_us=max(row['read_us'] for row in samples),
        scope='First coherent observations at 20ms polling; independent file reads, not atomic snapshots, continuous freshness, media quality or input-to-photon latency')


class CaptureHostProbe:
    def __init__(self,serial,shell,adb,remote,work,session,output):
        self.serial,self.shell,self.adb=serial,shell,adb
        self.executable=remote+'/capture-host-probe'
        self.work,self.session,self.output=work,session,output
        self.process=self.log=self.error=None
        self.pid=self.birth=None

    def start(self):
        project=Path(__file__).resolve().parents[2]
        binary=self.output/'capture-host-probe'
        source=Path(__file__).with_suffix('.cc')
        source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
        headers={name:hashlib.sha256((project/'chromium/shared'/name).read_bytes()).hexdigest()
            for name in ('pen-capture-host.h','pen-host-scene-wire.h')}
        command=['clang++-18','--target=aarch64-buildroot-linux-gnu',
            '--gcc-toolchain=/srv/Pb-build/sdk/toolchains/aarch64--glibc--stable-2018.11-1',
            '--sysroot=/srv/Pb-build/sdk/debian12-arm64','-fuse-ld=lld-18','-std=c++17','-O2',
            '-Wall','-Wextra','-Werror','-I'+str(project/'chromium/shared'),str(source),'-o',str(binary)]
        subprocess.run(command,check=True)
        assert hashlib.sha256(source.read_bytes()).hexdigest()==source_hash
        assert headers=={name:hashlib.sha256((project/'chromium/shared'/name).read_bytes()).hexdigest() for name in headers}
        subprocess.run(['node',str(project/'scripts/verify_elf_abi.mjs'),str(binary)],check=True)
        self.adb('push',binary,self.executable)
        self.shell('chmod 700 '+shlex.quote(self.executable))
        digest=hashlib.sha256(binary.read_bytes()).hexdigest()
        assert self.shell('sha256sum '+shlex.quote(self.executable)).split()[0]==digest
        self.log=(self.output/'capture-host-probe.log').open('w')
        self.error=(self.output/'capture-host-probe.err').open('w')
        # A regular log, not an undrained stdout pipe, bounds observer lifetime
        # independently of the test client's rate of reading evidence.
        self.process=subprocess.Popen(['adb','-s',self.serial,'shell','exec '+shlex.quote(self.executable)+' '+
            shlex.quote(self.work)+' '+shlex.quote(self.session)],stdin=subprocess.DEVNULL,
            stdout=self.log,stderr=self.error)
        import time
        deadline=time.monotonic()+5
        while time.monotonic()<deadline:
            lines=(self.output/'capture-host-probe.log').read_text().splitlines()
            if lines and lines[0].startswith('READY '):
                self.pid=lines[0].split()[1];break
            if self.process.poll() is not None:break
            time.sleep(.02)
        assert self.pid and self.pid.isdecimal(),'No native observation receipt'
        assert self.shell('readlink /proc/'+self.pid+'/exe').strip()==self.executable
        self.birth=stat_identity(self.shell('cat /proc/'+self.pid+'/stat'))['birth']
        return {'pid':self.pid,'birth':self.birth,'binary_sha256':digest,
            'source_sha256':source_hash,'deadline_seconds':120,'headers':headers,'compile_command':command}

    def close(self):
        try:
            if self.pid:
                executable=self.shell('readlink /proc/'+self.pid+'/exe 2>/dev/null || true').strip()
                if executable==self.executable:
                    assert stat_identity(self.shell('cat /proc/'+self.pid+'/stat'))['birth']==self.birth
                    self.shell('kill -TERM '+self.pid)
            elif self.process and self.process.poll() is None:
                raise AssertionError('Observer ownership unavailable; retain evidence until its native deadline')
            if self.process:
                try:self.process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    self.process.terminate();self.process.wait(timeout=5)
                    raise AssertionError('Observer remote exit is not confirmed')
        finally:
            if self.log:self.log.close()
            if self.error:self.error.close()
        if self.pid:
            assert self.shell('readlink /proc/'+self.pid+'/exe 2>/dev/null || true').strip()!=self.executable

    def summary(self):
        path=self.output/'capture-host-probe.log'
        return dict(log_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
            **summarize_host_observations(path.read_text()))
