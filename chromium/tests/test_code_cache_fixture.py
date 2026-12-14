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
import json
from http.server import ThreadingHTTPServer
import subprocess
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from code_cache_fixture import assets, handler, summarize_compile_trace


class CacheFixtureTests(unittest.TestCase):
    def test_external_script_is_deterministic_and_executes(self):
        first, second = assets(), assets()
        self.assertEqual(first, second)
        self.assertGreater(len(first['/cache-kernels.js'][1]), 250000)
        source = first['/cache-kernels.js'][1].decode()
        program = source+'\nconsole.log(JSON.stringify(penCacheResult));'
        done = subprocess.run(['node'], input=program, text=True,
                              capture_output=True, check=True, timeout=10)
        value = json.loads(done.stdout)
        self.assertEqual(value, dict(checksum=2991903616, kernels=3200))
        self.assertIn(b'src="/cache-kernels.js"', first['/'][1])

    def test_real_http_response_cache_and_etag(self):
        requests = []
        server = ThreadingHTTPServer(('127.0.0.1', 0), handler(requests))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            root = 'http://127.0.0.1:'+str(server.server_port)
            with urlopen(root+'/') as response:
                self.assertEqual(response.headers['Cache-Control'], 'no-store')
            with urlopen(root+'/cache-kernels.js') as response:
                self.assertEqual(response.read(), assets()['/cache-kernels.js'][1])
                etag = response.headers['ETag']
                self.assertEqual(response.headers['Cache-Control'], 'public,max-age=86400')
            with self.assertRaises(HTTPError) as error:
                urlopen(Request(root+'/cache-kernels.js', headers={'If-None-Match': etag}))
            self.assertEqual(error.exception.code, 304)
            error.exception.close()
            self.assertEqual([row['status'] for row in requests], [200, 200, 304])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_trace_requires_actual_consumption_not_cache_availability(self):
        url = 'http://127.0.0.1/cache-kernels.js'
        events = [dict(name='v8.compile', ph='X', dur=123,
                       args=dict(data=dict(url=url, consumedCacheSize=2048, cacheRejected=False))),
                  dict(name='v8.compile', ph='X', dur=47, args=dict(data=dict(url=url, consumedCacheSize=1024, cacheRejected=True))),
                  dict(name='v8.compile', args=dict(data=dict(url='https://example.invalid/other.js', consumedCacheSize=9000, cacheRejected=False))),
                  dict(name='v8.produceCache', args=dict(data=dict(url=url, producedCacheSize=4096)))]
        value = summarize_compile_trace(dict(traceEvents=events))
        self.assertEqual(value, dict(compiles=2, compile_us=170, consumed_bytes=2048,
                                     rejected=1, produced_bytes=4096))
        self.assertEqual(summarize_compile_trace(dict(traceEvents=[
            dict(name='v8.compile', args=dict(data=dict(url=url))) ]))['consumed_bytes'], 0)
        self.assertIsNone(summarize_compile_trace(dict(traceEvents=[
            dict(name='v8.compile', args=dict(data=dict(url=url))) ]))['compile_us'])


if __name__ == '__main__':
    unittest.main()
