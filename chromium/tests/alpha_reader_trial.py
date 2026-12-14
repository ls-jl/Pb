# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Bounded owned-buffer component test; never installs or starts a browser."""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import subprocess
import time

from miniapp_rotation_trial import read_crash_counter
from ordinary_package_trial import new_kernel_diagnostics
from remote_shell import checked_shell


def digest(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial',required=True)
    parser.add_argument('--bundle',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();bundle=args.bundle.resolve(strict=True)
    manifest=json.loads((bundle/'manifest.json').read_text())
    assert manifest['kind']=='cpu_alpha_reader_experiment_v2' and manifest['protocol']=='alpha-v2'
    project=Path(__file__).resolve().parents[2]
    required=('scripts/build_chromium_alpha_reader.py','chromium/platform/pen-alpha-worker.c',
        'chromium/platform/pen-alpha-wire.h','chromium/platform/pen-alpha-scan.h',
        'chromium/platform/pen-visibility-scan.h','chromium/platform/pen-copy-wire.h',
        'chromium/tests/pen-alpha-device.c')
    assert all(str(project/name) in manifest['inputs'] for name in required),'Incomplete source binding'
    assert '--target=aarch64-linux-gnu' in manifest['flags']
    assert all(digest(Path(name))==value for name,value in manifest['inputs'].items()),'Stale probe sources/toolchain'
    assert set(manifest['outputs'])=={'reader','probe','lib/libdrm.so.2','libdrm-COPYRIGHT'}
    assert all(digest(bundle/name)==value for name,value in manifest['outputs'].items()),'Changed probe outputs'
    q=shlex.quote
    def adb(*parts,timeout=45):
        return subprocess.check_output(['adb','-s',args.serial,*map(str,parts)],text=True,timeout=timeout).replace('\r','')
    def shell(command):return checked_shell(command,lambda framed:adb('shell',framed)).strip()
    assert shell('uname -m')=='aarch64'
    assert shell('hostname').startswith('YoudaoDictionaryPen-')
    compatible=shell("tr '\\000' '\\n' </proc/device-tree/compatible").splitlines()
    assert any(name in compatible for name in ('rockchip,rk3562-y07-v10','rockchip,rk3562-orange-v10'))
    assert not shell('pidof pen_browser weston browser-supervisor wpe-drm-minimal WPEWebProcess WPENetworkProcess || true')
    memory=dict(line.split(':',1) for line in shell('cat /proc/meminfo').splitlines())
    assert int(memory['MemAvailable'].split()[0])>128*1024
    host=shell('pidof miniapp');assert host.isdecimal()
    birth=shell("awk '{print $22}' /proc/"+host+'/stat')
    boot=shell('cat /proc/sys/kernel/random/boot_id');taint=shell('cat /proc/sys/kernel/tainted')
    modules=shell('cat /proc/modules');crash=read_crash_counter(shell);dmesg=shell('dmesg')
    clients=shell('cat /sys/kernel/debug/dri/0/clients')
    args.output.mkdir(mode=0o700,parents=True,exist_ok=False)
    remote='/userdisk/pen-alpha-'+str(time.time_ns());created=False;process=None
    result=dict(kind='owned_buffer_cpu_alpha_reader',outcome='started',restored=False,
        serial=args.serial,compatible=compatible,miniapp_pid=host,miniapp_birth=birth,boot=boot,
        manifest_sha256=digest(bundle/'manifest.json'),collector_sha256=digest(Path(__file__)),
        browser_integration_accepted=False,physical_scanout_accepted=False)
    try:
        assert shell('mkdir -m 700 '+q(remote)+' && echo CREATED')=='CREATED';created=True
        shell('mkdir -m 700 '+q(remote+'/lib'))
        for name,value in manifest['outputs'].items():
            adb('push',bundle/name,remote+'/'+name)
            assert shell('sha256sum '+q(remote+'/'+name)).split()[0]==value
        shell('chmod 755 '+q(remote+'/reader')+' '+q(remote+'/probe'))
        (args.output/'drm-before.txt').write_text(shell('cat /sys/kernel/debug/dri/0/state'))
        with (args.output/'probe.log').open('x') as log:
            command='LD_LIBRARY_PATH='+q(remote+'/lib')+' exec '+q(remote+'/probe')+' '+q(remote+'/reader')+' '+q(remote+'/lib')
            process=subprocess.Popen(['adb','-s',args.serial,'shell',command],stdout=log,stderr=subprocess.STDOUT,text=True)
            code=process.wait(timeout=30)
        text=(args.output/'probe.log').read_text();rows=[json.loads(line) for line in text.splitlines() if line.startswith('{')]
        assert code==0 and 'alpha probe: result=0 jobs=36 private_only=1' in text,text
        starts=[r for r in rows if r.get('kind')=='alpha_probe_start'];assert len(starts)==1
        neutral=[r for r in rows if r.get('kind')=='alpha_reader_maps']
        assert neutral==[dict(kind='alpha_reader_maps',neutral=True,mali=False,rga=False)]
        jobs=[r for r in rows if 'sequence' in r]
        assert [r['sequence'] for r in jobs]==list(range(1,37))
        shapes={(64,64),(960,266),(266,960),(568,1210)}
        assert {(r['width'],r['height']) for r in jobs}==shapes
        for shape in shapes:
            assert {(r['repeat'],r['mode']) for r in jobs if (r['width'],r['height'])==shape}=={(i,j) for i in range(3) for j in range(3)}
        for r in jobs:
            assert 0<=r['scan_ns']<=r['roundtrip_ns']<(200000000 if r['sequence']==1 else 30000000)
            assert type(r['parent_ticks']) is int and r['parent_ticks']>=0
        result.update(outcome='owned_buffer_component_passed',jobs=jobs,worker=starts[0],neutral_maps=neutral[0])
    except BaseException as error:
        result.update(outcome='failed',error=str(error));raise
    finally:
        if process and process.poll() is None:
            # Native15s alarm and worker PDEATHSIG precede this bounded30s wait.
            process.terminate();process.wait(timeout=5)
        if created:
            assert not shell('for p in /proc/[0-9]*/exe; do e=$(readlink "$p" 2>/dev/null); case "$e" in '+q(remote)+'/*) echo "$p $e";; esac; done'), 'Owned native process remains'
            shell('rm -rf '+q(remote));assert shell('test ! -e '+q(remote)+' && echo ABSENT')=='ABSENT'
        (args.output/'drm-after.txt').write_text(shell('cat /sys/kernel/debug/dri/0/state'))
        result['new_kernel_diagnostics']=new_kernel_diagnostics(dmesg,shell('dmesg'))
        result['restored']=(shell('cat /proc/sys/kernel/random/boot_id')==boot and shell('cat /proc/sys/kernel/tainted')==taint and
            shell("awk '{print $22}' /proc/"+host+'/stat')==birth and read_crash_counter(shell)==crash and
            shell('cat /proc/modules')==modules and shell('cat /sys/kernel/debug/dri/0/clients')==clients and not result['new_kernel_diagnostics'])
        result['limits']=['Own static dumb buffers only; not live MiniApp pixels, dynamic-source safety, input arbitration or browser FPS.',
            'Parent probe polling progress is not a production Weston event-loop acceptance.',
            'No default/runtime/driver, foreign app, user data, refresh or memory-policy changes.']
        (args.output/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
        assert result['restored'],result


if __name__=='__main__':main()
