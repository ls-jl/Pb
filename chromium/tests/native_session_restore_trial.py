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
"""Bounded real GURL/SQLite policy test; no UI, DRM, input or user-data access."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import time

from remote_shell import checked_shell

SERIALS = {'MEB0400008900794': 'orange', 'MEA2300009007113': 'y02', '7G12000010905426': 'y07'}
PROJECT = Path(__file__).resolve().parents[2]


def digest(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', choices=SERIALS, required=True)
    parser.add_argument('--binary', type=Path, required=True)
    parser.add_argument('--runtime', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--engine-startup', action='store_true', help='Also run a bounded headless full-engine invalid-session startup')
    args = parser.parse_args()
    assert not args.output.exists(), 'Preserve earlier evidence'
    args.output.mkdir(mode=0o700, parents=True)
    q = shlex.quote
    remote = '/userdisk/pen-session-restore-'+str(time.time_ns())
    evidence = {'kind': 'native_session_restore_policy', 'serial': args.serial, 'device': SERIALS[args.serial],
                'remote': remote, 'passed': False, 'cleaned': False,
                'limits': 'ARM64 GURL/BrowserStore; optional full-engine headless error startup. Not native UI, IME, GPU or media acceptance.'}

    def adb(*parts, timeout=30):
        return subprocess.check_output(['adb', '-s', args.serial, *map(str, parts)], text=True,
                                       stdin=subprocess.DEVNULL, stderr=subprocess.STDOUT, timeout=timeout).replace('\r', '')

    def shell(command):
        return checked_shell(command, lambda wrapped: adb('shell', wrapped))

    def identity():
        pid = shell('pidof miniapp').strip()
        assert re.fullmatch(r'[1-9][0-9]*', pid), 'Expected one framework process'
        return {'pid': pid, 'birth': shell("awk '{print $22}' /proc/"+pid+'/stat').strip(),
                'boot': shell('cat /proc/sys/kernel/random/boot_id').strip(),
                'taint': shell('cat /proc/sys/kernel/tainted').strip()}

    files = {'policy-test': args.binary, 'lib/libglib-2.0.so.0': args.runtime/'lib/libglib-2.0.so.0',
             'lib/libpcre2-8.so.0': args.runtime/'lib/libpcre2-8.so.0'}
    created = False
    try:
        assert shell('uname -m').strip() == 'aarch64'
        assert not shell('pidof pen_browser browser-supervisor weston wpe-drm-minimal WPEWebProcess WPENetworkProcess || true').strip(), 'Do not overlap a browser session'
        evidence['before'] = identity()
        available = shell("df -Pk /userdisk | tail -n 1 | awk '{print $4}'").strip()
        assert available.isdigit() and int(available) >= 65536, 'Keep device disk reserve'
        evidence['files'] = {name: {'sha256': digest(path), 'bytes': path.stat().st_size} for name, path in files.items()}
        assert all(path.is_file() for path in files.values())
        shell('umask 077; test ! -e '+q(remote)+'; mkdir '+q(remote))
        created = True
        shell('mkdir '+q(remote+'/lib'))
        for name, path in files.items():
            adb('push', path, remote+'/'+name)
            shell('chmod '+('700 ' if name == 'policy-test' else '600 ')+q(remote+'/'+name))
            assert shell('sha256sum '+q(remote+'/'+name)).split()[0] == evidence['files'][name]['sha256']
        evidence['inputs'] = {name: digest(PROJECT/name) for name in (
            'chromium/embedder/tests/pen_session_restore_test.cc', 'chromium/embedder/pen_session_restore.h',
            'chromium/embedder/pen_browser_store.cc', 'chromium/embedder/pen_preferences.cc')}
        evidence['output'] = shell('LD_LIBRARY_PATH='+q(remote+'/lib')+' timeout 20 '+q(remote+'/policy-test')+' '+q(remote+'/data'))
        assert '127 checks; original database navigation retained' in evidence['output']
        permissions = shell('stat -c "%a" '+q(remote+'/data')+' '+q(remote+'/data/browser.sqlite3')).strip().splitlines()
        assert permissions == ['700', '600'], permissions
        evidence['permissions'] = permissions
        if args.engine_startup:
            # A private test database, not any installed MiniApp or WPE state.
            # Headless startup must fail before constructing the WebView. Content
            # may already have launched a GPU service; this is not a GPU test.
            manifest = args.runtime/'runtime-manifest.json'
            assert manifest.is_file() and (args.runtime/'pen_browser').is_file()
            assert int(available) >= 2097152, 'Keep reserve for the full test runtime'
            evidence['engine'] = {'sha256': digest(args.runtime/'pen_browser'), 'manifest_sha256': digest(manifest)}
            adb('push', args.runtime, remote+'/runtime', timeout=180)
            assert shell('sha256sum '+q(remote+'/runtime/pen_browser')).split()[0] == evidence['engine']['sha256']
            shell('mv '+q(remote+'/data')+' '+q(remote+'/chromium'))
            dump = 'sqlite3 -readonly '+q(remote+'/chromium/browser.sqlite3')+' .dump'
            before = shell(dump)
            command = 'LD_LIBRARY_PATH='+q(remote+'/runtime/lib')+' timeout 20 '+q(remote+'/runtime/pen_browser')+' '+ ' '.join(map(q, [
                '--no-sandbox', '--disable-gpu', '--disable-software-rasterizer', '--disable-dev-shm-usage',
                '--ozone-platform=headless', '--pen-memory-policy=baseline', '--pen-workdir='+remote,
                '--user-data-dir='+remote+'/site-data', '--pen-panel-width=936', '--pen-panel-height=280']))
            code = shell('if '+command+' > '+q(remote+'/engine.log')+' 2>&1; then code=0; else code=$?; fi; printf "%s" "$code"')
            log = shell('cat '+q(remote+'/engine.log'))
            (args.output/'engine.log').write_text(log)
            after = shell(dump)
            evidence['engine'].update(exit=int(code), database_unchanged=before==after,
                validation_error='Invalid saved tab navigation; original session retained' in log,
                webview_not_created='Pen session loaded profile=' not in log)
            assert code == '76', log
            assert all(evidence['engine'][name] for name in ('database_unchanged', 'validation_error', 'webview_not_created'))
            assert not shell('pidof pen_browser || true').strip(), 'Engine descendants remained'
        evidence['passed'] = True
    finally:
        if created:
            active = shell('pidof policy-test pen_browser || true').strip()
            assert not active, 'Retain owned files until the helper exits'
            shell('rm -rf '+q(remote))
            assert shell('test ! -e '+q(remote)+' && printf absent') == 'absent'
            evidence['cleaned'] = True
        evidence['after'] = identity()
        if 'before' in evidence:
            assert evidence['after'] == evidence['before'], 'Framework identity/kernel state changed'
        with (args.output/'receipt.json').open('x') as handle:
            json.dump(evidence, handle, indent=2)
            handle.write('\n')
    print(json.dumps(evidence, indent=2))


if __name__ == '__main__':
    main()
