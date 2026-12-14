#!/usr/bin/env python3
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
"""Test the actual bounded fixture server without CDP, device or media capture."""
from pathlib import Path
import tempfile
import unittest
import json
import urllib.error
import urllib.request

from native_media_checks import start_fixture_server


class FixtureServerTest(unittest.TestCase):
    def test_three_file_allowance_is_mse_specific(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            for name in ('mse-seat.html','mse-720.mp4','mse-360.mp4'):(root/name).write_bytes(b'fixture')
            with self.assertRaises(AssertionError):start_fixture_server(root,'http://127.0.0.1:0/',('one','two','three'))
            server,thread=start_fixture_server(root,'http://127.0.0.1:0/mse-seat.html',('mse-seat.html','mse-720.mp4','mse-360.mp4'))
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            try:
                for name in ('mse-seat.html','mse-720.mp4','mse-360.mp4'):
                    with opener.open('http://127.0.0.1:'+str(server.server_port)+'/'+name,timeout=2) as response:
                        self.assertEqual(response.read(),b'fixture')
            finally:server.shutdown();server.server_close();thread.join(timeout=2)

    def test_video_byte_ranges_are_bounded_and_head_has_no_body(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);(root/'media-seat.html').write_text('fixture')
            data=b'0123456789abcdef';(root/'test-720p30.mp4').write_bytes(data)
            server,thread=start_fixture_server(root,'http://127.0.0.1:0/media-seat.html')
            url='http://127.0.0.1:'+str(server.server_port)+'/test-720p30.mp4'
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            try:
                for header,first,last in (('bytes=2-5',2,5),('bytes=12-',12,15),('bytes=-3',13,15),('bytes=0-100',0,15)):
                    for method in ('GET','HEAD'):
                        request=urllib.request.Request(url,headers={'Range':header},method=method)
                        with opener.open(request,timeout=2) as response:
                            self.assertEqual(response.status,206)
                            self.assertEqual(response.headers['Content-Range'],f'bytes {first}-{last}/16')
                            self.assertEqual(response.headers['Content-Length'],str(last-first+1))
                            self.assertEqual(response.read(),b'' if method=='HEAD' else data[first:last+1])
                for header in ('bytes=16-','bytes=5-2','bytes=-0'):
                    with self.assertRaises(urllib.error.HTTPError) as caught:
                        opener.open(urllib.request.Request(url,headers={'Range':header}),timeout=2)
                    self.assertEqual(caught.exception.code,416)
                    self.assertEqual(caught.exception.headers['Content-Range'],'bytes */16');caught.exception.close()
                for header in ('broken','bytes=0-2,5-9','bytes='+'9'*100+'-'):
                    with opener.open(urllib.request.Request(url,headers={'Range':header}),timeout=2) as response:
                        self.assertEqual(response.status,200);self.assertEqual(response.read(),data)
                self.assertEqual(server.range_count,8)
            finally:server.shutdown();server.server_close();thread.join(timeout=2)

    def test_allowlisted_settings_headers_exclude_credentials(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory=Path(temporary);(directory/'settings-seat.html').write_text('<title>settings</title>')
            server,thread=start_fixture_server(directory,'http://127.0.0.1:0/settings-seat.html',('settings-seat.html',))
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            try:
                request=urllib.request.Request('http://127.0.0.1:'+str(server.server_port)+'/settings-seat.html?probe=headers',
                    headers={'Accept-Language':'en-US,en;q=0.9','User-Agent':'Fixture Mobile','Cookie':'do-not-return','Authorization':'do-not-return'})
                with opener.open(request,timeout=2) as response:
                    self.assertEqual(response.headers['Cache-Control'],'no-store')
                    value=json.loads(response.read())
                self.assertEqual(value,{'language':'en-US,en;q=0.9','ua':'Fixture Mobile'})
            finally:server.shutdown();server.server_close();thread.join(timeout=2)
            self.assertFalse(thread.is_alive())

    def test_explicit_data_fixture_route(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory=Path(temporary)
            (directory/'data-seat.html').write_text('<title>data fixture</title>')
            (directory/'private.txt').write_text('not a route')
            server,thread=start_fixture_server(directory,'http://127.0.0.1:0/data-seat.html',('data-seat.html',))
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            endpoint='http://127.0.0.1:'+str(server.server_port)
            try:
                with opener.open(endpoint+'/data-seat.html?marker=base',timeout=2) as response:
                    self.assertEqual(response.read(),b'<title>data fixture</title>')
                with self.assertRaises(urllib.error.HTTPError) as caught:opener.open(endpoint+'/private.txt',timeout=2)
                self.assertEqual(caught.exception.code,404);caught.exception.close()
            finally:server.shutdown();server.server_close();thread.join(timeout=2)
            self.assertFalse(thread.is_alive())

    def test_rotation_media_routes_do_not_expose_source_manifests(self):
        self.check_rotation_routes(('rotation-seat.html','rotation-webgl.js','media-seat.html','test-720p30.mp4'))

    def test_rotation_hevc_mse_routes_remain_an_exact_allowlist(self):
        self.check_rotation_routes(('rotation-seat.html','rotation-webgl.js','mse-seat.html','mse-720.mp4','mse-360.mp4'))

    def test_rotation_benchmark_routes_do_not_expose_other_fixtures(self):
        self.check_rotation_routes(('rotation-seat.html','rotation-webgl.js','compare-scroll.html'))

    def test_rotation_webgl_routes_do_not_expand_the_allowlist(self):
        self.check_rotation_routes(('rotation-seat.html','rotation-webgl.js','native-webgl-performance.html'))

    def check_rotation_routes(self,files):
        with tempfile.TemporaryDirectory() as temporary:
            directory=Path(temporary)
            for name in files:(directory/name).write_bytes(name.encode())
            for name in ('cpu-vpu-fixture.json','mse-fixture.json'):
                (directory/name).write_text('private fixture manifest')
            server,thread=start_fixture_server(directory,'http://127.0.0.1:0/rotation-seat.html',files)
            endpoint='http://127.0.0.1:'+str(server.server_port)
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            try:
                for name in files:
                    with opener.open(endpoint+'/'+name,timeout=2) as response:
                        self.assertEqual(response.read(),name.encode())
                for name in ('cpu-vpu-fixture.json','mse-fixture.json'):
                    with self.assertRaises(urllib.error.HTTPError) as caught:
                        opener.open(endpoint+'/'+name,timeout=2)
                    self.assertEqual(caught.exception.code,404);caught.exception.close()
            finally:server.shutdown();server.server_close();thread.join(timeout=2)
            self.assertFalse(thread.is_alive())
        with self.assertRaises(AssertionError):
            start_fixture_server(directory,'http://127.0.0.1:0/rotation-seat.html',files+('private.txt',))

    def test_routes_and_shutdown(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory=Path(temporary)
            (directory/'media-seat.html').write_text('<title>local fixture</title>')
            (directory/'test-720p30.mp4').write_bytes(b'fixture video')
            (directory/'private.txt').write_text('must not be served')
            server,thread=start_fixture_server(directory,'http://127.0.0.1:0/media-seat.html')
            endpoint='http://127.0.0.1:'+str(server.server_port)
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            try:
                for path,expected in (('/media-seat.html?mode=webrtc',b'<title>local fixture</title>'),
                                      ('/test-720p30.mp4',b'fixture video')):
                    with opener.open(endpoint+path,timeout=2) as response:
                        self.assertEqual(response.read(),expected)
                for path in ('/','/private.txt','/../private.txt','/%70rivate.txt'):
                    for method in ('GET','HEAD'):
                        with self.assertRaises(urllib.error.HTTPError) as caught:
                            opener.open(urllib.request.Request(endpoint+path,method=method),timeout=2)
                        self.assertEqual(caught.exception.code,404)
                        caught.exception.close()
            finally:
                server.shutdown();server.server_close();thread.join(timeout=2)
            self.assertFalse(thread.is_alive())
            with self.assertRaises(urllib.error.URLError):
                opener.open(endpoint+'/media-seat.html',timeout=2)


if __name__=='__main__':unittest.main()
