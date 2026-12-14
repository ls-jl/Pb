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
"""Bounded loopback fixture for real browser downloads and a private test source.

The harness supplies an ephemeral public key and an output directory outside Git.
No production reports, public catalog entries, user files or site credentials.
"""
import argparse
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import re
import threading
import time
from urllib.parse import urlsplit
import zipfile

BLOCK = bytes(range(256)) * 256
PAGE = b'''<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<style>body{margin:0;padding:70px 8px 12px;font:16px sans-serif;background:#eef0f4;color:#182024}main{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px}button,a{box-sizing:border-box;display:block;min-height:48px;background:white;border:1px solid #88909b;border-radius:6px;color:#182024;padding:10px;font:16px sans-serif;text-align:center}#proof{padding:8px;background:#dde8ef}</style>
<div id=proof>Local download fixture</div><main>
<a href=/file download>Direct</a><a href=/slow download>Slow / resume</a>
<a href=/redirect download>Redirect</a><a href=/cookie download>Cookie</a>
<form action=/form method=post><input type=hidden name=fixture value=yes><button>POST</button></form>
<button id=blob>Blob</button><a href="data:text/plain,pb-data-download" download="pb-data.txt">Data</a>
<button id=detach>Cancel on navigation</button></main>
<script>blob.onclick=()=>{let a=document.createElement('a');a.download='pb-blob.txt';a.href=URL.createObjectURL(new Blob(['pb-blob-download']));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000)};
detach.onclick=()=>{let a=document.createElement('a');a.href='/file';a.download='cancelled.bin';a.click();setTimeout(()=>location.href='/left',1000)};
setInterval(()=>{if(document.documentElement.dataset.pbStoreFixture==='active'&&!window.sent){window.sent=true;proof.textContent='Extension active';proof.style.background='#b5dfbf';fetch('/event',{method:'POST',body:'extension-active'})}},250);</script>'''


def build_source(root, public_key, host='127.0.0.1'):
    from PIL import Image, ImageDraw
    identity = hashlib.sha256(public_key).hexdigest()[:32].translate(str.maketrans('0123456789abcdef', 'abcdefghijklmnop'))
    source = root / 'source'; assets = source / 'extensions' / identity / 'assets' / '1.0'
    assets.mkdir(parents=True, exist_ok=True)
    for name, size in [('icon.png', (128,128)), ('screen.png', (320,180))]:
        image = Image.new('RGB', size, '#d4e9e2'); draw = ImageDraw.Draw(image)
        draw.rectangle((8,8,size[0]-8,size[1]-8), outline='#1f584a', width=4)
        draw.text((20,30), 'Pb Store Fixture', fill='#173a31');image.save(assets / name)
    package = source / 'extensions' / identity / 'releases' / '1.0' / 'package.zip'
    package.parent.mkdir(parents=True, exist_ok=True)
    manifest = dict(manifest_version=3, name='Pb Store Fixture', version='1.0',
                    key=base64.b64encode(public_key).decode(), permissions=['storage'],
                    content_scripts=[dict(matches=[f'http://{host}/'], js=['content.js'], run_at='document_end')])
    with zipfile.ZipFile(package, 'w', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('manifest.json', json.dumps(manifest))
        archive.writestr('content.js', "document.documentElement.dataset.pbStoreFixture='active';")
    detail_path = source / 'extensions' / identity / 'detail.json'
    detail = dict(schema_version=1, id=identity, version='1.0', description='Private acceptance fixture. Not published.',
                  screenshots=[dict(path=f'extensions/{identity}/assets/1.0/screen.png', description='Fixture screenshot')],
                  package=dict(path=f'extensions/{identity}/releases/1.0/package.zip', format='zip',
                               size=package.stat().st_size, sha256=hashlib.sha256(package.read_bytes()).hexdigest()))
    detail_path.write_text(json.dumps(detail))
    index = dict(schema_version=1, name='Private Pb acceptance', extensions=[dict(id=identity, name=manifest['name'],
                 summary='Only for this test session', version='1.0', icon=f'extensions/{identity}/assets/1.0/icon.png',
                 detail=f'extensions/{identity}/detail.json')])
    (source/'index.json').write_text(json.dumps(index))
    return identity


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'
    def log_message(self, *args):
        pass

    def record(self, path, **fields):
        row = dict(time=time.monotonic(), method=self.command, path=path, **fields)
        with self.server.lock:
            with (self.server.root/'events.jsonl').open('a') as output:
                output.write(json.dumps(row)+'\n')

    def respond(self, body, mime='text/html', status=200, extra=()):
        self.send_response(status);self.send_header('Content-Type', mime)
        self.send_header('Content-Length', str(len(body)));self.send_header('Cache-Control','no-store')
        for key,value in extra:self.send_header(key,value)
        self.end_headers()
        try:self.wfile.write(body)
        except (BrokenPipeError,ConnectionResetError):pass

    def do_POST(self):
        path=urlsplit(self.path).path
        length=int(self.headers.get('Content-Length','0'))
        if not 0<=length<=1024:self.respond(b'',status=413);return
        body=self.rfile.read(length)
        self.record(path, body_valid=body in (b'fixture=yes',b'extension-active'))
        if path=='/form':self.respond(b'pb-post-download','application/octet-stream',extra=(('Content-Disposition','attachment; filename="pb-post.txt"'),))
        elif path=='/event':self.respond(b'{}','application/json')
        else:self.respond(b'',status=404)

    def do_GET(self):
        path=urlsplit(self.path).path
        self.record(path, range=self.headers.get('Range',''), if_range=self.headers.get('If-Range',''),
                    cookie_present='pb_fixture=yes' in self.headers.get('Cookie',''),
                    authorization_present=bool(self.headers.get('Authorization')),
                    referer_present=bool(self.headers.get('Referer')))
        if path=='/':self.respond(PAGE);return
        if path=='/left':self.respond(b'<p>Source document left</p>');return
        if path in ('/redirect','/cookie'):
            headers=[('Location','/cookie-file' if path=='/cookie' else '/file')]
            if path=='/cookie':headers.append(('Set-Cookie','pb_fixture=yes; Path=/; SameSite=Lax'))
            self.respond(b'',status=302,extra=headers);return
        if path.startswith('/source/'):
            relative=path.removeprefix('/source/')
            if not relative or any(part in ('','..','.') for part in relative.split('/')):
                self.respond(b'',status=404);return
            file=self.server.root/'source'/relative
            if not file.is_file() or file.is_symlink():self.respond(b'',status=404);return
            mime='application/json' if file.suffix=='.json' else 'image/png' if file.suffix=='.png' else 'application/octet-stream'
            self.respond(file.read_bytes(),mime,extra=(('ETag','"'+hashlib.sha256(file.read_bytes()).hexdigest()+'"'),));return
        if path not in ('/file','/slow','/cookie-file'):
            self.respond(b'',status=404);return
        if path=='/cookie-file' and 'pb_fixture=yes' not in self.headers.get('Cookie',''):
            self.respond(b'',status=403);return
        total=16*1024*1024 if path=='/slow' else 512*1024
        changed=(self.server.root/'entity-v2').exists()
        tag='"pb-deterministic-v2"' if changed else '"pb-deterministic-v1"';start=0
        wanted=self.headers.get('Range','')
        match=re.fullmatch(r'bytes=(\d+)-',wanted)
        if match and self.headers.get('If-Range',tag)==tag:start=int(match[1])
        if start>=total:self.respond(b'',status=416);return
        self.send_response(206 if start else 200)
        self.send_header('Content-Type','application/octet-stream');self.send_header('Content-Length',str(total-start))
        self.send_header('Content-Disposition','attachment; filename="pb-trial'+('-slow' if path=='/slow' else '')+'.bin"')
        self.send_header('ETag',tag);self.send_header('Accept-Ranges','bytes')
        if start:self.send_header('Content-Range',f'bytes {start}-{total-1}/{total}')
        self.end_headers()
        try:
            at=start
            while at<total:
                count=min(len(BLOCK)-at%len(BLOCK),total-at)
                block=BLOCK[::-1] if changed else BLOCK
                self.wfile.write(block[at%len(BLOCK):at%len(BLOCK)+count]);self.wfile.flush();at+=count
                if path=='/slow':time.sleep(.1)
            self.record(path, transfer_complete=True, bytes=total-start)
        except (BrokenPipeError,ConnectionResetError):self.record(path, transfer_stopped=True, bytes=at-start)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,required=True);parser.add_argument('--public-key',type=Path,required=True)
    parser.add_argument('--port',type=int,default=18781)
    parser.add_argument('--bind',default='127.0.0.1')
    args=parser.parse_args();args.root.mkdir(parents=True,exist_ok=True,mode=0o700)
    identity=build_source(args.root,args.public_key.read_bytes(),args.bind)
    server=ThreadingHTTPServer((args.bind,args.port),Handler);server.root=args.root;server.lock=threading.Lock()
    print(json.dumps(dict(port=server.server_port,extension_id=identity,source='/source/',root=str(args.root))),flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
