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
"""Bounded synthetic encode/decode on an explicitly verified ARM64 dictionary pen."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import sys
import time
from remote_shell import checked_shell

PROJECT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(PROJECT))
PINNED_MPP='b29e4b798d28a5d0709bff87479d17f247645bc8'


def read_encoder_sessions(shell):
    """Missing/denied driver state is not evidence of an idle encoder."""
    return shell('cat /proc/mpp_service/rkvenc0/sessions-info')


def classify_case(row, mode, status, compatible, support, revision):
    assert row['kind']=='native-official-mpp-codec-probe' and row['browser_accepted'] is False
    assert row['codec']==('h264' if mode=='h264' else 'h265')
    assert row['mode']==('decode-only' if mode=='decode-h265' else 'encode-decode')
    if row['passed']:
        assert status==0 and row['code']==0 and row['decoded']==12 and row['pixel_markers'] and row['decoder_eos'],row
        assert row['encoded']==(0 if mode=='decode-h265' else 12),row
        assert row['encoder_eos']==(mode!='decode-h265'),row
        return 'verified-native'
    # This exact vendor revision routes RK3562 to vepu540c_no_hevc, not the
    # HEVC-capable variant. A generic init failure on another SoC is not proof.
    expected=(mode=='h265' and revision==PINNED_MPP and
        'rockchip,rk3562' in compatible and
        re.search(r'RKVENC\s+HW_ID:0x50603313\b',support) and
        status==1 and row['stage']=='encoder-init' and row['code']==-1 and
        row['encoded']==row['decoded']==row['bytes']==0 and
        not row['encoder_eos'] and not row['decoder_eos'])
    assert expected,{'unexpected_codec_failure':row,'status':status}
    return 'unsupported-by-pinned-rk3562-capabilities'


def verify_fixture(directory):
    directory=directory.resolve(strict=True)
    fixture=json.loads((directory/'fixture-manifest.json').read_text())
    assert fixture['kind']=='synthetic-hevc-native-probe-fixture' and fixture['host_encoder_only'] is True
    assert fixture['generator_sha256']==digest(PROJECT/'tests/generate_hevc_codec_fixture.py')
    assert fixture['frames']==12 and fixture['metadata']['streams']==[
        {'codec_name':'hevc','profile':'Main','width':320,'height':240,'pix_fmt':'yuv420p'}]
    assert set(fixture['files'])=={'synthetic-main8.hevc','synthetic-hevc.bundle'}
    for name,expected in fixture['files'].items():
        path=directory/name
        assert path.resolve().is_relative_to(directory) and digest(path)==expected
    bundle=directory/'synthetic-hevc.bundle'
    assert 12<bundle.stat().st_size<=8*1024*1024
    return bundle


def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--serial',required=True)
    parser.add_argument('--candidate',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--hevc-fixture',type=Path,required=True)
    parser.add_argument('--encoder-candidate',type=Path,help='Optional independently sealed production encoder candidate')
    args=parser.parse_args()
    assert args.serial in ('7G12000010905426','MEB0400008900794'),'Not a measured dictionary pen serial'
    candidate=args.candidate.resolve(strict=True)
    manifest=json.loads((candidate/'probe-manifest.json').read_text())
    assert manifest['inputs']['kind']=='native-mpp-encoder-probe'
    assert manifest['inputs']['mpp_revision']==PINNED_MPP==json.loads((PROJECT/'sources.json').read_text())['mpp']['revision']
    assert set(manifest['inputs']['source'])=={
        'tests/mpp_encode_probe.cc','tests/mpp_codec_probe_logic.h','build_mpp_codec_probe.py'}
    for name,expected in manifest['inputs']['source'].items():
        assert not Path(name).is_absolute() and '..' not in Path(name).parts
        assert digest(PROJECT/name)==expected,'Stale native diagnostic source: '+name
    hevc_bundle=verify_fixture(args.hevc_fixture)
    encoder_manifest=None
    if args.encoder_candidate:
        args.encoder_candidate=args.encoder_candidate.resolve(strict=True)
        from encoder_inputs import verify_encoder
        encoder_manifest=verify_encoder(args.encoder_candidate,PROJECT)
        assert encoder_manifest['inputs']['mpp_revision']==PINNED_MPP
        for name,expected in encoder_manifest['inputs']['source'].items():
            assert not Path(name).is_absolute() and '..' not in Path(name).parts
            assert digest(PROJECT/name)==expected,'Stale production encoder source: '+name
        for name,expected in encoder_manifest['files'].items():
            path=args.encoder_candidate/name
            assert not Path(name).is_absolute() and '..' not in Path(name).parts
            assert path.resolve().is_relative_to(args.encoder_candidate) and digest(path)==expected
        assert encoder_manifest['files']['lib/librockchip_mpp.so.1']==manifest['files']['lib/librockchip_mpp.so.1']
    for name,expected in manifest['files'].items():
        path=candidate/name
        assert not Path(name).is_absolute() and '..' not in Path(name).parts and path.resolve().is_relative_to(candidate)
        assert digest(path)==expected
    args.output.mkdir(mode=0o700,parents=True,exist_ok=False)
    def adb(*arguments,timeout=30):
        return subprocess.check_output(['adb','-s',args.serial,*map(str,arguments)],text=True,
            stdin=subprocess.DEVNULL,timeout=timeout).replace('\r','')
    def shell(command):return checked_shell(command,lambda wrapped:adb('shell',wrapped))
    q=shlex.quote
    assert shell('uname -m').strip()=='aarch64'
    hostname=shell('hostname').strip();assert hostname.startswith('YoudaoDictionaryPen-')
    compatible=shell('cat /proc/device-tree/compatible').rstrip('\n').split('\0')
    assert not shell('pidof pen_browser browser-supervisor weston wpe-drm-minimal WPEWebProcess WPENetworkProcess || true').strip()
    actors={}
    for name in ('miniapp','CaptureFrame','rkaiq_3A_server'):
        pids=shell('pidof '+name).split();assert len(pids)==1,(name,pids)
        pid=pids[0]
        actors[pid]=shell("awk '{print $22}' /proc/"+pid+'/stat').strip()
    assert actors
    before=read_encoder_sessions(shell)
    assert not before.strip(),'An existing encoder session must not be disturbed'
    taint=shell('cat /proc/sys/kernel/tainted').strip()
    support=shell('cat /proc/mpp_service/supports-device')
    remote='/userdisk/pen-codec-probe-'+str(time.time_ns())
    result={'kind':'native-mpp-synthetic-trial','serial':args.serial,'hostname':hostname,'actors':actors,
        'compatible':compatible,'runner_sha256':digest(Path(__file__)),
        'hevc_fixture_manifest_sha256':digest(args.hevc_fixture/'fixture-manifest.json'),
        'support':support,'kernel':shell('uname -a').strip(),'taint_before':taint,
        'probe_manifest_sha256':digest(candidate/'probe-manifest.json'),'cases':[],
        'browser_accepted':False,'media_files_saved':False,'restored':False,
        'owned_remote_directory':remote}
    if encoder_manifest:
        result['encoder_manifest_sha256']=digest(args.encoder_candidate/'encoder-manifest.json')
    # Preserve recovery ownership even if a driver hang disconnects ADB.
    (args.output/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
    created=False
    try:
        available=int(shell('df -k /userdisk').splitlines()[-1].split()[3])*1024
        assert available>512*1024*1024+sum((candidate/name).stat().st_size for name in manifest['files'])
        shell('mkdir -m 700 '+q(remote));created=True
        shell('mkdir -m 700 '+q(remote+'/lib'))
        for name in ('mpp-encode-probe','lib/librockchip_mpp.so.1'):
            adb('push',candidate/name,remote+'/'+name)
            assert shell('sha256sum '+q(remote+'/'+name)).split()[0]==manifest['files'][name]
        shell('chmod 700 '+q(remote+'/mpp-encode-probe'))
        adb('push',hevc_bundle,remote+'/synthetic-hevc.bundle')
        assert shell('sha256sum '+q(remote+'/synthetic-hevc.bundle')).split()[0]==digest(hevc_bundle)
        for mode in ('h264','h265','decode-h265'):
            arguments=mode+(' '+q(remote+'/synthetic-hevc.bundle') if mode=='decode-h265' else '')
            command='env -i PATH=/usr/bin:/bin HOME='+q(remote)+' LD_LIBRARY_PATH='+q(remote+'/lib')+' timeout -k 3 25 '+q(remote+'/mpp-encode-probe')+' '+arguments+'; echo PROBE_STATUS:$?'
            text=shell(command);(args.output/(mode+'.log')).write_text(text)
            lines=text.strip().splitlines();status=int(lines[-1].removeprefix('PROBE_STATUS:'))
            rows=[json.loads(line) for line in lines if line.startswith('{"kind":"native-official-mpp-codec-probe"')]
            assert len(rows)==1,{'mode':mode,'status':status,'tail':text[-3000:]}
            row=rows[0];row['exit_code']=status;result['cases'].append(row)
            result['cases'][-1]['kernel_session_log_present']='KERNEL_SESSION rkvenc0 ' in text
            row['capability_result']=classify_case(row,mode,status,compatible,support,manifest['inputs']['mpp_revision'])
        if encoder_manifest:
            for name in ('mpp-encoder-probe','lib/libpen_mpp_encoder.so.2','lib/libpen_mpp.so.1'):
                adb('push',args.encoder_candidate/name,remote+'/'+name)
                assert shell('sha256sum '+q(remote+'/'+name)).split()[0]==encoder_manifest['files'][name]
            shell('chmod 700 '+q(remote+'/mpp-encoder-probe'))
            text=shell('env -i PATH=/usr/bin:/bin HOME='+q(remote)+' LD_LIBRARY_PATH='+q(remote+'/lib')+
                ' timeout -k 3 25 '+q(remote+'/mpp-encoder-probe')+'; echo PROBE_STATUS:$?')
            (args.output/'production-encoder.log').write_text(text)
            status=int(text.strip().splitlines()[-1].removeprefix('PROBE_STATUS:'))
            rows=[json.loads(line) for line in text.splitlines() if line.startswith('{"kind":"native-production-mpp-encoder"')]
            assert len(rows)==1,{'production_encoder_status':status,'tail':text[-3000:]}
            row=rows[0];result['production_encoder']=row
            assert status==0 and row.get('encoder_abi_version')==2 and row['passed'] and row['encoded']==row['decoded']==72 and row['cycles']==2 and row['rate_changes']==2 and row['keyframes']>=8 and row['browser_accepted'] is False,row
        result['capability_gate_completed']=True
    finally:
        try:
            if created:
                # Do not unlink a binary still mapped by a timed-out driver task.
                live=shell('for p in /proc/[0-9]*; do e=$(readlink "$p/exe" 2>/dev/null); case "$e" in '+q(remote+'/mpp-encode-probe')+'|'+q(remote+'/mpp-encoder-probe')+') echo "$p";; esac; done').strip()
                result['owned_processes_remaining']=live
                if not live:shell('rm -r '+q(remote))
            result['encoder_sessions_after']=read_encoder_sessions(shell)
            result['taint_after']=shell('cat /proc/sys/kernel/tainted').strip()
            result['restored']=not result.get('owned_processes_remaining') and result['encoder_sessions_after']==before and result['taint_after']==taint and all(
                shell("awk '{print $22}' /proc/"+pid+'/stat 2>/dev/null || true').strip()==birth for pid,birth in actors.items())
        except (OSError,subprocess.SubprocessError) as error:
            result['cleanup_error']=type(error).__name__
        (args.output/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
        assert result['restored'],'Native codec cleanup or stock actor identity changed'
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
