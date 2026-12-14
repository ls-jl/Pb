# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import os
import json
from pathlib import Path
import select
import socket
import subprocess
import tempfile
import time
import unittest
import urllib.error
import urllib.request


class PrivacyHttpTests(unittest.TestCase):
    def test_real_loopback_server_routes_cookie_probe_and_owned_shutdown(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary); binary=root/'privacy-http'
            subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-O1',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',
                str(Path(__file__).with_name('privacy_http.c')),'-o',str(binary)],check=True)
            (root/'data-seat.html').write_text('fixture only')
            (root/'privacy-frame.html').write_text('child')
            (root/'ime-controls.html').write_text('owned IME fixture')
            (root/'input-seat.html').write_text('owned input parent')
            (root/'native-ime-seat-frame.html').write_text('owned input child')
            (root/'settings-seat.html').write_text('owned settings fixture')
            (root/'rotation-seat.html').write_text('owned cross-site IME fixture')
            (root/'rotation-webgl.js').write_text('// owned rotation script')
            (root/'capture-encode.js').write_text('// owned capture encoder fixture')
            (root/'rtc-stats-seat.html').write_text('owned stats control')
            (root/'rtc-stats-iterator.js').write_text('// owned stats iterator control')
            for name in ('hevc-main8.mp4','hevc-fragmented.mp4'):(root/name).write_bytes(bytes(range(256))*4)
            (root/'gpu-recovery-h264.mp4').write_bytes(b'0123456789abcdef')
            (root/'gpu-frame-integrity.html').write_text('owned gpu-frame-integrity.html')
            movie=bytes(range(256))*1024
            for name in ('test-720p30.mp4','mse-720.mp4'):(root/name).write_bytes(movie)
            (root/'mse-360.mp4').write_bytes(b'')
            (root/'hevc-packets.json').write_text('{"frames":12}')
            for name in ('compare-scroll.html','native-webgl-performance.html','gpu-kernel-reset.html','capture-camera.html','capture-av.html'):(root/name).write_text('owned '+name)
            (root/'privacy-sw.js').symlink_to(root/'private.txt')
            (root/'private.txt').write_text('must not serve')
            for lifetime in ('','0','601','1801','999999'):
                rejected=subprocess.run([str(binary),str(root),'0',lifetime],capture_output=True,timeout=3)
                self.assertEqual(rejected.returncode,2)
                self.assertFalse((root/'http-owner').exists())
            child=subprocess.Popen([str(binary),str(root),'0','1800'],stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
            pending=None
            try:
                self.assertTrue(select.select([child.stdout],[],[],5)[0])
                ready=child.stdout.readline().split();self.assertEqual(ready[:2],['READY',str(child.pid)])
                endpoint='http://127.0.0.1:'+ready[2]
                opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
                with opener.open(endpoint+'/data-seat.html?marker=base',timeout=2) as response:
                    self.assertEqual(response.read(),b'fixture only');self.assertEqual(response.headers['Cache-Control'],'no-store')
                for name in ('test-720p30.mp4','mse-720.mp4'):
                    for method in ('GET','HEAD'):
                        with opener.open(urllib.request.Request(endpoint+'/'+name,method=method),timeout=2) as response:
                            self.assertEqual(response.status,200)
                            self.assertEqual(response.headers['Content-Type'],'video/mp4')
                            self.assertEqual(int(response.headers['Content-Length']),len(movie))
                            self.assertEqual(response.headers['Accept-Ranges'],'bytes')
                            self.assertEqual(response.read(),b'' if method=='HEAD' else movie)
                        request=urllib.request.Request(endpoint+'/'+name,method=method,headers={'Range':'bytes=16000-34000'})
                        with opener.open(request,timeout=2) as response:
                            self.assertEqual(response.status,206)
                            self.assertEqual(response.headers['Content-Range'],'bytes 16000-34000/'+str(len(movie)))
                            self.assertEqual(response.read(),b'' if method=='HEAD' else movie[16000:34001])
                with opener.open(endpoint+'/mse-360.mp4',timeout=2) as response:self.assertEqual(response.read(),b'')
                with self.assertRaises(urllib.error.HTTPError) as failure:
                    opener.open(urllib.request.Request(endpoint+'/mse-360.mp4',headers={'Range':'bytes=0-'}),timeout=2)
                self.assertEqual(failure.exception.code,416);failure.exception.close()
                (root/'mse-360.mp4').unlink();(root/'mse-360.mp4').symlink_to(root/'private.txt')
                with self.assertRaises(urllib.error.HTTPError) as failure:opener.open(endpoint+'/mse-360.mp4',timeout=2)
                self.assertEqual(failure.exception.code,404);failure.exception.close()
                (root/'mse-360.mp4').unlink();os.mkfifo(root/'mse-360.mp4')
                with self.assertRaises(urllib.error.HTTPError) as failure:opener.open(endpoint+'/mse-360.mp4',timeout=2)
                self.assertEqual(failure.exception.code,404);failure.exception.close()
                with (root/'mse-720.mp4').open('wb') as file:file.truncate(16*1024*1024+1)
                with self.assertRaises(urllib.error.HTTPError) as failure:opener.open(endpoint+'/mse-720.mp4',timeout=2)
                self.assertEqual(failure.exception.code,413);failure.exception.close()
                (root/'mse-720.mp4').write_bytes(movie)
                with socket.create_connection(('127.0.0.1',int(ready[2])),timeout=2) as connection:
                    connection.sendall(b'GET /test-720p30.mp4 HTTP/1.1\r\nHost: 127.0.0.1\r\nRange: bytes=0-9\r\nRange: bytes=20-29\r\n\r\n')
                    self.assertTrue(connection.recv(512).startswith(b'HTTP/1.1 400'))
                for method in ('GET','HEAD'):
                    for header,expected,bounds in (('bytes=2-5',b'2345','2-5'),('bytes=12-',b'cdef','12-15'),('bytes=0-99',b'0123456789abcdef','0-15')):
                        request=urllib.request.Request(endpoint+'/gpu-recovery-h264.mp4',headers={'Range':header},method=method)
                        with opener.open(request,timeout=2) as response:
                            self.assertEqual(response.status,206);self.assertEqual(response.headers['Accept-Ranges'],'bytes')
                            self.assertEqual(response.headers['Content-Range'],'bytes '+bounds+'/16')
                            self.assertEqual(response.read(),b'' if method=='HEAD' else expected)
                for header,code in (('bytes=16-',416),('bytes=5-2',416),('bytes=0-2,4-5',400),('broken',400),('bytes=-3',400),('bytes='+('9'*100)+'-',400)):
                    with self.assertRaises(urllib.error.HTTPError) as caught:
                        opener.open(urllib.request.Request(endpoint+'/gpu-recovery-h264.mp4',headers={'Range':header}),timeout=2)
                    self.assertEqual(caught.exception.code,code);caught.exception.close()
                with opener.open(endpoint+'/ime-controls.html?limits=1',timeout=2) as response:
                    self.assertEqual(response.read(),b'owned IME fixture')
                for name,content in (('input-seat.html',b'owned input parent'),('native-ime-seat-frame.html',b'owned input child')):
                    with opener.open(endpoint+'/'+name+'?iframe=1',timeout=2) as response:self.assertEqual(response.read(),content)
                with opener.open(endpoint+'/settings-seat.html',timeout=2) as response:
                    self.assertEqual(response.read(),b'owned settings fixture')
                for name,content in (('rtc-stats-seat.html',b'owned stats control'),('rtc-stats-iterator.js',b'// owned stats iterator control')):
                    with opener.open(endpoint+'/'+name,timeout=2) as response:self.assertEqual(response.read(),content)
                for language in ('zh-CN,zh;q=0.9,en-US;q=0.8,en;q=0.7','en-US,en;q=0.9'):
                    ua='Owned "quoted" \\ fixture'
                    request=urllib.request.Request(endpoint+'/settings-seat.html?probe=headers',
                        headers={'Accept-Language':language,'User-Agent':ua,'Cookie':'must-not-reflect',
                                 'Authorization':'Bearer must-not-reflect'})
                    with opener.open(request,timeout=2) as response:
                        self.assertEqual(response.headers['Content-Type'],'application/json')
                        self.assertEqual(json.load(response),{'language':language,'ua':ua})
                for headers in ('Accept-Language: en\r\nAccept-Language: zh',
                        'User-Agent: first\r\nUser-Agent: second','User-Agent: '+('x'*1024),
                        'Accept-Language: '+('x'*256),'User-Agent: bad\x01value'):
                    with socket.create_connection(('127.0.0.1',int(ready[2])),timeout=2) as connection:
                        connection.sendall(('GET /settings-seat.html?probe=headers HTTP/1.1\r\nHost: 127.0.0.1\r\n'+headers+'\r\n\r\n').encode())
                        self.assertTrue(connection.recv(512).startswith(b'HTTP/1.1 400'))
                with opener.open(endpoint+'/rotation-seat.html?ime=1&child=1',timeout=2) as response:
                    self.assertEqual(response.read(),b'owned cross-site IME fixture')
                with opener.open(endpoint+'/rotation-webgl.js',timeout=2) as response:
                    self.assertEqual(response.headers['Content-Type'],'application/javascript')
                    self.assertEqual(response.read(),b'// owned rotation script')
                with opener.open(endpoint+'/capture-encode.js',timeout=2) as response:
                    self.assertEqual(response.headers['Content-Type'],'application/javascript')
                    self.assertEqual(response.read(),b'// owned capture encoder fixture')
                for name in ('hevc-main8.mp4','hevc-fragmented.mp4'):
                    with opener.open(endpoint+'/'+name,timeout=2) as response:
                        self.assertEqual(response.headers['Content-Type'],'video/mp4')
                        self.assertEqual(response.read(),bytes(range(256))*4)
                with opener.open(endpoint+'/hevc-packets.json',timeout=2) as response:
                    self.assertEqual(response.headers['Content-Type'],'application/json')
                    self.assertEqual(response.read(),b'{"frames":12}')
                for name in ('compare-scroll.html','native-webgl-performance.html','gpu-kernel-reset.html','gpu-frame-integrity.html','capture-camera.html','capture-av.html'):
                    with opener.open(endpoint+'/'+name+'?native=1',timeout=2) as response:
                        self.assertEqual(response.read(),('owned '+name).encode())
                for cookie,expected in (('pen_third_party_probe=fixture',b'{"sent":true,"blockedSent":false}'),
                    ('pen_third_party_probe=blocked',b'{"sent":false,"blockedSent":true}'),
                    ('pen_third_party_probe=other',b'{"sent":false,"blockedSent":false}'),
                    ('x=pen_third_party_probe=fixture',b'{"sent":false,"blockedSent":false}')):
                    request=urllib.request.Request(endpoint+'/privacy-cookie',headers={'Cookie':cookie})
                    with opener.open(request,timeout=2) as response:self.assertEqual(response.read(),expected)
                for marker in ('base','named','guest','blocked'):
                    request=urllib.request.Request(endpoint+'/privacy-first-party-cookie?set='+marker,
                        headers={'Cookie':'pen_profile_probe='+marker+'; pen_server_probe='+marker,
                                 'Authorization':'Bearer must-not-reflect'})
                    with opener.open(request,timeout=2) as response:
                        self.assertEqual(json.load(response),dict(profile=marker,server=marker,set=marker))
                        self.assertEqual(response.headers['Set-Cookie'],
                            'pen_server_probe='+marker+'; Path=/; Max-Age=86400; SameSite=Lax; HttpOnly')
                        self.assertEqual(response.headers['Cache-Control'],'no-store')
                        self.assertIsNone(response.headers.get('Access-Control-Allow-Origin'))
                for cookie in ('must-not-reflect=secret','pen_profile_probe=baseSuffix','x=pen_server_probe=base'):
                    request=urllib.request.Request(endpoint+'/privacy-first-party-cookie',headers={'Cookie':cookie})
                    with opener.open(request,timeout=2) as response:
                        self.assertEqual(json.load(response),dict(profile=None,server=None,set=None))
                        self.assertIsNone(response.headers.get('Set-Cookie'))
                for suffix,cookie,method,code in (
                        ('?set=unknown','', 'GET',400),('?set=base&set=named','', 'GET',400),
                        ('?set=base%0d%0aInjected=yes','', 'GET',400),('?', '', 'GET',400),
                        ('','pen_profile_probe=base; pen_profile_probe=named','GET',400),
                        ('','pen_server_probe=guest; pen_server_probe=blocked','GET',400),
                        ('?set=base','','HEAD',405),('?set=base','','POST',405)):
                    with self.subTest(suffix=suffix),self.assertRaises(urllib.error.HTTPError) as caught:
                        opener.open(urllib.request.Request(endpoint+'/privacy-first-party-cookie'+suffix,
                            headers={'Cookie':cookie},method=method),timeout=2)
                    self.assertEqual(caught.exception.code,code)
                    self.assertIsNone(caught.exception.headers.get('Set-Cookie'));caught.exception.close()
                with opener.open(urllib.request.Request(endpoint+'/privacy-first-party-cookie',method='HEAD'),timeout=2) as response:
                    self.assertEqual(response.read(),b'');self.assertIsNone(response.headers.get('Set-Cookie'))
                for path in ('/','/private.txt','/privacy-sw.js','/%64ata-seat.html','/../private.txt','/_rtc/'+'a'*32+'/offer'):
                    for method in ('GET','HEAD'):
                        with self.assertRaises(urllib.error.HTTPError) as caught:
                            opener.open(urllib.request.Request(endpoint+path,method=method),timeout=2)
                        self.assertEqual(caught.exception.code,404);caught.exception.close()
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    opener.open(urllib.request.Request(endpoint+'/data-seat.html',method='POST'),timeout=2)
                self.assertEqual(caught.exception.code,405);caught.exception.close()
                (root/'privacy-sw.js').unlink();(root/'privacy-sw.js').write_text('// owned worker')
                with opener.open(endpoint+'/privacy-sw.js',timeout=2) as response:
                    self.assertEqual(response.headers['Content-Type'],'application/javascript')
                    self.assertEqual(response.read(),b'// owned worker')
                pending=socket.create_connection(('127.0.0.1',int(ready[2])),timeout=2)
                time.sleep(.05)  # Stop while a client has sent no request bytes.
            finally:
                child.terminate();_,error=child.communicate(timeout=5)
                if pending:pending.close()
            self.assertEqual(child.returncode,0,error)
            self.assertFalse((root/'http-owner').exists())
            with self.assertRaises(urllib.error.URLError):opener.open(endpoint+'/data-seat.html',timeout=2)

    def test_explicit_rtc_transport_is_bounded_nonce_scoped_memory_only_and_freed(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);binary=root/'privacy-http';session='a'*32
            subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-O1',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',
                str(Path(__file__).with_name('privacy_http.c')),'-o',str(binary)],check=True)
            for token in ('bad','A'*32,'a'*33):
                done=subprocess.run([str(binary),str(root),'0','--rtc-session',token],capture_output=True,timeout=3)
                self.assertEqual(done.returncode,2);self.assertFalse((root/'http-owner').exists())
            for lifetime in ('600','601','3600','-1'):
                done=subprocess.run([str(binary),str(root),'0','--rtc-session',session,lifetime],capture_output=True,timeout=3)
                self.assertEqual(done.returncode,2)
            child=subprocess.Popen([str(binary),str(root),'0','--rtc-session',session,'1800'],stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,text=True,env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
            try:
                self.assertTrue(select.select([child.stdout],[],[],5)[0]);ready=child.stdout.readline().split()
                endpoint='http://127.0.0.1:'+ready[2];base=endpoint+'/_rtc/'+session+'/'
                opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
                def request(name,body=None,headers=None,method=None):
                    args={} if body is None else {'data':body,'headers':{'Content-Type':'application/json',**(headers or {})}}
                    with opener.open(urllib.request.Request(base+name,method=method,**args),timeout=3) as response:
                        self.assertIsNone(response.headers.get('Access-Control-Allow-Origin'))
                        return json.load(response)
                self.assertEqual(request('offer'),dict(ready=False,value=None))
                value=dict(type='offer',sdp='v=0\r\n');encoded=json.dumps(value).encode()
                self.assertEqual(request('offer',encoded),dict(accepted=True))
                self.assertEqual(request('offer'),dict(ready=True,value=value))
                self.assertEqual(request('offer',encoded),dict(accepted=True))
                for name in ('answer','sender','sender_ice','receiver_ice'):
                    content=[] if name.endswith('_ice') else dict(role='sender',mode='webrtc')
                    self.assertEqual(request(name,json.dumps(content).encode()),dict(accepted=True))
                    self.assertEqual(request(name),dict(ready=True,value=content))
                for content in (dict(role='sender',padding='x'*80000),dict(role='sender',padding='short')):
                    request('sender',json.dumps(content).encode())
                    self.assertEqual(request('sender')['value'],content)
                for name,body,headers,code in (('offer',b'{}',{},409),('unknown',b'{}',{},404),
                    ('sender',b'{}',{'Origin':'https://foreign.invalid'},403),
                    ('sender',b'{}',{'Content-Type':'text/plain'},400),
                    ('sender',b'\0',{},400),('sender',b'x'*98305,{},400)):
                    with self.subTest(name=name,code=code),self.assertRaises(urllib.error.HTTPError) as failure:
                        request(name,body,headers)
                    self.assertEqual(failure.exception.code,code);failure.exception.close()
                for path in ('/_rtc/'+'b'*32+'/offer','/_rtc/'+session+'/offer/extra'):
                    with self.assertRaises(urllib.error.HTTPError) as failure:opener.open(endpoint+path,timeout=2)
                    self.assertEqual(failure.exception.code,404);failure.exception.close()
                with self.assertRaises(urllib.error.HTTPError) as failure:request('sender',method='OPTIONS')
                self.assertEqual(failure.exception.code,405);failure.exception.close()
                for extra in ('Content-Length: 2\r\nContent-Length: 2',
                        'Content-Length: 2\r\nTransfer-Encoding: chunked'):
                    with socket.create_connection(('127.0.0.1',int(ready[2])),timeout=2) as connection:
                        connection.sendall(('POST /_rtc/'+session+'/sender HTTP/1.1\r\nHost: 127.0.0.1:'+ready[2]+
                            '\r\nContent-Type: application/json\r\n'+extra+'\r\n\r\n{}').encode())
                        self.assertTrue(connection.recv(512).startswith(b'HTTP/1.1 400'))
                self.assertEqual({path.name for path in root.iterdir()},{'privacy-http','http-owner'})
            finally:
                child.terminate();_,error=child.communicate(timeout=5)
            self.assertEqual(child.returncode,0,error);self.assertFalse((root/'http-owner').exists())


if __name__=='__main__':unittest.main()
