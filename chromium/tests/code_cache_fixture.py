# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Deterministic external-script cache fixture, never injected into game pages."""
import hashlib
from http.server import BaseHTTPRequestHandler


def assets():
    functions = ',\n'.join(
        f'function kernel{i}(x){{let y=(x+{i})|0;'
        'for(let j=0;j<12;j++)y=((y*33)^j)>>>0;return y;}'
        for i in range(3200))
    script = ('"use strict";\nconst kernels=[\n'+functions+'];\n'
        'let checksum=0;for(let i=0;i<kernels.length;i++)'
        'checksum=(checksum+kernels[i](i))>>>0;\n'
        'globalThis.penCacheResult={checksum,kernels:kernels.length};\n'
        'performance.mark("pen-external-ready");\n').encode()
    html = b'''<!doctype html><meta charset="utf-8">
<title>External code-cache fixture</title>
<style>body{margin:0;background:#172c24;color:white;font:18px sans-serif}</style>
<p>External compilation fixture</p><output id="result">Loading</output>
<script>performance.mark('pen-external-start');</script>
<script src="/cache-kernels.js"></script>
<script>
performance.measure('pen-external', 'pen-external-start','pen-external-ready');
document.getElementById('result').textContent=JSON.stringify(penCacheResult);
globalThis.penCacheReady=true;
</script>'''
    return {'/': ('text/html; charset=utf-8', html),
            '/cache-kernels.js': ('text/javascript; charset=utf-8', script)}


def handler(requests):
    payloads = assets()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            resource = payloads.get(self.path)
            if resource is None:
                self.send_error(404)
                return
            mime, data = resource
            etag = '"'+hashlib.sha256(data).hexdigest()+'"'
            cached = self.path.endswith('.js')
            not_modified = cached and self.headers.get('If-None-Match') == etag
            requests.append(dict(path=self.path, status=304 if not_modified else 200))
            self.send_response(304 if not_modified else 200)
            self.send_header('Content-Type', mime)
            self.send_header('Cache-Control', 'public,max-age=86400' if cached else 'no-store')
            self.send_header('ETag', etag)
            self.send_header('Content-Length', '0' if not_modified else str(len(data)))
            self.end_headers()
            if not not_modified:
                self.wfile.write(data)

        def log_message(self, *_):
            pass

    return Handler


def summarize_compile_trace(trace):
    """Reduce only this fixture's events; cache availability alone is not a hit."""
    result = dict(compiles=0, compile_us=None, consumed_bytes=0, rejected=0,
                  produced_bytes=0)
    durations = []
    for event in trace.get('traceEvents', []):
        data = event.get('args', {}).get('data', {})
        url = data.get('url', '')
        if type(url) is not str or not url.endswith('/cache-kernels.js'):
            continue
        if event.get('name') == 'v8.compile':
            result['compiles'] += 1
            if event.get('ph') == 'X':
                durations.append(event.get('dur'))
            size = data.get('consumedCacheSize', 0)
            if data.get('cacheRejected') is False and type(size) is int and size > 0:
                result['consumed_bytes'] += size
            elif data.get('cacheRejected') is True:
                result['rejected'] += 1
        if event.get('name') == 'v8.produceCache':
            result['produced_bytes'] += data.get('producedCacheSize', 0)
    if durations and len(durations) == result['compiles'] and all(
            type(value) in (int, float) and value >= 0 for value in durations):
        result['compile_us'] = sum(durations)
    return result
