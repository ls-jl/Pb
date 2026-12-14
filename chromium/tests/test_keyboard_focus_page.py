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
"""Exercise frame ownership and the keyboard readback fixture in desktop Blink.

CDP sends input to the focused renderer; this does not open the pen keyboard.
The two synthetic origins and the child document are served only on loopback.
"""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import threading
import time
from urllib.parse import urlsplit
import uuid

from test_keyboard_history_page import with_private_chrome


class FixtureHTTP(BaseHTTPRequestHandler):
    paths = {'/ime-controls.html': 'keyboard-focus.html',
             '/native-ime-seat-frame.html': 'native-ime-seat-frame.html'}

    def log_message(self, *args):
        pass

    def do_GET(self):
        name = self.paths.get(urlsplit(self.path).path)
        if not name:
            return self.send_error(404)
        body = (Path(__file__).with_name('fixtures') / name).read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def check(client, port):
    def js(expression):
        result = client.call('Runtime.evaluate', {'expression': expression, 'returnByValue': True})
        assert 'exceptionDetails' not in result
        return result['result'].get('value')

    def wait(fn):
        end = time.monotonic() + 5
        while time.monotonic() < end:
            value = fn()
            if value:
                return value
            time.sleep(.025)
        raise AssertionError('Fixture state did not arrive')

    def snapshot():
        return js('window.keyboardFocusProbe?.()') or {}

    def child_target():
        url = snapshot().get('childUrl')
        return next((t['targetId'] for t in client.call('Target.getTargets')['targetInfos']
                     if t['type'] == 'iframe' and t['url'] == url), None)

    def edit(selector, text):
        x, y = js("(()=>{const r=document.querySelector(%r).getBoundingClientRect();"
                  "return [r.x+r.width/2,r.y+r.height/2]})()" % selector)
        for phase in ('mousePressed', 'mouseReleased'):
            client.call('Input.dispatchMouseEvent', dict(type=phase,x=x,y=y,button='left',clickCount=1))
        which = 'child' if selector == 'iframe' else 'main'
        wait(lambda: snapshot()[which]['focused'])
        client.call('Input.insertText', {'text': text})

    def exact(parent, child, p_count, c_count):
        def matches():
            s = snapshot()
            return (s.get('child') and s['main']['value'] == parent and s['child']['value'] == child and
                    s['main']['edits'] == p_count and s['child']['edits'] == c_count and
                    s['main']['trusted'] and s['child']['trusted'] and
                    all(not f['edits'] or (f.get('lastInputType') == 'insertText' and f.get('composing') is False)
                        for f in (s['main'], s['child'])))
        wait(matches)

    client.call('Page.navigate', {'url':f'http://127.0.0.1:{port}/ime-controls.html#'+uuid.uuid4().hex})
    old = wait(child_target)
    exact('P', '测试', 0, 0)
    edit('#main', 'q')
    edit('iframe', 'w')
    edit('#main', 'e')
    exact('Pqe', '测试w', 2, 1)
    js('replaceKeyboardFrame()')
    wait(lambda: snapshot()['generation'] == 2 and snapshot()['child'])
    assert wait(child_target) != old
    exact('Pqe', '测试', 2, 0)
    edit('iframe', 'r')
    exact('Pqe', '测试r', 2, 1)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chrome', default='google-chrome')
    args = parser.parse_args()
    with ThreadingHTTPServer(('127.0.0.1',0), FixtureHTTP) as server:
        worker = threading.Thread(target=server.serve_forever)
        worker.start()
        try:
            with_private_chrome(args.chrome, lambda client: check(client, server.server_port))
        finally:
            server.shutdown()
            worker.join()
    print('PASS focused parent/OOPIF ownership, frame replacement and exact trusted edits in desktop Blink')
