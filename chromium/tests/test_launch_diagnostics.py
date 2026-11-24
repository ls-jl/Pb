"""Run the production host worker on a socketpair against local TLS only."""
import gzip
import http.server
import json
import os
from pathlib import Path
import socket
import sqlite3
import ssl
import struct
import subprocess
import tempfile
import threading
import time
import unittest
import uuid

ROOT = Path(__file__).resolve().parents[2]


class WorkerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        root = Path(cls.tmp.name)
        cls.worker = root / 'worker'
        (root / 'main.cc').write_text(
            '#define PEN_LAUNCH_TEST\n#include "pen-launch-diag.cc"\n'
            'int outcome(char** a){puts(launch::gpuOwnerReason(a[2],a[3],1).c_str());return 0;}\n'
            'int trace(char** a){pen_gpu_trace t{};pen_gpu_trace_open(&t,a[2],a[3],1,PEN_GPU_SUPERVISOR);'
            'if(!t.meter)return 1;t.record.requested=PEN_GPU_MODE_AUTO;t.record.result=PEN_GPU_ACTIVE;'
            'pen_gpu_trace_event(&t,PEN_GPU_PROFILE,PEN_GPU_OK,0,0);'
            'pen_gpu_trace_event(&t,PEN_GPU_FIRST_FRAME,PEN_GPU_TIMEOUT,0,0);'
            'pen_gpu_trace_event(&t,PEN_GPU_RETRY_CPU,PEN_GPU_OK,PEN_GPU_EXIT,91);'
            'pen_gpu_trace_close(&t);return 0;}\n'
            'int main(int n,char** a){if(n==4 && !strcmp(a[1],"--outcome"))return outcome(a);'
            'if(n==4 && !strcmp(a[1],"--trace"))return trace(a);'
            'if(n==4 && !strcmp(a[1],"--audio")){puts(launch::audioInterfaces(0,a[2],a[3]).c_str());return 0;}'
            'return n==6?launch::run(a[1],a[2],a[3],a[4],a[5]):2;}\n')
        subprocess.run(['c++', '-std=c++17', '-g', '-fsanitize=address,undefined', '-no-pie',
                        '-Wno-deprecated-declarations', '-I'+str(ROOT/'chromium/runtime'),
                        str(root/'main.cc'), '-pthread', '-ldl', '-lz', '-lsqlite3',
                        '-o', str(cls.worker)], check=True)
        cls.ca = root/'cert.pem'
        key = root/'key.pem'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes',
                        '-subj', '/CN=localhost', '-addext', 'subjectAltName=IP:127.0.0.1',
                        '-days', '1', '-keyout', key, '-out', cls.ca], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)/'work'
        self.diag = self.work/'diagnostics'
        self.diag.mkdir(parents=True, mode=0o700)
        self.work.chmod(0o700)
        self.assets = Path(tmp.name)/'assets'
        cert = self.assets/'browser-runtime/etc/ssl/certs/ca-certificates.crt'
        cert.parent.mkdir(parents=True)
        cert.write_bytes(self.ca.read_bytes())
        self.epoch = uuid.uuid4().hex
        self.consent = self.diag/'launch-consent'
        self.private(self.consent, self.epoch)
        self.private(self.assets/'browser-log-upload.json', json.dumps(
            dict(endpoint='https://cdn.ls-jl.cn/api/logs', token='test-only'*5)))
        self.rows = []
        self.response = (201, b'{"ok":true}', {})
        case = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                data = gzip.decompress(self.rfile.read(int(self.headers['Content-Length'])))
                case.rows.append((time.monotonic(), json.loads(data), data, dict(self.headers)))
                status, body, headers = case.response
                self.send_response(status)
                self.send_header('Content-Length', str(len(body)))
                for k, v in headers.items():
                    self.send_header(k, v)
                self.end_headers()
                self.wfile.write(body)

        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.load_cert_chain(self.ca, Path(self.tmp.name)/'key.pem')
        self.server.socket = tls.wrap_socket(self.server.socket, server_side=True)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    @staticmethod
    def private(path, value):
        path.write_text(value)
        path.chmod(0o600)

    def launch(self):
        host, child = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        code = uuid.uuid4().hex
        self.proc = subprocess.Popen([self.worker, self.work, self.assets, code, self.epoch,
                                     f'https://127.0.0.1:{self.server.server_port}/api/logs'],
                                    stdin=child)
        child.close()
        self.addCleanup(self.proc.wait, 8)
        self.addCleanup(host.close)
        return host, code

    def wait(self, predicate, seconds=8):
        deadline = time.monotonic()+seconds
        while not predicate() and time.monotonic()<deadline:
            time.sleep(.04)
        self.assertTrue(predicate())

    def test_gpu_probe_reason_survives_log_noise_and_is_bound_to_the_session(self):
        session=uuid.uuid4().hex
        journal=self.work/'gpu-owner-state'
        self.private(self.work/'gpu-profile','cpu-fallback')
        self.private(self.work/'chromium.log','unrelated renderer output\n'*4096)
        def outcome():
            return subprocess.check_output([self.worker,'--outcome',self.work,session],
                                           text=True,timeout=5).strip() or None
        for owner,reason,expected in ((session,'probe-gbm-device','probe-gbm-device'),
                                      (session,'probe-dmabuf-scanout','probe-dmabuf-scanout'),
                                      ('0'*32,'probe-gbm-device',None),
                                      (session,'/private/path',None)):
            with self.subTest(reason=reason,expected=expected):
                self.private(journal,f'[owner]\nsession={owner}\ngeneration=1\nreason={reason}\n')
                self.assertEqual(outcome(),expected)
        self.private(journal,f'session={session}\ngeneration=1\nreason=probe-gbm-device\nreason=probe-egl-config\n')
        self.assertIsNone(outcome())
        self.private(journal,f'session={session}\ngeneration=2\nreason=probe-gbm-device\n')
        self.assertIsNone(outcome())

    def begin_beta(self):
        self.epoch = 'beta-' + self.epoch
        self.private(self.consent, self.epoch)
        self.private(self.assets/'browser-log-upload.json', json.dumps(
            dict(endpoint='https://cdn.ls-jl.cn/api/logs', token='test-only'*5,
                 startup_policy='beta-auto-v1')))
        self.private(self.assets/'browser-app.json', '{"version":"1.0.12"}')
        self.private(self.assets/'browser-launch-contract.json', json.dumps(dict(runtime_manifest_sha256='a'*64)))
        host, code = self.launch()
        self.wait(lambda: (self.work/'launch-input.v1').exists())
        return host,code

    def test_real_minute(self):
        host,code=self.begin_beta()
        session = uuid.uuid4().hex
        self.private(self.work/'browser-session', session)
        self.private(self.work/'gpu-profile', 'cpu-fallback')
        host.send(struct.pack('=Q', time.monotonic_ns()))
        self.wait(lambda: len(self.rows)>=1)
        self.private(self.work/'chromium.log',
                     '[1:1:ERROR:alsa_output.cc:301] Failure preparing stream (private pcm https://example.invalid)\n')
        subprocess.run([self.worker,'--trace',self.work,session],check=True,timeout=5)
        self.wait(lambda: any(p['report']=='gpu-startup' for _,p,_,_ in self.rows))
        first=next(p for _,p,_,_ in self.rows if p['report']=='gpu-startup')
        self.assertLess(first['elapsed_ms'],10000)
        self.assertIn('timeout',[e['result'] for r in first['gpu_trace'] for e in r['events']])
        self.assertFalse(first['first_frame'])
        self.wait(lambda: len(self.rows)==4,seconds=67)
        self.assertEqual(self.proc.wait(timeout=5),0)
        host.close()
        self.assertEqual([p['segment'] for _, p, _, _ in self.rows], list(range(4)))
        self.assertEqual(len({p['event_id'] for _, p, _, _ in self.rows}), 4)
        for t, p, body, headers in self.rows:
            self.assertEqual(p['feedback_code'], code)
            self.assertEqual((p['app_version'],p['diagnostic_schema'],p['build']),('1.0.12',2,'a'*16))
            self.assertIn('observed_board',p)
            self.assertEqual(headers['Content-Type'], 'application/gzip')
            for field in [b'Cookie', b'test-only', b'https://', b'touch_x', b'serial_number',session.encode()]:
                self.assertNotIn(field, body)
        summary = self.rows[0][1]
        self.assertGreater(summary['page_size'],0)
        self.assertIn('libc',summary)
        audio=self.rows[2][1]['audio']
        self.assertIn('playback-prepare-failed',audio['observed'])
        self.assertFalse(audio['microphone_tested'])
        self.assertEqual(set(self.rows[3][1]['input']),
                         {'seat_ready','disconnect','raw_down','weston_down','weston_cancel','first_blocked_down'})
        self.assertFalse(list(self.diag.glob('launch-????????????????????????????????')))
        self.assertFalse((self.work/'launch-input.v1').exists())

    def test_beta_priority_and_missing_startup_segment_status(self):
        host,code=self.begin_beta()
        self.response=(429,b'{}',{'Retry-After':'90'})
        host.send(struct.pack('=Q',time.monotonic_ns()))
        self.wait(lambda: len(self.rows)==1)
        # A busy/broken storage transaction for seq 1 must not make it count as
        # queued when independently persisted audio and touch segments succeed.
        path=self.diag/('launch-'+code)
        with sqlite3.connect(path) as db:
            db.execute("create trigger fail_gpu before insert on segments when new.seq=1 "
                       "begin select raise(abort,'injected storage failure'); end")
        host.close()
        self.assertEqual(self.proc.wait(5),0)

        status=(self.diag/'launch-status').read_text().split(':')
        self.assertEqual(status[1:],['4','3','0','storage'])
        with sqlite3.connect(path) as db:
            self.assertEqual([r[0] for r in db.execute('select seq from segments order by seq')],[0,2,3])
            db.execute("drop trigger fail_gpu")
            db.execute("update segments set retry=0")
            db.execute('insert into segments values(1,?,?,strftime("%s","now"),0,0)',
                       (self.epoch,'{"report":"gpu-startup","event_id":"old-gpu"}'))
        rate=self.diag/'launch-rate.sqlite'
        # Retry gating remains tested separately. A fresh host opens the same
        # spool (including the low-priority rows) and prefers the GPU packet.
        rate.unlink(missing_ok=True)
        self.response=(201,b'{"ok":true}',{})
        self.rows.clear()
        next_host,_=self.launch()
        self.wait(lambda: len(self.rows)>=1)
        self.assertEqual(self.rows[0][1]['event_id'],'old-gpu')
        next_host.close()
        self.assertEqual(self.proc.wait(5),0)

    def test_audio_hardware_inventory_never_copies_names_or_pcm_owner(self):
        proc=self.work/'asound'
        status=proc/'card1/pcm0c/sub0/status'
        status.parent.mkdir(parents=True)
        (proc/'pcm').write_text("01-00: secret device PDM : private label : capture 1\n"
                                "00-00: private playback I2S : playback 2\n")
        status.write_text("state: RUNNING\nowner_pid: 123456789\n")
        raw=subprocess.check_output([self.worker,'--audio',proc,self.work/'no-dev'],text=True,timeout=5)
        audio=json.loads(raw)
        self.assertNotIn('private',raw)
        self.assertNotIn('123456789',raw)
        pdm=audio['alsa_cards'][0]
        self.assertEqual(pdm['interface'],'pdm')
        self.assertEqual(pdm['capture'],dict(substreams=1,node=False,system_sub0_state='RUNNING'))
        self.assertFalse(audio['microphone_tested'])

    def test_guest_and_unknown_consent(self):
        self.consent.unlink()
        host, _ = self.launch()
        self.assertNotEqual(self.proc.wait(5), 0)
        host.close()
        self.private(self.consent, self.epoch)
        (self.work/'chromium').mkdir()
        with sqlite3.connect(self.work/'chromium/browser.sqlite3') as db:
            db.executescript("pragma user_version=1; create table meta(key,value);"
                             "insert into meta values('session_profile_mode','guest');")
        self.launch()
        self.assertNotEqual(self.proc.wait(5), 0)
        self.assertEqual(self.rows, [])

    def test_limited_and_early_exit(self):
        self.response = (429, b'{}', {'Retry-After':'90'})
        host, code = self.launch()
        self.wait(lambda: len(self.rows)==1)
        host.send(struct.pack('=Q', time.monotonic_ns()))
        time.sleep(1.2)
        host.close()
        self.assertEqual(self.proc.wait(5), 0)
        with sqlite3.connect(self.diag/('launch-'+code)) as db:
            rows = list(db.execute('select seq,body,retry from segments order by seq'))
        self.assertEqual([r[0] for r in rows], [0,1,2])
        self.assertEqual(json.loads(rows[0][1])['event_id'], self.rows[0][1]['event_id'])
        self.assertTrue(json.loads(rows[-1][1])['early_exit'])
        self.assertGreater(rows[0][2], time.time()+80)
        self.assertEqual(len(self.rows), 1)

    def test_revoke(self):
        host, _ = self.launch()
        self.wait(lambda: len(self.rows)==1)
        self.private(self.consent, 'off')
        host.send(struct.pack('=Q', time.monotonic_ns()))
        self.assertEqual(self.proc.wait(5), 0)
        self.assertEqual(len(self.rows), 1)

    def test_beta_epoch_cannot_enable_upload_in_non_beta_package(self):
        self.epoch = 'beta-' + self.epoch
        self.private(self.consent, self.epoch)
        self.launch()
        self.assertNotEqual(self.proc.wait(5), 0)
        self.assertEqual(self.rows, [])


if __name__ == '__main__':
    unittest.main()
