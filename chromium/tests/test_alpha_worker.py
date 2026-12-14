# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual worker IPC/mapping and full coverage; host DMA sync is mocked."""
from array import array
from contextlib import contextmanager
import os
from pathlib import Path
import signal
import socket
import struct
import subprocess
import tempfile
import time
import unittest

ROOT=Path(__file__).resolve().parents[2]
REQUEST=struct.Struct('<16IQ')
REPLY=struct.Struct('<IIQII8Q')
MAGIC=0x50415332
VERSION=2


def request(sequence=1,**changes):
    values=dict(magic=MAGIC,version=VERSION,width=32,height=24,pitch=128,offset=0,
        format=0x34325241,reserved=0,x=0,y=0,w=32,h=24,
        skip_x=0,skip_y=0,skip_w=0,skip_h=0,sequence=sequence)
    values.update(changes)
    return REQUEST.pack(*values.values())


class AlphaWorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary=tempfile.TemporaryDirectory(prefix='alpha-worker-tests-')
        cls.root=Path(cls.temporary.name);cls.binary=cls.root/'worker'
        subprocess.run(['cc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror',
            '-fsanitize=address,undefined','-fno-pie','-no-pie',
            str(ROOT/'chromium/tests/alpha_worker_test.c'),'-o',str(cls.binary)],check=True)

    @classmethod
    def tearDownClass(cls):cls.temporary.cleanup()

    @contextmanager
    def worker(self,**extra):
        parent,child=socket.socketpair(socket.AF_UNIX,socket.SOCK_SEQPACKET)
        error=tempfile.TemporaryFile()
        actions=[(os.POSIX_SPAWN_CLOSE,parent.fileno()),(os.POSIX_SPAWN_DUP2,child.fileno(),3)]
        if child.fileno()!=3:actions.append((os.POSIX_SPAWN_CLOSE,child.fileno()))
        actions.append((os.POSIX_SPAWN_DUP2,error.fileno(),2))
        env={k:v for k,v in os.environ.items() if not k.startswith('ALPHA_TEST_')}
        env.update(ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1',**extra)
        pid=os.posix_spawn(str(self.binary),[str(self.binary),str(os.getpid())],env,file_actions=actions)
        child.close();parent.settimeout(3)
        try:yield parent,pid
        finally:
            parent.close()
            limit=time.monotonic()+3
            while time.monotonic()<limit:
                done,status=os.waitpid(pid,os.WNOHANG)
                if done:break
                time.sleep(.005)
            else:
                os.kill(pid,signal.SIGKILL);done,status=os.waitpid(pid,0)
                self.fail('Worker did not retire on private socket close')
            error.seek(0);raw=error.read();error.close()
            self.assertNotIn(b'Sanitizer',raw);self.assertNotIn(b'runtime error:',raw)
            self.exit_code=os.waitstatus_to_exitcode(status)

    @contextmanager
    def source(self,size=3072):
        fd=os.memfd_create('owned-alpha-test',os.MFD_CLOEXEC);os.ftruncate(fd,size)
        try:yield fd
        finally:os.close(fd)

    def send(self,channel,packet,fds):
        rights=[(socket.SOL_SOCKET,socket.SCM_RIGHTS,array('i',fds))] if fds else []
        self.sent_ns=time.monotonic_ns()
        self.assertEqual(channel.sendmsg([packet],rights),len(packet))

    def reply(self,channel,sequence,covered):
        raw,ancillary,flags,_=channel.recvmsg(REPLY.size,32)
        observed=time.monotonic_ns()
        self.assertEqual(len(raw),REPLY.size);self.assertFalse(ancillary);self.assertEqual(flags,0)
        magic,version,actual,value,reserved,duration,*timing=REPLY.unpack(raw)
        self.assertEqual((magic,version,actual,value,reserved),(MAGIC,VERSION,sequence,covered,0))
        self.assertGreaterEqual(duration,0)
        received,mapped,synced,scanned,ended,completed,cpu=timing
        self.assertEqual(sorted([self.sent_ns,received,mapped,synced,scanned,ended,completed,observed]),
            [self.sent_ns,received,mapped,synced,scanned,ended,completed,observed])
        self.assertEqual(duration,scanned-synced)
        if cpu!=2**64-1:self.assertLessEqual(cpu,completed-received)
        return dict(received=received,mapped=mapped,synced=synced,scanned=scanned,ended=ended,completed=completed,cpu=cpu)

    def test_complete_pixels_roi_skip_and_source_unchanged(self):
        with self.source(4096) as fd,self.worker() as (channel,_):
            data=bytearray(4096);sequence=0
            for point,skip,expected in ((None,None,0),((0,0),None,1),((31,23),None,1),
                    ((9,8),(8,7,3,3),0),((7,8),(8,7,3,3),1),((0,0),(0,0,32,24),0)):
                data[:]=b'\x00'*len(data)
                for index in range(0,len(data),4):data[index:index+3]=b'\x99\xab\xef'
                if point:data[point[1]*128+point[0]*4+3]=0x80
                os.pwrite(fd,data,0);sequence+=1
                options={} if skip is None else dict(zip(('skip_x','skip_y','skip_w','skip_h'),skip))
                self.send(channel,request(sequence,**options),[fd]);self.reply(channel,sequence,expected)
                self.assertEqual(os.pread(fd,len(data),0),data)
            data[:]=b'\x00'*len(data);data[0]=0xff;data[4+4*128+4*4+3]=0xff
            os.pwrite(fd,data,0)
            sequence+=1
            self.send(channel,request(sequence,offset=4,x=4,y=4,w=1,h=1),[fd]);self.reply(channel,sequence,1)
            sequence+=1
            self.send(channel,request(sequence,offset=4,x=5,y=4,w=1,h=1),[fd]);self.reply(channel,sequence,0)
        self.assertEqual(self.exit_code,0)

    def test_invalid_metadata_fds_sequence_and_truncation_never_ack(self):
        invalid=[dict(magic=0),dict(version=VERSION+1),dict(sequence=0),dict(width=0),dict(height=0),
            dict(pitch=127),dict(offset=3),dict(offset=2**32-4),dict(format=0),dict(reserved=1),
            dict(x=31,w=2),dict(y=24),dict(skip_w=1,skip_h=0),dict(skip_x=2**32-1,skip_w=2,skip_h=1)]
        with self.source() as fd:
            for options in invalid:
                with self.subTest(options=options),self.worker() as (channel,_):
                    self.send(channel,request(**options),[fd]);self.assertEqual(channel.recv(1024),b'')
                self.assertEqual(self.exit_code,4)
            for fds,packet in (([],request()),([fd,fd],request()),([fd],request()+b'junk'),([fd],request()[:-1])):
                with self.subTest(length=len(packet),fds=len(fds)),self.worker() as (channel,_):
                    self.send(channel,packet,fds);self.assertEqual(channel.recv(1024),b'')
                self.assertEqual(self.exit_code,4)
            with self.worker() as (channel,_):
                self.send(channel,request(),[fd]);self.reply(channel,1,0)
                self.send(channel,request(),[fd]);self.assertEqual(channel.recv(1024),b'')
            self.assertEqual(self.exit_code,4)

    def test_mapping_sync_failures_never_return_clear(self):
        for fault in ('start','end'):
            with self.source() as fd,self.worker(ALPHA_TEST_FAIL=fault) as (channel,_):
                self.send(channel,request(),[fd]);self.assertEqual(channel.recv(1024),b'')
            self.assertEqual(self.exit_code,5)
        with self.source(64) as fd,self.worker() as (channel,_):
            self.send(channel,request(),[fd]);self.assertEqual(channel.recv(1024),b'')
        self.assertEqual(self.exit_code,5)

    def test_parent_keeps_progress_while_actual_worker_is_busy(self):
        with self.source() as fd,self.worker(ALPHA_TEST_DELAY='1') as (channel,_):
            self.send(channel,request(),[fd]);started=time.monotonic();ticks=0
            channel.settimeout(.004)
            while True:
                try:
                    raw=channel.recv(REPLY.size);break
                except socket.timeout:ticks+=1
            self.assertGreaterEqual(ticks,5)
            self.assertGreaterEqual(time.monotonic()-started,.075)
            self.assertEqual(REPLY.unpack(raw)[:5],(MAGIC,VERSION,1,0,0))
            timing=REPLY.unpack(raw)[6:]
            self.assertGreaterEqual(timing[2]-timing[1],75000000)
        self.assertEqual(self.exit_code,0)

    def test_clock_phase_cleanup_and_optional_cpu(self):
        for phase in range(1,7):
            log=self.root/('sync-clock-'+str(phase));log.unlink(missing_ok=True)
            with self.source() as fd,self.worker(ALPHA_TEST_MONO_FAIL=str(phase),ALPHA_TEST_SYNC_LOG=str(log)) as (channel,_):
                self.send(channel,request(),[fd]);self.assertEqual(channel.recv(1024),b'')
                self.assertEqual(os.pread(fd,3072,0),b'\0'*3072)
            self.assertEqual(self.exit_code,5)
            self.assertEqual(log.read_text() if log.exists() else '', 'SE' if phase>=3 else '')
        for phase in (1,2):
            with self.source() as fd,self.worker(ALPHA_TEST_CPU_FAIL=str(phase)) as (channel,_):
                self.send(channel,request(),[fd]);self.assertEqual(self.reply(channel,1,0)['cpu'],2**64-1)
            self.assertEqual(self.exit_code,0)
        for key in ('ALPHA_TEST_CPU_BACKWARDS','ALPHA_TEST_CPU_EXCESS'):
            with self.source() as fd,self.worker(**{key:'1'}) as (channel,_):
                self.send(channel,request(),[fd]);self.assertEqual(self.reply(channel,1,0)['cpu'],2**64-1)
            self.assertEqual(self.exit_code,0)

    def test_old_version_packet_is_rejected(self):
        with self.source() as fd,self.worker() as (channel,_):
            self.send(channel,request(version=1,magic=0x50415331),[fd]);self.assertEqual(channel.recv(1024),b'')
        self.assertEqual(self.exit_code,4)

    def test_candidate_matches_the_actual_production_full_scan(self):
        source=(ROOT/'chromium/platform/pen-visibility.c').read_text()
        start=source.index('static enum pen_visibility_state scan_alpha(')
        end=source.index('static bool same_object(',start)
        (self.root/'production-scan.inc').write_text(source[start:end])
        binary=self.root/'scan-equivalence'
        subprocess.run(['cc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror',
            '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(self.root),
            str(ROOT/'chromium/tests/alpha_scan_equivalence_test.c'),'-o',str(binary)],check=True)
        subprocess.run([str(binary)],check=True,timeout=10,env=dict(os.environ,
            ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))


if __name__=='__main__':unittest.main()
