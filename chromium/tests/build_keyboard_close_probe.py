#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Tiny current-app diagnostic AMR, with no browser/runtime/JSAPI replacement."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import zipfile

PROJECT = Path(__file__).resolve().parents[2]
APP = '8001237796221269'
parser = argparse.ArgumentParser()
parser.add_argument('--mode', choices=('uuid','quoted','app','observe','textarea'), required=True)
parser.add_argument('--numeric-layout',action='store_true',help='Observe Number layout only; never invoke remote close APIs')
parser.add_argument('--cursor-layout',action='store_true',help='Fixed Unicode cursor observation only; no entered-text logging')
parser.add_argument('--component-cursor',action='store_true',help='After global return, exercise documented textarea methods without soft input')
parser.add_argument('--framework-probe', type=Path, help='Explicit read-only, verified-firmware UI observer; textarea only')
args = parser.parse_args()
assert not args.numeric_layout or args.mode=='observe'
assert not args.cursor_layout or (args.mode=='observe' and not args.numeric_layout)
assert not args.component_cursor or args.cursor_layout
assert not args.framework_probe or args.mode == 'textarea'
root = Path('/srv/Pb-build/Pb/packages')
root.mkdir(parents=True, exist_ok=True)
stage = Path(tempfile.mkdtemp(prefix='ime-close-', dir=root))
(stage/'src/pages/index').mkdir(parents=True)
(stage/'src/utils').mkdir()
decoder=PROJECT/'src/utils/keyboard-event.js'
shutil.copy2(decoder,stage/'src/utils/keyboard-event.js')
for name in ('app.js','base-page.js','pages/index/index.js'):
    shutil.copy2(PROJECT/'src'/name,stage/'src'/name)
probe = PROJECT/'chromium/tests'/('miniapp-textarea-probe.vue' if args.mode == 'textarea'
                                else 'miniapp-keyboard-close-probe.vue')
shutil.copy2(probe,stage/'src/pages/index/index.vue')
if args.framework_probe:
    shutil.copy2(probe, stage/'src/pages/index/textarea-probe.vue')
    shutil.copy2(PROJECT/'chromium/tests/miniapp-framework-probe.vue', stage/'src/pages/index/index.vue')
tag = str(time.time_ns())
(stage/'src/app.json').write_text(json.dumps({'pages':{'index':'pages/index/index.js'},
    'props':{'probe_close_mode':args.mode,'probe_tag':tag,'probe_numeric_layout':args.numeric_layout,
        'probe_cursor_layout':args.cursor_layout,'probe_component_cursor':args.component_cursor}},indent=2)+'\n')
package = json.loads((PROJECT/'package.json').read_text())
package.update(name='ime-close-probe',appid=APP,description='Isolated IME close API diagnostic')
package.pop('scripts',None)
(stage/'package.json').write_text(json.dumps(package,indent=2)+'\n')
for name in ('icon.png','LICENSE'):shutil.copy2(PROJECT/name,stage/name)
(stage/'node_modules').symlink_to(PROJECT/'node_modules',target_is_directory=True)
(stage/'assets').mkdir();(stage/'libs').mkdir()
if args.framework_probe:
    shutil.copy2(args.framework_probe, stage/'libs/libjsapi_framework_probe_12345.so')
subprocess.run([str(PROJECT/'node_modules/.bin/aiot-cli'),'-p'],cwd=stage,check=True)
archive = stage/(APP+'.1_0_0.amr')
with zipfile.ZipFile(archive) as packaged:
    native = [name for name in packaged.namelist() if name.endswith('.so')]
    assert native == (['libs/libjsapi_framework_probe_12345.so'] if args.framework_probe else [])
    assert not any('runtime/' in name for name in packaged.namelist())
receipt = {'kind':'isolated_textarea_probe' if args.mode == 'textarea' else 'isolated_keyboard_close_probe',
    'appid':APP,'mode':args.mode,'tag':tag,
    'numeric_layout':args.numeric_layout,
    'cursor_layout':args.cursor_layout,
    'component_cursor':args.component_cursor,
    'event_decoder_sha256':hashlib.sha256(decoder.read_bytes()).hexdigest(),
    'archive_sha256':hashlib.file_digest(archive.open('rb'),'sha256').hexdigest(),
    'probe_sha256':hashlib.sha256(probe.read_bytes()).hexdigest(),
    'framework_probe_sha256':hashlib.sha256(args.framework_probe.read_bytes()).hexdigest() if args.framework_probe else '',
    'framework_observer_source_sha256':hashlib.sha256((PROJECT/'chromium/tests/framework_state_probe.cc').read_bytes()).hexdigest() if args.framework_probe else '',
    'framework_reader_source_sha256':hashlib.sha256((PROJECT/'jsapi/src/jsapi_browser/BrowserFrameworkScene.h').read_bytes()).hexdigest() if args.framework_probe else '',
    'framework_geometry_source_sha256':hashlib.sha256((PROJECT/'chromium/tests/framework_view_geometry.h').read_bytes()).hexdigest() if args.framework_probe else '',
    'framework_wrapper_sha256':hashlib.sha256((PROJECT/'chromium/tests/miniapp-framework-probe.vue').read_bytes()).hexdigest() if args.framework_probe else '',
    'limits':['Diagnostic API observation only; no production dismissal or ownership acceptance.']}
(stage/'package-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
print('IME_CLOSE_PROBE_ARCHIVE='+str(archive))
