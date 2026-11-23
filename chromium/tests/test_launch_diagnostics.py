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
            'int main(int n,char** a){return n==6?launch::run(a[1],a[2],a[3],a[4],a[5]):2;}\n')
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

    def test_real_minute(self):
        self.epoch = 'beta-' + self.epoch
        self.private(self.consent, self.epoch)
        self.private(self.assets/'browser-log-upload.json', json.dumps(
            dict(endpoint='https://cdn.ls-jl.cn/api/logs', token='test-only'*5,
                 startup_policy='beta-auto-v1')))
        host, code = self.launch()
        self.wait(lambda: len(self.rows)==1)
        session = uuid.uuid4().hex
        self.private(self.work/'browser-session', session)
        self.private(self.work/'gpu-profile', 'cpu-fallback')
        self.private(self.work/'chromium.log',
                     'Pen GPU unavailable: reason=heap-unmeasured-board\n'
                     'private marker https://example.invalid/page\n')
        host.send(struct.pack('=Q', time.monotonic_ns()))
        host.send(struct.pack('=Q', time.monotonic_ns()))
        self.assertEqual(self.proc.wait(timeout=70), 0)
        self.assertEqual([p['segment'] for _, p, _, _ in self.rows], list(range(6)))
        self.assertEqual(len({p['event_id'] for _, p, _, _ in self.rows}), 6)
        for t, p, body, headers in self.rows:
            self.assertEqual(p['feedback_code'], code)
            if p['segment']:
                self.assertAlmostEqual(p['elapsed_ms']/1000, (0,5,15,30,60)[p['segment']-1], delta=1.5)
                self.assertTrue(p['samples'])
                self.assertTrue(all(isinstance(s['memory_kib'], dict) for s in p['samples']))
            self.assertEqual(headers['Content-Type'], 'application/gzip')
            for field in [b'Cookie', b'test-only', b'https://', b'touch_x', b'serial_number',session.encode()]:
                self.assertNotIn(field, body)
        summary = self.rows[0][1]
        self.assertGreater(summary['page_size'],0)
        self.assertIn('libc',summary)
        self.assertTrue(any(s.get('outcome',{}).get('gpu_failure')=='heap-unmeasured-board'
                            for _,p,_,_ in self.rows for s in p.get('samples',[])))
        self.assertFalse(list(self.diag.glob('launch-????????????????????????????????')))
        self.assertFalse((self.work/'launch-input.v1').exists())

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
