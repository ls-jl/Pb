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
"""Exercise the clipboard trial's DOM readback in a private desktop Chromium.

Input.insertText tests real Blink events and selection replacement, NOT the
pen keyboard, overlay hit testing or clipboard. No system clipboard access.
"""
import argparse
import json
from pathlib import Path
import subprocess
import tempfile
import time
import uuid

from cdp_client import Client, get_json


def check(client):
    page = Path(__file__).with_name('fixtures') / 'keyboard-history.html'

    def js(expression):
        reply = client.call('Runtime.evaluate', dict(expression=expression, returnByValue=True))
        assert 'exceptionDetails' not in reply
        return reply['result'].get('value')

    for mode in ('older', 'word', 'latest', 'append', 'duplicate', 'untrusted', 'source-edit'):
        session = uuid.uuid4().hex
        # Reload the document, not just its fragment.
        url = page.as_uri() + '?' + mode + '#' + session
        client.call('Page.navigate', {'url': url})
        until = time.monotonic() + 5
        while session not in js('document.title'):
            if time.monotonic() >= until:
                raise AssertionError('Fixture did not initialize')
            time.sleep(.05)

        def report():
            title = js('document.title')
            assert title.startswith('PENCLIP1:') and 'alpha-' not in title and 'beta-' not in title
            value = json.loads(title.split(':', 1)[1])
            assert value['session'] == session
            return value

        def insert(text):
            client.call('Input.insertText', {'text': text})

        assert report()['unchanged'] and not report()['ok']
        if mode == 'source-edit':
            js('document.querySelector("#a").focus()')
            insert('!')
        js('var field=document.querySelector("#c");field.focus();field.setSelectionRange(5,6)')
        if mode == 'append':
            js('field.setSelectionRange(field.value.length,field.value.length)')
        text = ('beta-' + session[8:16]) if mode == 'latest' else ('alpha-' + session[:8])
        if mode == 'word':
            text = 'alpha'
        if mode == 'untrusted':
            js('field.dispatchEvent(new InputEvent("beforeinput",{bubbles:true}))')
        insert(text)
        if mode == 'duplicate':
            insert(text)
        observed = report()
        assert observed['ok'] == (mode == 'older'), (mode, observed)
        assert observed['wordPaste'] == (mode == 'word'), (mode, observed)
        assert observed['edits'] == (2 if mode == 'duplicate' else 1)
    for overdelete in (False, True):
        js('c.focus();armEmojiBurst()')
        for index, units in enumerate((11, 4, 4, 2)):
            units += int(overdelete and index == 3)
            js(f'c.setSelectionRange(c.selectionEnd-{units},c.selectionEnd)')
            client.call('Input.dispatchKeyEvent', {'type':'rawKeyDown','key':'Backspace','code':'Backspace',
                                                  'windowsVirtualKeyCode':8})
            client.call('Input.dispatchKeyEvent', {'type':'keyUp','key':'Backspace','code':'Backspace',
                                                  'windowsVirtualKeyCode':8})
        observed = js('readEmojiBurst()')
        assert observed['count'] == 4 and observed['ok'] == (not overdelete), observed
    print('PASS desktop Blink fixture: word/history replacement and mixed-width deletion with over-delete control')


def with_private_chrome(chrome, run):
    with tempfile.TemporaryDirectory(prefix='pen-clipboard-page-') as tmp:
        proc = subprocess.Popen([chrome, '--headless=new', '--no-first-run', '--no-default-browser-check',
            '--disable-background-networking', '--disable-component-update', '--disable-extensions',
            '--disable-gpu', '--no-proxy-server', '--remote-debugging-address=127.0.0.1',
            '--remote-debugging-port=0', '--user-data-dir='+tmp, 'about:blank'],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        client = None
        try:
            active = Path(tmp)/'DevToolsActivePort'
            until = time.monotonic() + 15
            while not active.exists() or len(active.read_text().splitlines()) < 2:
                if proc.poll() is not None or time.monotonic() >= until:
                    raise AssertionError('Private host browser unavailable')
                time.sleep(.05)
            port = int(active.read_text().splitlines()[0])
            page, = [p for p in get_json(f'http://127.0.0.1:{port}/json/list') if p['type']=='page']
            client = Client(page['webSocketDebuggerUrl'])
            run(client)
        finally:
            if client:
                client.close()
            proc.terminate()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chrome', default='google-chrome')
    args = parser.parse_args()
    with_private_chrome(args.chrome, check)


if __name__ == '__main__':
    main()
