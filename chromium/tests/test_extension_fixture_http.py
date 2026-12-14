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
"""Real host-loopback HTTP tests; never ADB, a browser, or hardware acceptance."""
import hashlib
import http.client
from pathlib import Path
import select
import shutil
import socket
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import Mock

import extension_fixture_bridge as bridge
import extension_runtime_trial as oracle


class NativeHTTPTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix='extension-http-host-tests-')
        cls.binary = Path(cls.temporary.name) / 'fixture'
        subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror',
            str(bridge.SOURCE), '-o', str(cls.binary)], check=True, timeout=30)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(dir=self.temporary.name)
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        (self.root / 'bridge').mkdir()
        shutil.copytree(oracle.FIXTURES / 'site', self.root / 'fixtures/site')
        self.device = Mock(remote=str(self.root))
        self.device.owned_root.return_value = 'true'
        self.device.adb.side_effect = lambda command, source, target: shutil.copytree(source, target)
        self.ledger = bridge.DeviceLedger(self.device)
        self.nonce = self.ledger.issue('persistent', None, 'test-marker', 1)
        self.phase = self.root / 'bridge' / self.nonce
        self.origin = 'chrome-extension://' + self.ledger.extension_id
        with socket.socket() as available:
            available.bind(('127.0.0.1', 0))
            self.port = available.getsockname()[1]
        self.process = subprocess.Popen([str(self.binary), str(self.root), str(self.port),
            self.ledger.extension_id, '30'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.addCleanup(self.close_process)
        self.assertTrue(select.select([self.process.stdout], [], [], 3)[0], 'No native readiness')
        self.assertEqual(f'READY {self.process.pid} {self.port}', self.process.stdout.readline().strip())

    def close_process(self):
        if self.process.poll() is None:
            self.process.terminate()
        self.process.communicate(timeout=5)

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=3)
        self.addCleanup(connection.close)
        connection.request(method, path, body=body, headers=headers or {})
        reply = connection.getresponse()
        return reply.status, reply.read()

    def raw(self, headers, body=b''):
        with socket.create_connection(('127.0.0.1', self.port), timeout=4) as client:
            client.sendall(headers.encode() + body)
            client.shutdown(socket.SHUT_WR)
            response = b''
            while True:
                data = client.recv(16384)
                if not data:
                    break
                response += data
        return int(response.split(b' ', 2)[1])

    def release(self):
        self.ledger.release(self.nonce)
        (self.phase / 'release').write_text('1')

    def payload(self):
        phase = self.ledger.phases[self.nonce]
        boot = '12345678-1234-1234-1234-123456789abc'
        digest = hashlib.sha256(oracle.compact([self.nonce, phase['challenge'], None,
            'test-marker', 1, boot]).encode()).hexdigest()
        return dict(nonce=self.nonce, run=self.ledger.run, extension_id=self.ledger.extension_id,
            previous=None, value='test-marker', count=1, boot_id=boot, digest=digest)

    def fetch_challenge(self):
        return self.request('POST', oracle.PREFIX + 'challenge/' + self.nonce, body='',
                            headers={'Origin': self.origin, 'Content-Type': 'text/plain'})

    def receipts(self):
        return {name: (self.phase / (name + '.receipt')).read_text()
            for name in ('page', 'challenge', 'proof') if (self.phase / (name + '.receipt')).exists()}

    def test_actual_parser_roundtrip_and_real_host_ledger(self):
        target = self.ledger.targets[self.nonce]
        self.assertEqual((200, (oracle.FIXTURES / 'site/page.html').read_bytes()), self.request('GET', target))
        self.assertEqual((200, (oracle.FIXTURES / 'site/page.js').read_bytes()),
                         self.request('GET', oracle.PREFIX + 'page.js'))
        self.release()
        self.assertEqual((200, (self.phase / 'challenge.json').read_bytes()), self.fetch_challenge())
        payload = oracle.compact(self.payload())
        headers = {'Origin': self.origin, 'Content-Type': 'application/json'}
        url = oracle.PREFIX + 'proof/' + self.nonce
        self.assertEqual(200, self.request('POST', url, payload, headers)[0])
        self.assertEqual(409, self.request('POST', url, payload, headers)[0])
        receipts = self.receipts()
        self.assertEqual('POST\n' + oracle.PREFIX + 'challenge/' + self.nonce + '\n' + self.origin + '\n',
                         receipts['challenge'])
        self.ledger.import_receipts(self.nonce, receipts)
        observed = oracle.Ledger.observation(self.ledger, self.nonce)
        self.assertEqual(self.origin, observed['proof']['observed_origin'])
        self.assertEqual(1, observed['page_requests'])
        self.assertEqual(self.payload()['digest'], observed['proof']['digest'])
        for name in receipts:
            self.assertEqual(0o600, stat.S_IMODE((self.phase / (name + '.receipt')).stat().st_mode))
        framed = ''.join(name + '\n' + str(len(value.encode())) + '\n' + value + '\n'
                         for name, value in receipts.items()) + 'END'
        self.assertEqual(receipts, bridge.decode_receipts(framed))

    def test_http_200_alone_never_passes_invalid_digest(self):
        self.release()
        self.assertEqual(200, self.fetch_challenge()[0])
        payload = dict(self.payload(), digest='0' * 64)
        self.assertEqual(200, self.request('POST', oracle.PREFIX + 'proof/' + self.nonce,
            oracle.compact(payload), {'Origin': self.origin, 'Content-Type': 'application/json'})[0])
        with self.assertRaisesRegex(ValueError, 'host Ledger'):
            self.ledger.import_receipts(self.nonce, self.receipts())
        self.assertIsNone(self.ledger.phases[self.nonce]['proof'])

    def test_release_and_origin_negatives(self):
        self.assertEqual(425, self.fetch_challenge()[0])
        self.assertFalse((self.phase / 'challenge.receipt').exists())
        self.release()
        for origin in (None, 'null', 'http://127.0.0.1:' + str(self.port), 'chrome-extension://' + 'a' * 32):
            headers = {'Content-Type': 'text/plain'}
            if origin is not None:
                headers['Origin'] = origin
            self.assertEqual(403, self.request('POST', oracle.PREFIX + 'challenge/' + self.nonce,
                body='', headers=headers)[0])
        self.assertFalse((self.phase / 'challenge.receipt').exists())

    def test_get_challenge_is_rejected_even_with_exact_origin_and_release(self):
        url = oracle.PREFIX + 'challenge/' + self.nonce
        for released in (False, True):
            if released:
                self.release()
            for headers in ({}, {'Origin': self.origin}):
                self.assertEqual(405, self.request('GET', url, headers=headers)[0])
                self.assertFalse((self.phase / 'challenge.receipt').exists())

    def test_post_challenge_requires_empty_body_unique_headers_and_plain_text(self):
        self.release()
        start = f'POST {oracle.PREFIX}challenge/{self.nonce} HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\n'
        origin = 'Origin: ' + self.origin + '\r\n'
        for headers, body in (
            (origin + 'Content-Type: text/plain\r\nContent-Length: 1\r\n\r\n', b'x'),
            (origin + 'Content-Type: text/plain\r\nContent-Length: 2\r\n\r\n', b'{}'),
            (origin + 'Content-Type: application/json\r\nContent-Length: 0\r\n\r\n', b''),
            (origin + 'Content-Length: 0\r\n\r\n', b''),
            (origin + 'Content-Type: text/plain\r\n\r\n', b''),
            (origin + 'Content-Type: text/plain\r\nContent-Length: 0\r\nContent-Length: 0\r\n\r\n', b''),
            (origin + origin + 'Content-Type: text/plain\r\nContent-Length: 0\r\n\r\n', b''),
            (origin + 'Origin: http://evil.invalid\r\nContent-Type: text/plain\r\nContent-Length: 0\r\n\r\n', b''),
            (origin + 'Content-Type: text/plain\r\nContent-Type: text/plain\r\nContent-Length: 0\r\n\r\n', b''),
            (origin + 'Content-Type: text/plain\r\nContent-Length: 0\r\nTransfer-Encoding: chunked\r\n\r\n', b''),
        ):
            with self.subTest(headers=headers):
                self.assertEqual(400, self.raw(start + headers, body))
                self.assertFalse((self.phase / 'challenge.receipt').exists())
        self.assertEqual(200, self.fetch_challenge()[0])

    def test_old_get_receipt_cannot_satisfy_native_challenge_gate(self):
        self.release()
        self.assertEqual(200, self.fetch_challenge()[0])
        receipts = self.receipts()
        receipts['challenge'] = receipts['challenge'].replace('POST\n', 'GET\n', 1)
        with self.assertRaisesRegex(ValueError, 'origin/route'):
            self.ledger.import_receipts(self.nonce, receipts)
        self.assertFalse(self.ledger.phases[self.nonce]['challenge_served'])

    def test_exact_allowlist_and_page_query(self):
        for path in ('/etc/passwd', '/bridge/' + self.nonce + '/challenge.json',
                     oracle.PREFIX + 'page/' + self.nonce + '?wrong=1',
                     oracle.PREFIX + 'page/../' + self.nonce, oracle.PREFIX + 'page.js?x=1'):
            self.assertEqual(404, self.request('GET', path)[0])
        self.assertFalse((self.phase / 'page.receipt').exists())

    def test_request_smuggling_and_bounded_body_negatives(self):
        self.release()
        self.assertEqual(200, self.fetch_challenge()[0])
        start = f'POST {oracle.PREFIX}proof/{self.nonce} HTTP/1.1\r\nHost: 127.0.0.1:{self.port}\r\n'
        base = start + 'Origin: ' + self.origin + '\r\nContent-Type: application/json\r\n'
        for suffix, body in (
            ('Content-Length: 2\r\nContent-Length: 2\r\n\r\n', b'{}'),
            ('Content-Length: 2\r\nTransfer-Encoding: chunked\r\n\r\n', b'{}'),
            ('Content-Length: 8193\r\n\r\n', b''),
            ('Content-Length: 0\r\n\r\n', b''),
            ('Content-Length: 4\r\n\r\n', b'{}'),
            ('Content-Length: 2\r\nOrigin: ' + self.origin + '\r\n\r\n', b'{}'),
            ('Content-Length: 2\r\nHost: evil\r\n\r\n', b'{}'),
            ('\r\n', b'{}')):
            with self.subTest(suffix=suffix):
                self.assertEqual(400, self.raw(base + suffix, body))
        self.assertFalse((self.phase / 'proof.receipt').exists())

    def test_forged_receipt_origin_and_framing_rejected(self):
        self.release()
        self.fetch_challenge()
        receipts = self.receipts()
        receipts['challenge'] = receipts['challenge'].replace(self.origin, 'http://evil')
        with self.assertRaisesRegex(ValueError, 'origin/route'):
            self.ledger.import_receipts(self.nonce, receipts)
        for bad in ('proof\n99999\nx\nEND', 'proof\n2\nx\nEND', 'page\n1\nx\npage\n1\nx\nEND'):
            with self.assertRaises(ValueError):
                bridge.decode_receipts(bad)


if __name__ == '__main__':
    unittest.main()
