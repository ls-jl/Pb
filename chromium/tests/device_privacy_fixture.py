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
"""Owned, bounded loopback fixture; no insecure-origin or certificate override."""
import hashlib
import re
from pathlib import Path
import select
import shlex
import subprocess


class DevicePrivacyFixture:
    files=('data-seat.html','privacy-frame.html','privacy-sw.js')

    def __init__(self,serial,adb,shell,directory,remote,output,files=None,deadline_seconds=600,rtc_session=None,host_forward=False):
        self.serial,self.adb,self.shell=serial,adb,shell
        self.directory,self.remote,self.output=directory,remote,output
        self.process=self.error=None
        self.pid=self.birth=None
        assert type(host_forward) is bool
        self.host_forward=host_forward
        self.forward_attempted=False
        assert type(deadline_seconds) is int and deadline_seconds in (600,1800)
        self.deadline_seconds=deadline_seconds
        assert rtc_session is None or (type(rtc_session) is str and re.fullmatch('[0-9a-f]{32}',rtc_session))
        self.rtc_session=rtc_session
        self.executable=remote+'/privacy-http'
        if files is not None:
            mse_files=('rotation-seat.html','rotation-webgl.js','mse-seat.html','mse-720.mp4','mse-360.mp4')
            assert files and len(set(files))==len(files) and (len(files)<=4 or tuple(files)==mse_files) and set(files)<=set(self.files+('ime-controls.html','dialog-seat.html',
                'rotation-seat.html','rotation-webgl.js','settings-seat.html','compare-scroll.html','gpu-recovery.html','gpu-kernel-reset.html','gpu-frame-integrity.html','gpu-recovery-rtc.js','gpu-recovery-h264.mp4','native-webgl-performance.html','capture-consent.html','capture-audio.html','capture-camera.html','capture-av.html','capture-encode.js','capture-ordinary.html','capture-frame.html',
                'remote-rtc-seat.html','hevc-seat.html','hevc-main8.mp4','hevc-fragmented.mp4','hevc-packets.json',
                'media-seat.html','test-720p30.mp4','mse-seat.html','mse-720.mp4','mse-360.mp4',
                'rtc-stats-seat.html','rtc-stats-iterator.js','input-seat.html','native-ime-seat-frame.html'))
            self.files=tuple(files)
        assert rtc_session is None or self.files==('remote-rtc-seat.html',),'RTC transport must use its isolated fixture'

    def _host_routes(self):
        rows=[line.split() for line in self.adb('forward','--list').splitlines() if line.strip()]
        assert all(len(row)==3 for row in rows),'Malformed ADB forward table'
        return [row for row in rows if row[1]=='tcp:49153']

    def _start_host_forward(self):
        assert not self._host_routes(),'The fixture observer port is already owned'
        self.forward_attempted=True  # Cleanup also covers a lost creation response.
        self.adb('forward','--no-rebind','tcp:49153','tcp:49153')
        assert self._host_routes()==[[self.serial,'tcp:49153','tcp:49153']]

    def _close_host_forward(self):
        if not self.forward_attempted:return
        routes=self._host_routes()
        if routes:
            assert routes==[[self.serial,'tcp:49153','tcp:49153']],'Fixture port ownership changed; do not remove it'
            self.adb('forward','--remove','tcp:49153')
            assert not self._host_routes(),'Fixture forward still exists'
        self.forward_attempted=False

    def start(self):
        q=shlex.quote
        binary=self.output/'privacy-http'
        source=Path(__file__).with_name('privacy_http.c')
        source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
        subprocess.run(['clang-18','--target=aarch64-linux-gnu','--sysroot=/srv/Pb-build/sdk/debian12-arm64',
            '-fuse-ld=lld-18','-O2','-std=c11','-Wall','-Wextra','-Werror',
            str(source),'-o',str(binary)],check=True)
        assert hashlib.sha256(source.read_bytes()).hexdigest()==source_hash, 'Fixture source changed during compile'
        project=Path(__file__).resolve().parents[2]
        subprocess.run(['node',str(project/'scripts/verify_elf_abi.mjs'),str(binary)],check=True)
        self.adb('push',binary,self.executable)
        self.shell('chmod 700 '+q(self.executable))
        hashes={}
        for name in self.files:
            path=self.directory/name
            hashes[name]=hashlib.sha256(path.read_bytes()).hexdigest()
            self.adb('push',path,self.remote+'/'+name)
        expected={**hashes,'privacy-http':hashlib.sha256(binary.read_bytes()).hexdigest()}
        actual={Path(path).name:digest for digest,path in (line.split() for line in self.shell(
            'sha256sum '+' '.join(q(self.remote+'/'+name) for name in expected)).splitlines())}
        assert actual==expected,'Device fixture transport hashes differ'
        self.error=(self.output/'privacy-http.log').open('w')
        lifetime='' if self.deadline_seconds==600 else ' '+str(self.deadline_seconds)
        if self.rtc_session:lifetime=' --rtc-session '+q(self.rtc_session)+(' 1800' if self.deadline_seconds==1800 else '')
        self.process=subprocess.Popen(['adb','-s',self.serial,'shell','exec '+q(self.executable)+' '+q(self.remote)+' 49153'+lifetime],
            stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=self.error,text=True)
        assert select.select([self.process.stdout],[],[],10)[0],'No loopback fixture ready receipt'
        ready=self.process.stdout.readline().strip().split()
        assert len(ready)==3 and ready[0]=='READY' and ready[1].isdecimal() and ready[2]=='49153', \
            {'ready':ready,'status':self.process.poll(),'stderr':(self.output/'privacy-http.log').read_text()[:2048]}
        self.pid=ready[1]
        assert self.shell('readlink /proc/'+self.pid+'/exe').strip()==self.executable
        self.birth=self.shell("awk '{print $22}' /proc/"+self.pid+'/stat').strip()
        if self.host_forward:self._start_host_forward()
        return {'binary_sha256':hashlib.sha256(binary.read_bytes()).hexdigest(),
            'source_sha256':source_hash,'device_hashes_verified':True,
            'files':hashes,'pid':self.pid,'birth':self.birth,'loopback_only':True,
            'deadline_seconds':self.deadline_seconds,'security_overrides':False,
            'host_forwarded':self.host_forward,
            'rtc_memory_signaling':self.rtc_session is not None}

    def close(self):
        try:self._close_host_forward()
        finally:self._close_process()

    def _close_process(self):
        q=shlex.quote
        # Also recover a child whose READY line was lost at the ADB boundary.
        pid=self.pid or self.shell('cat '+q(self.remote+'/http-owner')+' 2>/dev/null || true').strip()
        if pid and pid.isdecimal():
            actual=self.shell('readlink /proc/'+pid+'/exe 2>/dev/null || true').strip()
            birth=self.shell("awk '{print $22}' /proc/"+pid+'/stat 2>/dev/null || true').strip()
            if actual==self.executable and (self.birth is None or birth==self.birth):
                self.shell('kill -TERM '+pid)
        if self.process:
            try:self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.process.terminate();self.process.wait(timeout=5)
            self.process.stdout.close()
        if self.error:self.error.close()
        if pid and pid.isdecimal():
            assert self.shell('readlink /proc/'+pid+'/exe 2>/dev/null || true').strip()!=self.executable, 'Owned HTTP fixture remains alive'
