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
"""Bounded native keyboard actions with owned retained-DRM captures.

Called only by the preserving-install actor with an explicitly capture-enabled
archive. Address edits are cancelled; no test URL is loaded or user data reset.
"""
import hashlib
import json
from collections import Counter
from pathlib import Path
import re
import shlex
import sqlite3
import subprocess
import tempfile
import time

from PIL import Image
from miniapp_rotation_trial import raw_point
from native_session_readiness import scoped_identity
from native_ime_controls_checks import official_handoff_finished, official_handoff_observation
from installed_keyboard_evidence import (capture_receipt, carets, crop, growth_rounds,
    logical_image, magnifier_evidence, popup_evidence, scroll_evidence)

PROJECT = Path(__file__).resolve().parents[2]


class KeyboardOwner:
    """Fixed owned PIDs/births/session; recheck on-device before every action."""
    def __init__(self, shell, read, runtime, work, tool, renderer):
        self.shell, self.tool = shell, tool
        self.runtime, self.work = runtime, work
        self.session = renderer['session']
        assert re.fullmatch('[a-f0-9]{32}', self.session), 'Invalid keyboard owner session'
        self.browser = str(renderer['browser_pid'])
        self.birth = str(renderer['browser_birth'])
        assert self.browser.isascii() and self.browser.isdecimal() and int(self.browser) > 1
        assert self.birth.isascii() and self.birth.isdecimal() and int(self.birth) > 0
        self.payload = read(work+'/browser.pid').strip()
        self.owner = scoped_identity(self.payload, runtime, work)
        assert self.owner and self.owner['pid'] == str(renderer['supervisor_pid']) and \
            self.owner['starttime'] == str(renderer['supervisor_birth']), 'Foreign keyboard supervisor'

    def code(self, *, input_enabled=True):
        q = shlex.quote
        tests = [(f'cat {q(self.work+"/browser-session")}', self.session),
                 (f'cat {q(self.work+"/browser-ready")}', self.session),
                 (f'cat {q(self.work+"/browser.pid")}', self.payload)]
        if input_enabled:
            tests.append((f'cat {q(self.work+"/input-enabled")}', '1'))
        for pid, birth, executable in (
            (self.owner['pid'], self.owner['starttime'], 'browser-supervisor'),
            (self.browser, self.birth, 'pen_browser')):
            tests += [(f'readlink /proc/{pid}/exe', self.runtime+'/'+executable),
                      (f"awk '{{print $22}}' /proc/{pid}/stat", birth)]
        return '\n'.join(f'test "$({command})" = {q(value)} || exit 73'
                          for command, value in tests)+'\n'

    def check(self, contacts=0, *, input_enabled=True):
        raw = self.shell(self.code(input_enabled=input_enabled)+self.tool+' info')
        info = json.loads(raw)
        assert type(info.get('active_contacts')) is int and info['active_contacts'] == contacts, \
            'Concurrent/released touch contact; stop keyboard trial'
        return info


def keyboard_batch_scripts(owner, points):
    """Bound legacy ADB shell payloads, retaining the complete per-tap guard."""
    assert 1 <= len(points) <= 32
    for point in points:
        assert len(point) == 2 and all(type(value) is int and 0 <= value <= 32767
                                      for value in point), 'Invalid physical batch point'
    prefix = ('_pen_keyboard_guard() {\n'+owner.code()+'}\n'
        '_pen_keyboard_tap() {\n'
        '_pen_keyboard_guard\n'
        '_pen_keyboard_info=$('+owner.tool+' info) || exit 75\n'
        'printf "%s\\n" "$_pen_keyboard_info" | grep -q '+
        shlex.quote('"active_contacts":0}')+' || exit 75\n'+
        owner.tool+' tap "$1" "$2" || exit 74\n'
        'sleep 0.09 || exit 76\n}\n')
    # checked_shell adds sh -c quoting plus its random exit-marker envelope.
    # Reserve 512 bytes for that envelope within the legacy 4096-byte payload.
    def fits(script):
        return len(('sh -c '+shlex.quote(script)).encode('utf-8'))+512 <= 4096
    scripts, current = [], prefix
    for x, y in points:
        line = f'_pen_keyboard_tap {x} {y}\n'
        if not fits(current+line):
            assert current != prefix, 'Owned guard exceeds the bounded ADB payload'
            scripts.append(current)
            current = prefix
        assert fits(current+line), 'Owned guard exceeds the bounded ADB payload'
        current += line
    scripts.append(current)
    assert len(scripts) <= 8, 'Keyboard batch exceeds its bounded RPC budget'
    return scripts


def logical_state_snapshot(adb, shell, work):
    """Read-only logical state, not DB-file hashes or persisted private URLs."""
    with tempfile.TemporaryDirectory(prefix='keyboard-state-') as temporary:
        path = Path(temporary)/'browser.sqlite3'
        remote = work+'/chromium/browser.sqlite3'
        adb('pull', remote, path)
        if shell('test -s '+shlex.quote(remote+'-wal')+' && echo yes || true') == 'yes':
            adb('pull', remote+'-wal', str(path)+'-wal')
        queries = (
            "SELECT key,value FROM meta ORDER BY key",
            "SELECT id,name,is_default FROM profiles ORDER BY id",
            "SELECT profile_id,key,value FROM profile_settings ORDER BY profile_id,key",
            "SELECT profile_id,logical_id,position,url,active FROM tabs ORDER BY profile_id,position",
            "SELECT t.profile_id,t.logical_id,n.kind,n.position,n.url FROM tab_navigation n JOIN tabs t ON t.id=n.tab_id ORDER BY t.profile_id,t.logical_id,n.kind,n.position",
            "SELECT profile_id,url,title FROM bookmarks ORDER BY profile_id,url,title")
        with sqlite3.connect('file:'+str(path)+'?mode=ro', uri=True) as connection:
            values = [connection.execute(query).fetchall() for query in queries]
            visits = connection.execute('SELECT id,profile_id,url FROM visits ORDER BY id').fetchall()
            active = connection.execute('SELECT profile_id,url FROM tabs WHERE active=1').fetchall()
        return dict(stable=hashlib.sha256(json.dumps(values, ensure_ascii=True).encode()).hexdigest(),
                    visits=visits, active=active)


def logical_state_fingerprint(adb, shell, work):
    state = logical_state_snapshot(adb, shell, work)
    return hashlib.sha256(json.dumps(state, ensure_ascii=True).encode()).hexdigest()


def assert_logical_state_preserved(before, after):
    assert before['stable'] == after['stable'], 'Keyboard changed logical browser data'
    old = {row[0]: tuple(row) for row in before['visits']}
    new = {row[0]: tuple(row) for row in after['visits']}
    assert len(old) == len(before['visits']) and len(new) == len(after['visits'])
    assert all(new.get(key) == row for key, row in old.items()), 'Existing history was removed or modified'
    added = [row for key, row in new.items() if key not in old]
    active = set(map(tuple, before['active']))
    assert len(added) <= 4 and all(row[1:] in active for row in added), \
        'Unexpected navigation/history during keyboard trial'
    return dict(logical_browser_data_unchanged=True, existing_history_unchanged=True,
                initial_active_url_visits_added=len(added), history_completely_unchanged=not added,
                limits='Only bounded visits to the already active startup URL may append; no URL or input is reported')


def keyboard_preference(adb, shell, work):
    with tempfile.TemporaryDirectory(prefix='keyboard-pref-') as temporary:
        db = Path(temporary)/'browser.sqlite3'
        remote = work+'/chromium/browser.sqlite3'
        adb('pull', remote, db)
        if shell('test -s '+shlex.quote(remote+'-wal')+' && echo yes || true') == 'yes':
            adb('pull', remote+'-wal', str(db)+'-wal')
        with sqlite3.connect('file:'+str(db)+'?mode=ro', uri=True) as connection:
            row = connection.execute("SELECT value FROM meta WHERE key='keyboard_landscape_in_portrait'").fetchone()
            chinese = connection.execute("SELECT value FROM meta WHERE key='pinyin_chinese_layout'").fetchone()
        assert row is None or row[0] in ('0', '1'), 'Invalid keyboard orientation preference'
        assert chinese is None or chinese[0] in ('zh26', 'zh9')
        return dict(portrait=bool(row and row[0] == '1'), chinese=2 if chinese and chinese[0] == 'zh9' else 0)


def run(adb, shell, read, profile, touch, runtime, work, remote, output, renderer, preference,
        *, address_point, primary_snapshot=None, official=False):
    q = shlex.quote
    output = Path(output)
    portrait_toggle = preference['portrait']
    browser = str(renderer['browser_pid'])
    assert browser.isascii() and browser.isdecimal() and int(browser) > 1
    command = bytes.fromhex(shell('od -An -tx1 -v /proc/'+browser+'/cmdline')).decode().split('\0')
    assert '--pen-browser-mode=native' in command, 'Keyboard trial requires native mode; preserve saved rotation'
    def number(name):
        return int(next(value.split('=', 1)[1] for value in command if value.startswith(name+'=')))
    width, height = number('--pen-panel-width'), number('--pen-panel-height')
    assert (width, height) == profile.screen[:2]
    tool = q(remote+'/touch')+' '+q(touch)
    owner = KeyboardOwner(shell, read, runtime, work, tool, renderer)
    owner.check()
    initial_state = logical_state_snapshot(adb, shell, work)
    sdk = '/srv/Pb-build/sdk/debian12-arm64'
    capture = output/'drm-capture'
    subprocess.run(['clang-18', '--target=aarch64-linux-gnu', '--sysroot='+sdk,
        '-fuse-ld=lld-18', '-O2', '-std=c11', '-Wall', '-Wextra', '-Werror',
        '-I'+str(PROJECT/'chromium/platform'), '-I'+sdk+'/usr/include/libdrm',
        str(PROJECT/'tools/diagnostics/pen_drm_capture.c'), '-ldrm', '-lpng16', '-o', str(capture)],
        check=True, timeout=60)
    adb('push', capture, remote+'/drm-capture')
    shell('chmod 700 '+q(remote+'/drm-capture'))
    exporter = output/'keyboard-geometry'
    subprocess.run(['c++', '-std=c++17', '-O2', '-DPEN_REFERENCE_LAYOUT',
        '-I'+str(PROJECT/'chromium/embedder'),
        str(PROJECT/'chromium/tests/local_keyboard_geometry_dump.cc'), '-o', str(exporter)],
        check=True, timeout=60)
    def geometry(layout, composing=False, expanded=False, popup=0, password=False):
        return json.loads(subprocess.check_output([str(exporter), *map(str,
            (width, height, layout, 0, int(composing), popup, int(password),
             int(portrait_toggle), int(expanded),10,0,int(not password)))]))
    def tap(x, y, hold=0):
        owner.check()
        x, y = raw_point(x, y, *profile.screen, profile.crop)
        shell(owner.code()+tool+
            (f' hold {x} {y} {hold}' if hold else f' tap {x} {y}'))
        owner.check()
        time.sleep(.18)
    def rect(g, bounds, hold=0):
        x, y, w, h = bounds
        assert w > 0 and h > 0
        x, y = x+w/2, y+h/2
        a,b,c,d,e,f = g['affine']
        tap(a*x+c*y+e, b*x+d*y+f, hold)
    def key(g, action, hold=0):
        rect(g, next(row['rect'] for row in g['keys'] if row['action'] == action), hold)
    def preview_point(g):
        return g['selected_menu_anchor']
    def raw(g, x, y):
        a,b,c,d,e,f = g['affine']
        return raw_point(a*x+c*y+e, b*x+d*y+f, *profile.screen, profile.crop)
    def double_preview(g):
        # Isolate this pair from a preceding long-tap/menu click. Otherwise the
        # real native detector correctly reports tap counts2/3, not1/2.
        time.sleep(.55)
        owner.check()
        x,y = raw(g,*preview_point(g))
        shell(owner.code()+tool+f' double-tap {x} {y}')
        owner.check()
        time.sleep(.2)
    def menu_item(g, index):
        assert 0 <= index < 5
        rect(g,g['selected_menu_items'][index])
    def open_selected_menu(g):
        x,y = preview_point(g)
        rect(g,(x-1,y-1,2,2),650)
    def menu_all(g, capture_name=None):
        double_preview(g)
        open_selected_menu(g)
        if capture_name:
            results['frames'][capture_name] = frame(capture_name)
        menu_item(g,0)
    def magnifier(g):
        owner.check()
        px,py,pw,ph = g['preview']
        finger = (px+min(70,pw/2),py+ph-22)
        x,y = raw(g,*finger)
        command = owner.code()+tool+f' hold {x} {y} 4500'
        process = subprocess.Popen(['adb','-s',profile.serial,'shell',command],
            stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        try:
            time.sleep(.7)
            assert process.poll() is None, 'Owned hold ended before retained capture'
            results['frames']['magnifier-held'] = frame('magnifier-held', held=True)
            results['magnifier_pixels'] = magnifier_evidence(g,
                Image.open(output/'magnifier-held.png'), finger,
                results['frames']['magnifier-held'])
        finally:
            # The bounded injector always releases before returning; don't kill
            # it while the synthetic finger is held down.
            stdout,stderr = process.communicate(timeout=8)
            assert process.returncode == 0,(stdout,stderr)
            owner.check()
    def batch_keys(g, actions):
        assert 1 <= len(actions) <= 32
        owner.check()
        points = []
        for action in actions:
            assert action == 'space' or (action.startswith('text:') and
                len(action) == 6 and action[-1] in 'abcdefghijklmnopqrstuvwxyz'), 'No Return/navigation in batch'
            x,y,w,h = next(row['rect'] for row in g['keys'] if row['action'] == action)
            x,y = raw(g, x+w/2, y+h/2)
            points.append((x,y))
        # Preflight all chunks before the first physical input; each tap still
        # checks both PIDs/births, executable paths, session/ready and input gate.
        for script in keyboard_batch_scripts(owner, points):
            shell(script)
        owner.check()
        time.sleep(.25)
    def swipe_preview(g, start, end):
        owner.check()
        x,y = raw(g,*start)
        tx,ty = raw(g,*end)
        reply = json.loads(shell(owner.code()+tool+' swipe-guarded '+
            q(work+'/input-enabled')+' '+q(work+'/browser-ready')+' '+q(renderer['session'])+
            f' {x} {y} {tx} {ty} 16 360'))
        assert reply.get('guarded_swipe_status') == 0, 'Guarded body scroll failed'
        owner.check()
        time.sleep(.4)
    def selection_pixels(g,name):
        image = Image.open(output/(name+'.png')).convert('RGB')
        x,y,w,h = g['preview']
        a,b,c,d,e,f = g['affine']
        corners = [(a*px+c*py+e,b*px+d*py+f) for px,py in
                   ((x,y),(x+w,y),(x,y+h),(x+w,y+h))]
        left,top = max(0,int(min(p[0] for p in corners))),max(0,int(min(p[1] for p in corners)))
        right,bottom = min(image.width,int(max(p[0] for p in corners))),min(image.height,int(max(p[1] for p in corners)))
        green=set();blue=0
        for py in range(top,bottom):
            for px in range(left,right):
                r,gg,bb=image.getpixel((px,py))
                if gg>r+35 and gg>bb+35: green.add((px,py))
                if bb>gg+25 and bb>r+40: blue+=1
        components=[]
        while green:
            pending=[green.pop()];points=[]
            while pending:
                px,py=pending.pop();points.append((px,py))
                for neighbour in ((px-1,py),(px+1,py),(px,py-1),(px,py+1)):
                    if neighbour in green: green.remove(neighbour);pending.append(neighbour)
            xs,ys=zip(*points)
            if len(points)>=20 and max(xs)-min(xs)>=7 and max(ys)-min(ys)>=7:
                components.append((min(xs),min(ys),max(xs)+1,max(ys)+1))
        assert blue>=20 and len(components)>=2, 'No visible selection and two green handles: '+name
        results.setdefault('selection_pixels',{})[name]=dict(blue_pixels=blue,handles=components)
        return components
    def empty_region(g,bounds,name):
        image=Image.open(output/(name+'.png')).convert('RGB')
        x,y,w,h=bounds;a,b,c,d,e,f=g['affine']
        corners=[(a*px+c*py+e,b*px+d*py+f) for px,py in ((x,y),(x+w,y),(x,y+h),(x+w,y+h))]
        left,top=int(min(p[0] for p in corners))+8,int(min(p[1] for p in corners))+8
        right,bottom=int(max(p[0] for p in corners))-8,int(max(p[1] for p in corners))-8
        assert right>left and bottom>top
        pixels=list(image.crop((left,top,right,bottom)).getdata())
        background=Counter(pixels).most_common(1)[0][0]
        ink=0
        for color in pixels:
            r,gg,bb=color
            if max(abs(color[i]-background[i]) for i in range(3))>24 and not(gg>r+35 and gg>bb+35):ink+=1
        results.setdefault('empty_regions',{})[name]=dict(ink=ink,background=background)
        assert ink<10,'Expected an empty native text region: '+name
    remote_images = set()
    def frame(name, *, held=False):
        owner.check(contacts=1 if held else 0)
        endpoint = read(work+'/capture-endpoint').strip()
        assert re.fullmatch('/run/pen-browser-'+re.escape(renderer['session'])+
                            r'-[1-9][0-9]*/capture\.sock', endpoint), 'Foreign capture endpoint'
        destination = remote+'/'+name+'.png'
        remote_images.add(destination)
        reply = None
        for _ in range(12):
            before = 'printf "CONTACT_BEFORE:"; '+tool+' info; ' if held else ''
            after = 'printf "CONTACT_AFTER:"; '+tool+' info; ' if held else ''
            raw = shell(owner.code()+before+'LD_LIBRARY_PATH='+q(runtime+'/lib')+' '+q(remote+'/drm-capture')+
                ' '+q(endpoint)+' /dev/dri/card0 '+q(destination)+'; capture_status=$?; '+
                after+'printf "\\nCAPTURE:%s\\n" "$capture_status"')
            if raw.endswith('CAPTURE:75'):
                time.sleep(.12)
                continue
            assert raw.endswith('CAPTURE:0'), raw
            reply = json.loads(next(line for line in raw.splitlines()
                                   if line.startswith('{"source":')))
            if held:
                for marker, field in (('CONTACT_BEFORE:', 'contact_before'),
                                      ('CONTACT_AFTER:', 'contact_after')):
                    value = json.loads(next(line[len(marker):] for line in raw.splitlines()
                                            if line.startswith(marker)))
                    reply[field] = value['active_contacts']
            break
        assert reply, 'No owned retained frame'
        previous = next(reversed(results['frames'].values()), None)
        capture_receipt(reply, previous, held=held)
        path = output/(name+'.png')
        adb('pull', destination, path)
        image = Image.open(path)
        rotation = Image.Transpose.ROTATE_180 if profile.screen[2] == 180 else Image.Transpose.ROTATE_270
        image = image.transpose(rotation)
        assert image.size == (width, height)
        image.save(path)
        path.chmod(0o600)
        shell('rm -f '+q(destination))
        return reply
    results = dict(scope='Physical address keyboard actions and retained DRM images; cancelled without navigation',
        portrait_keyboard_landscape=portrait_toggle, frames={},
        evidence_kind='installed_retained_scanout_only',
        password=dict(status='pending', reason='No safe native password target in the ordinary address-only flow; no user webpage navigated or password edited'),
        acceptance_complete=False,
        limits=['Geometry export predicts regions, not device pixels.',
                'Host synthetic tests do not certify DRM, glyphs, privacy or hardware.',
                'Collapsed-selection pixel roundtrip is not a hidden selection/text query.',
                'Password real-target acceptance remains pending; official editor stays manual opt-in.'])
    def caret_frame(g, label):
        for attempt in range(4):
            name = label+'-'+str(attempt)
            results['frames'][name] = frame(name)
            image = Image.open(output/(name+'.png')).convert('RGB')
            if len(carets(crop(logical_image(image,g),g['preview'],8))) == 1:
                return image
            time.sleep(.17)
        raise AssertionError('No visible current native caret within bounded blink sampling')
    def await_value(test, label, seconds=12):
        deadline = time.monotonic()+seconds
        while time.monotonic() < deadline:
            value = test()
            if value: return value
            time.sleep(.1)
        raise AssertionError(label)
    def official_roundtrip(g, wanted):
        owner.check()
        assert primary_snapshot is not None
        rect(g,g['official'])
        def current():
            raw = read(work+'/keyboard/requests/current.json')
            value = json.loads(raw) if raw else None
            return value if value and value.get('session') == renderer['session'] else None
        request = await_value(current,'Official button did not publish a current request')
        assert request['kind'] == 'address'
        await_value(lambda:read(work+'/input-enabled').strip() == '0',
                    'Official editor did not take input ownership')
        # Input is blocked while the framework is transitioning too. Wait for
        # its public editor to draw, rather than retaining the transient black
        # hole frame as a supposed keyboard screenshot.
        time.sleep(.8)
        primary_snapshot('official-'+wanted)
        state = dict(phase='awaiting', terminal=wanted, id=request['id'],
            session=renderer['session'], serial=profile.serial, remote=remote,
            touch=touch, screenshot=str(output/('official-'+wanted+'.png')))
        gate = output/'official-awaiting.json'
        gate.write_text(json.dumps(state,indent=2)+'\n')
        # The operator reads actual primary pixels and physically presses the
        # public editor button. No forged response or private IM_PANEL event.
        def terminal():
            raw = read(work+'/keyboard/requests/current.json')
            other = json.loads(raw) if raw else None
            current_id = (other.get('id') if other and other.get('session') == renderer['session']
                          else None if raw else '')
            # Today's normal runtime rotates and sanitizes its native log.
            # The bridge logs the response separately from reading native completion.
            rows = shell('grep -F '+shlex.quote(request['id'])+
                         ' /userdata/applog/YD_PEN_APP.log | tail -n 60')
            observed = official_handoff_observation(rows, request['id'], current_id,
                                                     read(work+'/input-enabled').strip())
            if observed != state.get('observed'):
                state['observed'] = observed
                gate.write_text(json.dumps(state,indent=2)+'\n')
            return observed if official_handoff_finished(observed, wanted) else None
        status = await_value(terminal,'No matching terminal, native completion and input return',90)
        state.update(phase='completed', observed=status)
        gate.write_text(json.dumps(state,indent=2)+'\n')
        owner.check()
        results.setdefault('official',[]).append(dict(id=request['id'],terminal=status,
            physical_primary_observation=True,browser_survived=True))
    try:
        # Open the actual native address field; use its touch selection menu,
        # not a hidden edit command or test IPC, to select the existing text.
        opened = read(work+'/chromium.log').count('Pen keyboard open backend=local id=')
        tap(*address_point)
        await_value(lambda:read(work+'/chromium.log').count('Pen keyboard open backend=local id=')==opened+1,
                    'Measured address tap did not open the keyboard')
        g = geometry(1)
        if official:
            official_roundtrip(g,'cancelled')
            results['frames']['official-cancel-return'] = frame('official-cancel-return')
            official_roundtrip(g,'confirmed')
            results['scope'] = 'Physical local keyboard edits cancelled; official confirmation reopens the unchanged original address'
            tap(*address_point)
        menu_all(g)  # Do not retain the user's original address text in a frame.
        for action in ('text:q', 'text:w', 'text:e'): key(g, action)
        results['frames']['latin-entered'] = frame('latin-entered')
        for action in ('space','text:a','text:b','text:c'): key(g,action)
        double_preview(g)
        results['frames']['selection'] = frame('selection')
        handles=selection_pixels(g,'selection')
        if g['affine']==[1,0,0,1,0,0]:
            first=min(handles,key=lambda item:item[0])
            sx,sy=(first[0]+first[2])/2,first[3]-7
            ex,ey=sx+80,sy
            rx,ry=raw_point(sx,sy,*profile.screen,profile.crop)
            tx,ty=raw_point(ex,ey,*profile.screen,profile.crop)
            owner.check()
            reply = json.loads(shell(owner.code()+tool+' swipe-guarded '+
                q(work+'/input-enabled')+' '+q(work+'/browser-ready')+' '+q(renderer['session'])+
                f' {rx} {ry} {tx} {ty} 12 450'))
            assert reply.get('guarded_swipe_status') == 0
            owner.check()
            results['frames']['selection-dragged']=frame('selection-dragged')
            moved=selection_pixels(g,'selection-dragged')
            assert min(item[0] for item in moved)>min(item[0] for item in handles)+8, \
                'Dragged selection did not cross its fixed opposite endpoint'
        menu_all(g)
        key(g, 'backspace', 1100)
        results['frames']['latin-after-hold-delete'] = frame('latin-after-hold-delete')
        empty_region(g,g['preview'],'latin-after-hold-delete')
        # Soft-wrapped English in the real address editor. NEVER tap Enter or
        # Done: these would submit a navigation, not add a preview newline.
        seed = 'qwerty asdf zxcv hjkl '
        batch_keys(g, ['space' if ch == ' ' else 'text:'+ch for ch in seed])
        rounds = growth_rounds(g, len(seed))
        for _ in range(rounds):
            menu_all(g)
            open_selected_menu(g)
            menu_item(g,1)  # Native Copy: only the newly typed canary is copied.
            key(g,'backspace')  # Delete selection, NOT one-character ADB loops.
            for _ in range(2):
                rect(g,g['clipboard'])
                rect(g,g['clipboard_first_row'])
        batch_keys(g, ['text:x','text:y','text:z'])
        before_scroll = caret_frame(g,'multiline-tail')
        px,py,pw,ph = g['preview']
        assert ph >= 70, 'Viewport cannot expose three native lines for scroll acceptance'
        start = (px+pw*.6,py+14)
        end = (start[0],py+ph-14)
        swipe_preview(g,start,end)
        results['frames']['multiline-scrolled'] = frame('multiline-scrolled')
        scrolled = Image.open(output/'multiline-scrolled.png').convert('RGB')
        swipe_preview(g,end,start)
        returned = caret_frame(g,'multiline-returned')
        results['multiline'] = dict(attempted_copy_paste_rounds=rounds,
            planned_canary_characters=len(seed)*2**rounds+3,
            actual_text_not_read=True, enter_or_done_used=False,
            **scroll_evidence(g,before_scroll,scrolled,returned))
        magnifier(g)
        # Reset only the uncommitted editor contents through its native menu.
        menu_all(g)
        key(g,'backspace')
        results['frames']['before-language-popup'] = frame('before-language-popup')
        key(g,'language',650)
        popup = geometry(1,popup=1)
        results['frames']['language-popup'] = frame('language-popup')
        results['language_popup'] = popup_evidence(popup,
            Image.open(output/'before-language-popup.png'),
            Image.open(output/'language-popup.png'))
        layout = preference['chinese']
        rect(popup, popup['popup_keys'][layout]['rect'])
        g = geometry(layout)
        for letter in ('64426' if layout == 2 else 'nihao'): key(g, 'text:'+letter)
        time.sleep(.6)
        g = geometry(layout, composing=True)
        results['frames']['pinyin-compact'] = frame('pinyin-compact')
        rect(g, g['candidate_expand'])
        results['frames']['pinyin-expanded'] = frame('pinyin-expanded')
        g = geometry(layout, composing=True, expanded=True)
        x,y,w,h = g['candidates']
        rect(g, (x+2,y+2,min(40,w-4),min(40,h-4)))
        time.sleep(.3)
        results['frames']['candidate-selected'] = frame('candidate-selected')
        compact=geometry(layout)
        empty_region(compact,compact['preedit'],'candidate-selected')
        rect(g, g['finish'][0])  # Cancel editing, do not navigate.
        owner.check()
        results['data_preservation'] = assert_logical_state_preserved(
            initial_state, logical_state_snapshot(adb,shell,work))
        results['browser_survived'] = True
        results['logical_state_unchanged'] = True
        results['automated_address_checks'] = 'passed'
        results['scope'] += '; text/candidate pixels require visual inspection of captured images'
        return results
    finally:
        # Do not target a replacement browser on cleanup. The enclosing actor
        # already owns Home/owned-supervisor cleanup on any trial failure.
        shell('rm -f '+' '.join(q(path) for path in sorted(
            remote_images | {remote+'/drm-capture'})))
        evidence = output/'keyboard-evidence.json'
        evidence.write_text(json.dumps(results,indent=2)+'\n')
        evidence.chmod(0o600)
