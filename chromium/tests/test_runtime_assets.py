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
"""Offline policy fixtures and host checks against already provisioned downloads."""
import copy
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
import os
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import emoji_font
import runtime_assets as assets
from sdk_config import SDKConfig

PROJECT = assets.PROJECT
CA = PROJECT / assets.SOURCES[assets.CA]
NOTICES = PROJECT / assets.LICENSES


def fixture(engine='pen_browser'):
    descriptor = assets.collect(engine)
    return dict(engine=engine, runtime_assets=descriptor, helper_inputs=dict(descriptor['inputs']),
                launcher_inputs=dict(descriptor['inputs'], runtime_assets=copy.deepcopy(descriptor)),
                files=[dict(path=name, **pin) for name, pin in descriptor['payload'].items()])


def trust():
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_verify_locations(cafile=CA)
    return context


class PolicyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_cache_is_explicit_bounded_and_offline(self):
        config = SDKConfig(environ={'CHROMIUM_WORK_ROOT': str(self.root / 'work'),
                                    'CHROMIUM_DOWNLOADS_ROOT': str(self.root / 'downloads')})
        cache = self.root / 'downloads' / assets.CACHE
        self.assertEqual(assets.font_path(config), cache)
        with patch('urllib.request.urlopen', return_value=io.BytesIO(b'wrong font')) as request:
            with self.assertRaisesRegex(FileNotFoundError, 'fetch'):
                assets.read_font(config)
            request.assert_not_called()
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                assets.fetch(config)
            self.assertFalse(cache.exists())
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_bytes(b'keep')
            with self.assertRaisesRegex(ValueError, 'SHA256'):
                assets.fetch(config)
            request.assert_called_once()
            self.assertEqual(cache.read_bytes(), b'keep')
            cache.unlink()
            cache.symlink_to(CA)
            with self.assertRaisesRegex(ValueError, 'Linked'):
                assets.read_font(config)

    def test_baseline_filter_and_resource_headers(self):
        baseline = self.root / 'baseline'
        for name in ('fonts', 'lib', 'etc/ssl', 'share/other', 'licenses'):
            (baseline / name).mkdir(parents=True)
        for name, data in {'fonts/old.otf': b'bad', 'lib/moved.TTC': b'bad',
                           'share/other/hidden': b'OTTO', 'etc/ssl/extra': b'root',
                           'licenses/HarmonyOS.data': b'bad', 'share/t': b'\0\1\0\0'}.items():
            (baseline / name).write_bytes(data)
        resources = {'lib/test.so': b'\x7fELF', 'share/icudtl.dat': bytes.fromhex('9000da2714000000'),
                     'share/pen_browser.pak': bytes.fromhex('0500000001000000'),
                     'share/snapshot_blob.bin': bytes.fromhex('0100000001000000')}
        for name, data in resources.items():
            (baseline / name).write_bytes(data)
        stage = self.root / 'new'
        assets.copy_baseline(baseline, stage)
        self.assertEqual({p.relative_to(stage).as_posix(): p.read_bytes()
                          for p in stage.rglob('*') if p.is_file()}, resources)

    def test_current_bindings_and_exact_inventory(self):
        manifest = fixture()
        pins = assets.verify_manifest(manifest)
        self.assertIn(assets.EMOJI, pins)
        self.assertNotIn(assets.EMOJI, assets.verify_manifest(fixture('content_shell')))
        for section in ('helper_inputs', 'launcher_inputs'):
            for name in manifest['runtime_assets']['inputs']:
                changed = copy.deepcopy(manifest)
                del changed[section][name]
                with self.subTest(section=section, path=name), self.assertRaises(ValueError):
                    assets.verify_manifest(changed)
        for name in pins:
            changed = copy.deepcopy(manifest)
            row = next(row for row in changed['files'] if row['path'] == name)
            row['sha256'] = '0' * 64
            with self.assertRaises(ValueError):
                assets.verify_manifest(changed)
            changed['files'].remove(row)
            with self.assertRaises(ValueError):
                assets.verify_manifest(changed)
        for name in manifest['runtime_assets']['inputs']:
            target = self.root / name
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(PROJECT / name, target)
        assets.verify_manifest(manifest, project=self.root)
        (self.root / assets.LOCK).write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'lock changed'):
            assets.verify_manifest(manifest, project=self.root)

    def test_published_bundle_and_der_delta(self):
        data = CA.read_bytes()
        self.assertEqual((NOTICES / 'cacert-2026-12-03.pem.sha256').read_text(),
                         assets.sha(data) + '  cacert-2026-12-03.pem\n')
        context = trust()
        self.assertEqual(context.cert_store_stats(), dict(x509=113, x509_ca=113, crl=0))
        self.assertEqual(data.count(b'-----BEGIN '), 113)
        current = {assets.sha(cert) for cert in context.get_ca_certs(binary_form=True)}
        diff = json.loads((NOTICES / 'ca-diff.json').read_bytes())
        added, removed = (set(diff[k].values()) for k in ('added', 'removed'))
        self.assertEqual((len(removed), len(added)), (12, 4))
        self.assertTrue(added <= current and removed.isdisjoint(current))
        previous = (current - added) | removed
        for roots, record, count in ((current, 'current', 113), (previous, 'previous_equivalent_der_set', 121)):
            self.assertEqual(len(roots), count)
            digest = hashlib.sha256(bytes.fromhex(''.join(sorted(roots)))).hexdigest()
            self.assertEqual(digest, diff[record]['set_sha256'])

    def test_local_https(self):
        key, cert = self.root / 'key', self.root / 'cert'
        subprocess.run(['openssl', 'req', '-x509', '-newkey', 'rsa:2048', '-nodes', '-days', '1',
                        '-subj', '/CN=localhost', '-addext', 'subjectAltName=DNS:localhost',
                        '-keyout', key, '-out', cert], check=True, capture_output=True)

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response_only(204)
                self.end_headers()

        server = HTTPServer(('127.0.0.1', 0), Handler)
        self.addCleanup(server.server_close)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, key)
        server.socket = context.wrap_socket(server.socket, server_side=True)
        thread = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)

        def request(client, hostname):
            with socket.create_connection(server.server_address, timeout=3) as sock:
                with client.wrap_socket(sock, server_hostname=hostname) as tls:
                    tls.sendall(b'GET / HTTP/1.0\r\n\r\n')
                    return tls.makefile('rb').readline()

        with self.assertRaises(ssl.SSLCertVerificationError):
            request(trust(), 'localhost')
        # The local positive control trusts this one ephemeral cert in memory only.
        control = trust()
        control.load_verify_locations(cafile=cert)
        self.assertIn(b' 204 ', request(control, 'localhost'))
        with self.assertRaisesRegex(ssl.SSLCertVerificationError, 'mismatch'):
            request(control, 'wrong.invalid')
        self.assertEqual(trust().cert_store_stats()['x509_ca'], 113)


class InstalledAssetsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        config = SDKConfig()
        package = config.downloads / emoji_font.PACKAGE
        if not assets.font_path(config).exists() or not package.exists():
            raise unittest.SkipTest('Requires pre-fetched Noto Sans SC and the pinned Debian emoji package')
        cls.font = assets.read_font(config)
        cls.emoji_package = package
        cls.emoji = emoji_font.read_package(package)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.manifest = fixture()
        with patch('urllib.request.urlopen', side_effect=AssertionError('unexpected network')):
            assets.install(self.root, self.manifest['runtime_assets'], self.font, self.emoji)
            assets.verify_runtime(self.root, self.manifest)

    def test_shell_and_browser_fonts(self):
        shell = self.root / 'shell'
        m = fixture('content_shell')
        assets.install(shell, m['runtime_assets'], self.font, None)
        assets.verify_runtime(shell, m)
        self.assertEqual([p.name for p in (shell / 'fonts').iterdir()], ['NotoSansSC-Regular.otf'])
        self.assertEqual({p.name for p in (self.root / 'fonts').iterdir()},
                         {'NotoSansSC-Regular.otf', 'NotoColorEmoji.ttf'})

    def test_picker_sequences_shape_in_pinned_font(self):
        import check_emoji_font
        check_emoji_font.verify(self.emoji_package)

    def test_system_fontconfig(self):
        env = dict(os.environ, FONTCONFIG_FILE=str(self.root / 'fonts.conf'), FONTCONFIG_PATH=str(self.root),
                   HOME=str(self.root), XDG_CACHE_HOME=str(self.root / 'cache'))

        def run(*args):
            return subprocess.check_output(args, env=env, text=True)

        paths = set(run('fc-list', '-f', '%{file}\n').splitlines())
        self.assertEqual(paths, {str(self.root / name) for name in (assets.FONT, assets.EMOJI)})
        for pattern, font in (('sans-serif:lang=zh-cn', assets.FONT), ('sans-serif:charset=4e2d', assets.FONT),
                              ('sans-serif:charset=1f600', assets.EMOJI), ('Noto Color Emoji', assets.EMOJI)):
            self.assertEqual(run('fc-match', '-f', '%{file}', pattern), str(self.root / font))
        ui = ('浏览器字典词典笔记学习中文输入法键盘汉字拼音简体繁體搜索设置历史收藏下载首页书签隐私'
              '网站安全证书用户确认取消返回关闭网址清空警告更新翻译语音你好世界删除检查验证新建标签页'
              '常用导航刷新失败帮助。，！？：；（）【】《》“”‘’—…、￥→←↑↓✓×÷−±●○▲▼▶◀★☆©®™℃€¥'
              'āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜü') + ''.join(map(chr, range(32, 127)))
        characters = set(ui)
        for path in ('chromium/embedder/pen_strings.cc', 'chromium/input-method/resources/pinyin.txt',
                     'chromium/input-method/resources/dictionary.data'):
            characters.update(c for c in (PROJECT / path).read_text(encoding='utf-8') if not c.isascii())
        for font, sample in ((assets.FONT, characters), (assets.EMOJI, '\U0001f600\U0001f44d\U0001f60a')):
            points = set()
            for span in run('fc-query', '-f', '%{charset}', self.root / font).split():
                ends = span.split('-')
                points.update(range(int(ends[0], 16), int(ends[-1], 16) + 1))
            self.assertEqual({c for c in sample if ord(c) not in points}, set(), font)

    def test_unlisted_and_forged_bytes(self):
        for name, data in [('other/extra.WoFf2', b'bad'), ('other/font.data', self.font[:512]),
                           ('lib/unknown', self.emoji[0][:512]), ('etc/ssl/certs/abcd.0', b'bad'),
                           ('other/HarmonyOS_Sans', b'bad'), ('fonts/hidden', b'bad')]:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            with self.subTest(path=name), self.assertRaisesRegex(ValueError, 'Unreviewed'):
                assets.verify_runtime(self.root, self.manifest)
            path.unlink()
        for name in (assets.FONT, assets.EMOJI, assets.CA, 'fonts.conf', 'share/' + assets.LOCK,
                     'share/' + assets.LICENSES + 'NOTICES.txt', assets.EMOJI_NOTICE):
            path = self.root / name
            original = path.read_bytes()
            path.write_bytes(original + b'\n')
            with self.subTest(path=name), self.assertRaisesRegex(ValueError, 'SHA256'):
                assets.verify_runtime(self.root, self.manifest)
            path.write_bytes(original)
        (self.root / assets.CA).unlink()
        (self.root / assets.CA).symlink_to(CA)
        with self.assertRaisesRegex(ValueError, 'Linked'):
            assets.verify_runtime(self.root, self.manifest)

    def test_archive_and_legal_catalog(self):
        from pb_legal import legal_assets, PREFIX, RUNTIME
        payload = self.manifest['runtime_assets']['payload']
        legal = legal_assets(PROJECT, set(payload), lambda p: (self.root / p).read_bytes())
        titles = {item['name'] for item in json.loads(legal[PREFIX + 'index.json'])['entries']}
        self.assertTrue({'runtime-assets/NOTICES.txt', 'runtime-assets/MPL-2.0.txt',
                         'runtime-assets/OFL-1.1.txt', 'NotoColorEmoji.copyright'} <= titles)
        with zipfile.ZipFile(io.BytesIO(), 'w') as archive:
            for name in payload:
                archive.write(self.root / name, RUNTIME + name)
            for name, data in legal.items():
                archive.writestr(name, data)
            assets.verify_archive(archive, self.manifest)
            archive.writestr('assets/elsewhere.bin', self.font[:512])
            with self.assertRaisesRegex(ValueError, 'Unreviewed'):
                assets.verify_archive(archive, self.manifest)


if __name__ == '__main__':
    unittest.main()
