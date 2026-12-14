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
"""Reversible API-only probe; never pause MiniApp or force an input gate."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import time
from miniapp_rotation_trial import raw_point

def returned_after_open(rows):
    opened = returned = False
    for row in rows:
        if row['phase']=='open' and row['uuid']:
            opened=True;returned=False
        elif opened and row['phase']=='show' and row['visible']:
            returned=True
    return returned

parser = argparse.ArgumentParser()
parser.add_argument('--serial',required=True)
parser.add_argument('--archive',type=Path,required=True)
parser.add_argument('--output',type=Path,required=True)
parser.add_argument('--numeric-symbols',action='store_true',help='Observe the current firmware symbol row, restore letters, then naturally cancel')
parser.add_argument('--cursor-confirm',action='store_true',help='Append one physical Q to fixed Unicode text and naturally confirm')
args = parser.parse_args()
receipt = json.loads((args.archive.parent/'package-receipt.json').read_text())
assert receipt['kind']=='isolated_keyboard_close_probe' and receipt['appid']=='8001237796221269'
assert receipt['mode'] in ('uuid','quoted','app','observe') and re.fullmatch(r'[0-9]{1,20}',receipt['tag'])
assert not args.numeric_symbols or (receipt['mode']=='observe' and receipt.get('numeric_layout'))
assert not args.cursor_confirm or (receipt['mode']=='observe' and receipt.get('cursor_layout') is True and
    not receipt.get('numeric_layout') and not args.numeric_symbols)
assert not receipt.get('component_cursor') or args.cursor_confirm
assert hashlib.file_digest(args.archive.open('rb'),'sha256').hexdigest()==receipt['archive_sha256']
args.output.mkdir(parents=True,exist_ok=False,mode=0o700)
def adb(*command):
    return subprocess.check_output(['adb','-s',args.serial,*map(str,command)],stdin=subprocess.DEVNULL,text=True,timeout=60).replace('\r','')
def shell(command):return adb('shell',command).strip()
q = shlex.quote
pkg = '/userdisk/secondary/miniapp/data/mini_app/pkg/'+receipt['appid']
assert shell('uname -m')=='aarch64' and 'YoudaoDictionaryPen' in shell('hostname')
assert not shell('pidof pen_browser weston browser-supervisor wpe-drm-minimal WPEWebProcess WPENetworkProcess || true')
assert shell('test -e '+q(pkg)+' -o -L '+q(pkg)+' && echo occupied || echo free')=='free','Do not touch existing test app/data'
cfg=json.loads(shell('cat /etc/miniapp/resources/cfg.json'))
assert (cfg['screen']['width'],cfg['screen']['height'],cfg['screen']['direction'],
    cfg['screen']['tp_direction'],cfg['screen']['tp_xoffset'],cfg['screen']['tp_yoffset'])==(960,266,270,270,113,0)
device=cfg['device']['tp'];assert device.startswith('/dev/input/')
host=shell('pidof miniapp');assert host.isdecimal()
birth=shell("awk '{print $22}' /proc/"+host+'/stat')
remote='/userdisk/pen-ime-close-'+receipt['tag']
evidence={'kind':'keyboard_close_api_trial','package':receipt,'host_pid':host,'host_birth':birth,'restored':False}
installed=activated=False
def observe():
    rows=shell("grep -E 'IME_CLOSE_(PROBE|META) ' /userdata/applog/YD_PEN_APP.log | tail -n 80")
    parsed=[]
    for line in rows.splitlines():
        match=re.search(r'IME_CLOSE_(PROBE|META) (\{.*\})',line)
        if match:
            value=json.loads(match.group(2))
            if value.get('t')!=receipt['tag']:continue
            if match.group(1)=='PROBE':
                if value['p']=='mounted':parsed=[]
                parsed.append({'tag':value['t'],'phase':value['p'],'visible':value['v'],'uuid':value['u']})
            elif parsed and parsed[-1]['phase']==value['p']:
                parsed[-1].update(current_app=value.get('c'),last_app=value.get('l'),closeIMAppAvailable=value['a'])
    return parsed
def capture(name):
    path=remote+'/'+name+'.png'
    shell('miniapp_cli capture '+q(path));adb('pull',path,args.output/(name+'.png'))
assert not observe(), 'Probe tag already used; build a fresh tiny archive rather than mixing previous lifecycle logs'
try:
    shell('mkdir -m 700 '+q(remote))
    adb('push',args.archive,remote+'/probe.amr')
    assert '"ret": 0' in shell('miniapp_cli install '+q(remote+'/probe.amr'))
    installed=True
    project=Path(__file__).resolve().parents[2]
    injector=args.output/'injector'
    subprocess.run(['clang-18','--target=aarch64-linux-gnu','--sysroot=/srv/Pb-build/sdk/debian12-arm64',
        '-fuse-ld=lld-18','-O2','-std=c11','-Wall','-Wextra','-Werror',
        str(project/'tools/diagnostics/evdev_touch_injector.c'),'-o',str(injector)],check=True)
    subprocess.run(['node',str(project/'scripts/verify_elf_abi.mjs'),str(injector)],cwd=project,check=True)
    adb('push',injector,remote+'/injector');shell('chmod 755 '+q(remote+'/injector'))
    shell('miniapp_cli start '+receipt['appid']+' index')
    time.sleep(1)
    assert any(row['phase']=='mounted' for row in observe()),'Diagnostic page did not mount'
    x,y=raw_point(220,120,960,266,270,(113,378,0,960))
    shell(q(remote+'/injector')+' '+q(device)+f' tap {x} {y}')
    activated=True
    time.sleep(.7);capture('opened')
    if receipt['mode']=='observe':
        if args.cursor_confirm:
            time.sleep(.5)
            shell(q(remote+'/injector')+' '+q(device)+' tap 225 912')
            time.sleep(.3);capture('cursor-appended')
            shell(q(remote+'/injector')+' '+q(device)+' tap 339 64')
            deadline=time.monotonic()+6
            while time.monotonic()<deadline:
                records=[]
                for line in shell("grep -F 'IME_CURSOR_PROBE ' /userdata/applog/YD_PEN_APP.log | tail -n 20").splitlines():
                    match=re.search(r'IME_CURSOR_PROBE (\{.*\})',line)
                    if match:
                        value=json.loads(match.group(1))
                        if value.get('t')==receipt['tag']:records.append(value)
                if any(row['end'] for row in records):break
                time.sleep(.1)
            evidence['cursor_observations']=records
            opened=[row for row in observe() if row['phase']=='open' and row['uuid']]
            terminals=[row for row in records if row['end']]
            assert len(opened)==1 and len(terminals)==1,'Expected one owned Unicode confirmation'
            value=terminals[0]
            assert value['u']==opened[0]['uuid'] and value['ok'] and value['match']
            assert value['units']==6 and value['points']==5,'The fixed Unicode-plus-Q text changed'
            assert type(value['c']) is int and value['c'] in (5,6,10),'Unknown cursor representation, do not guess'
            evidence['cursor_end_position_consistent_with']={5:'unicode-codepoints',6:'utf16-units',10:'utf8-bytes'}[value['c']]
            if receipt.get('component_cursor'):
                deadline=time.monotonic()+6
                while time.monotonic()<deadline:
                    components=[]
                    for line in shell("grep -F 'IME_COMPONENT_CURSOR ' /userdata/applog/YD_PEN_APP.log | tail -n 20").splitlines():
                        match=re.search(r'IME_COMPONENT_CURSOR (\{.*\})',line)
                        if match:
                            item=json.loads(match.group(1))
                            if item.get('t')==receipt['tag']:components.append(item)
                    if any(row['p'] in ('done','failed') for row in components):break
                    time.sleep(.1)
                evidence['component_cursor_observations']=components
                assert components and all(row['ok'] for row in components) and components[-1]['p']=='done',components
                steps=[row for row in components if row['p']=='step']
                assert [row['s'] for row in steps]==[0,1,2,3,4] and components[-1]['steps']==5
                assert [row['c'] for row in steps[1:]]==[3,3,4,3] and [row['units'] for row in steps]==[5,5,5,6,5]
                capture('component')
        if args.numeric_symbols:
            x,y=raw_point(896,169,960,266,270,(113,378,0,960))
            shell(q(remote+'/injector')+' '+q(device)+f' tap {x} {y}');time.sleep(.25);capture('numeric-symbols')
            shell(q(remote+'/injector')+' '+q(device)+f' tap {x} {y}');time.sleep(.25);capture('letters-restored')
            evidence['numeric_symbols_observed_and_restored']=True
        if not args.cursor_confirm:shell(q(remote+'/injector')+' '+q(device)+' tap 148 925')
        time.sleep(.6)
        evidence['observation_only']=True
    else:time.sleep(5);capture('settled')
    rows=observe();evidence['events']=rows
    assert any(row['phase']=='open' and row['uuid'] for row in rows),'No owned keyboard opened'
    settled=next((row for row in reversed(rows) if row['phase']=='settled'),None)
    evidence['returned_before_cleanup']=returned_after_open(rows) if receipt['mode']=='observe' else settled['visible']
    if not evidence['returned_before_cleanup']:
        shell(q(remote+'/injector')+' '+q(device)+' tap 148 925')
        evidence['physical_cancel_rescue']=True
        time.sleep(.6)
    assert returned_after_open(observe()),'Host did not return after probe/rescue'
finally:
    if installed:
        if activated:
            rows=observe()
            if rows and not rows[-1]['visible'] and any(row['phase']=='open' and row['uuid'] for row in rows):
                shell(q(remote+'/injector')+' '+q(device)+' tap 148 925');time.sleep(.6)
                evidence['physical_cancel_rescue']=True
            evidence['events_after_cleanup']=observe()
            if any(row['phase']=='open' and row['uuid'] for row in rows):
                assert returned_after_open(evidence['events_after_cleanup']),'Owned input app still covers the host'
        shell('miniapp_cli start 8080222437664451 index');time.sleep(.4)
        assert shell('pidof miniapp')==host and shell("awk '{print $22}' /proc/"+host+'/stat')==birth
        shell('miniapp_cli uninstall '+receipt['appid'])
    shell('rm -rf '+q(remote))
    evidence['restored']=shell('pidof miniapp')==host and shell("awk '{print $3}' /proc/"+host+'/stat') not in ('T','t','Z')
    (args.output/'receipt.json').write_text(json.dumps(evidence,indent=2)+'\n')
    assert evidence['restored']
if receipt.get('component_cursor'):
    assert not evidence.get('physical_cancel_rescue'),'Soft-input-disabled component unexpectedly required keyboard rescue'
print(json.dumps(evidence,indent=2))
