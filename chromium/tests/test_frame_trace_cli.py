# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual C diagnostic client against bounded Unix peers; no DRM hardware access."""
import array
import errno
import json
import os
from pathlib import Path
import socket
import struct
import subprocess
import tempfile
import threading
import unittest

PROJECT=Path(__file__).resolve().parents[2]
MAGIC=0x50454e43
HEADER=struct.Struct('<10I3Q')
RECORD=struct.Struct('<11Q')
REQUEST=struct.Struct('<12I')


def chunk(first,count,total=65,**changes):
    fields=dict(magic=MAGIC,version=1,op=6,error=0,count=count,total=total,overwritten=0,
        incomplete=0,gpu=0,first_serial=1 if total else 0,started_ns=100,stopped_ns=10000,clock_errors=0)
    fields.update(changes)
    body=b''
    for serial in range(first,first+count):
        now=100+serial*20
        body+=RECORD.pack(serial,serial,now,now+1,now+2,now+2,now+2,now+3,now+4,now+5,now)
    return HEADER.pack(*fields.values())+body+b'\0'*(64-count)*RECORD.size


class TraceClient(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.workspace=tempfile.TemporaryDirectory();root=Path(cls.workspace.name)
        cls.binary=root/'capture'
        sdk=Path(os.environ.get('CHROMIUM_SDK_ROOT','/srv/Pb-build/sdk'))/'debian12-arm64'
        subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-g','-O1',
            '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(PROJECT/'chromium/platform'),
            '-idirafter',str(sdk/'usr/include'),'-I'+str(sdk/'usr/include/libdrm'),
            str(PROJECT/'tools/diagnostics/pen_drm_capture.c'),'-l:libdrm.so.2','-l:libpng16.so.16',
            '-o',str(cls.binary)],check=True)

    @classmethod
    def tearDownClass(cls):cls.workspace.cleanup()

    def test_missing_socket_reports_connection_failure(self):
        with tempfile.TemporaryDirectory() as temporary:
            result=subprocess.run([str(self.binary),str(Path(temporary)/'missing'),'--stats'],
                text=True,capture_output=True,timeout=8)
        self.assertEqual(result.returncode,1)
        self.assertEqual(result.stdout,'')
        self.assertIn('DRM capture connect:',result.stderr)
        self.assertNotIn('Sanitizer',result.stderr)

    def run_peer(self,replies,option='--trace',rights=0):
        with tempfile.TemporaryDirectory() as temporary:
            path=str(Path(temporary)/'peer');errors=[];requests=[]
            server=socket.socket(socket.AF_UNIX,socket.SOCK_SEQPACKET)
            server.bind(path);server.listen(1);server.settimeout(4)
            def serve():
                try:
                    for payload in replies:
                        peer,_=server.accept()
                        with peer:
                            peer.settimeout(2)
                            request=peer.recv(128);self.assertEqual(len(request),REQUEST.size)
                            requests.append(REQUEST.unpack(request))
                            if rights:
                                fd=os.open('/dev/null',os.O_RDONLY)
                                try:peer.sendmsg([payload],[(socket.SOL_SOCKET,socket.SCM_RIGHTS,array.array('i',[fd]*rights))])
                                finally:os.close(fd)
                            else:peer.send(payload)
                except BaseException as error:errors.append(error)
            thread=threading.Thread(target=serve);thread.start()
            try:
                options=list(option) if isinstance(option,tuple) else [option]
                result=subprocess.run([str(self.binary),path,*options],text=True,capture_output=True,timeout=8,
                    env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:abort_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
            finally:thread.join(timeout=5);server.close()
            self.assertFalse(thread.is_alive());self.assertEqual(errors,[])
            return result,requests

    def test_only_valid_pre_lease_busy_has_retryable_status(self):
        options=('/dev/dri/never-opened','/never-created.png')
        busy=REQUEST.pack(MAGIC,1,1,errno.EBUSY,*([0]*8))
        result,requests=self.run_peer([busy],options)
        self.assertEqual(requests[0][2],1)
        self.assertEqual(result.returncode,75,result.stderr)
        self.assertEqual(result.stdout,'')
        self.assertEqual(result.stderr,'DRM capture lease busy\n')
        for reply in (busy[:-1],REQUEST.pack(MAGIC,2,1,errno.EBUSY,*([0]*8)),
                      REQUEST.pack(MAGIC,1,1,errno.EACCES,*([0]*8))):
            result,_=self.run_peer([reply],options)
            self.assertEqual(result.returncode,1,result.stderr)
            self.assertNotIn('lease busy',result.stderr)

    def test_exact_chunks_and_cursor_without_drm_or_buffer_leases(self):
        result,requests=self.run_peer([chunk(1,64),chunk(65,1)])
        self.assertEqual(result.returncode,0,result.stderr)
        data=json.loads(result.stdout)
        self.assertEqual([row['serial'] for row in data['records']],list(range(1,66)))
        self.assertEqual([row[2] for row in requests],[6,6])
        self.assertEqual([row[4] for row in requests],[0,64])
        self.assertEqual(data['capacity'],1024)
        result,_=self.run_peer([chunk(0,0,total=0)])
        self.assertEqual(result.returncode,0,result.stderr);self.assertEqual(json.loads(result.stdout)['records'],[])

    def test_changed_metadata_duplicate_cursor_and_bad_headers_fail_without_partial_json(self):
        first=chunk(1,64)
        cases=[
            [chunk(1,1,total=1,version=2)],[chunk(1,1,total=1,op=3)],
            [chunk(1,1,total=1,error=16)],[chunk(1,1,total=1025)],
            [chunk(1,1,total=1,gpu=2)],[chunk(1,1,total=1,started_ns=0)],
            [chunk(1,1,total=1,stopped_ns=99)],
            [chunk(1,1,total=1)[:-1]],[chunk(1,1,total=1)+b'x'],
            [first,chunk(65,1,stopped_ns=10001)],[first,chunk(64,1)],
            [first,chunk(65,0)]]
        for replies in cases:
            with self.subTest(headers=replies[0][:16]):
                result,_=self.run_peer(replies)
                self.assertNotEqual(result.returncode,0);self.assertEqual(result.stdout,'')

    def test_trace_replies_reject_unexpected_file_descriptors(self):
        result,_=self.run_peer([chunk(1,1,total=1)],rights=1)
        self.assertNotEqual(result.returncode,0);self.assertEqual(result.stdout,'')
        for op,option in ((4,'--trace-start'),(5,'--trace-stop')):
            ack=REQUEST.pack(MAGIC,1,op,0,*([0]*8))
            result,requests=self.run_peer([ack],option)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertTrue(json.loads(result.stdout)['accepted']);self.assertEqual(requests[0][2],op)
            for count in (1,2):
                result,_=self.run_peer([ack],option,rights=count)
                self.assertNotEqual(result.returncode,0);self.assertEqual(result.stdout,'')


if __name__=='__main__':unittest.main()
