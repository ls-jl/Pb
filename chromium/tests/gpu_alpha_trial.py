# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Bounded Y07 offscreen reduction test. No browser, host capture or module ops."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import time

from miniapp_rotation_trial import read_crash_counter
from ordinary_package_trial import new_kernel_diagnostics
from remote_shell import checked_shell


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--serial', required=True)
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    bundle = args.bundle.resolve(strict=True)
    manifest = json.loads((bundle/'manifest.json').read_text())
    assert manifest['kind'] == 'owned_gpu_alpha_probe_v1'
    assert all(digest(Path(p)) == v for p,v in manifest['inputs'].items()), 'Stale component inputs'
    assert all(digest(bundle/p) == v for p,v in manifest['outputs'].items()), 'Changed component bundle'
    assert all(not Path(p).is_absolute() and '..' not in Path(p).parts for p in manifest['outputs'])
    assert set(manifest['outputs']) >= {'probe','lib/libmali.so.1','lib/libdrm.so.2','licenses/project-LICENSE'}
    q = shlex.quote
    def adb(*parts, timeout=45):
        return subprocess.check_output(['adb','-s',args.serial,*map(str,parts)],text=True,timeout=timeout).replace('\r','')
    def shell(command):
        return checked_shell(command, lambda framed: adb('shell', framed)).strip()
    assert shell('uname -m') == 'aarch64'
    compatible = shell("tr '\\000' '\\n' </proc/device-tree/compatible").splitlines()
    assert 'rockchip,rk3562-y07-v10' in compatible, 'Only measured built-in-GPU Y07 admitted by this collector'
    assert shell('test -c /dev/mali0 && echo PRESENT') == 'PRESENT'
    assert not shell('pidof pen_browser weston browser-supervisor wpe-drm-minimal WPEWebProcess WPENetworkProcess || true')
    host = shell('pidof miniapp'); assert host.isdecimal()
    birth = shell('cat /proc/'+host+'/stat').rsplit(')',1)[1].split()[19]
    boot = shell('cat /proc/sys/kernel/random/boot_id');taint = shell('cat /proc/sys/kernel/tainted')
    modules = shell('cat /proc/modules');crash = read_crash_counter(shell);dmesg = shell('dmesg')
    clients = shell('cat /sys/kernel/debug/dri/0/clients')
    assert shell('cat /sys/devices/platform/ff320000.gpu/power/runtime_status') == 'suspended'
    memory = dict(line.split(':',1) for line in shell('cat /proc/meminfo').splitlines())
    assert int(memory['MemAvailable'].split()[0]) > 128*1024
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    remote = '/userdisk/pen-gpu-alpha-'+str(time.time_ns())
    created = False;process = None
    result = dict(kind='owned_gpu_alpha_trial_v1',serial=args.serial,compatible=compatible,
        boot=boot,miniapp=host,birth=birth,manifest_sha256=digest(bundle/'manifest.json'),
        collector_sha256=digest(Path(__file__)),outcome='started',restored=False,
        browser_integration_accepted=False,physical_scanout_accepted=False)
    try:
        assert shell('mkdir -m 700 '+q(remote)+' && echo CREATED') == 'CREATED';created = True
        for name,value in manifest['outputs'].items():
            target=remote+'/'+name
            shell('mkdir -p '+q(str(Path(target).parent)))
            adb('push',bundle/name,target)
            assert shell('sha256sum '+q(target)).split()[0] == value
        shell('chmod 755 '+q(remote+'/probe'))
        (args.output/'drm-before.txt').write_text(shell('cat /sys/kernel/debug/dri/0/state'))
        with (args.output/'probe.log').open('x') as log:
            command='LD_LIBRARY_PATH='+q(remote+'/lib')+' LD_PRELOAD='+q(remote+'/lib/libpen-mali-gbm-compat.so')+' exec '+q(remote+'/probe')
            process=subprocess.Popen(['adb','-s',args.serial,'shell',command],stdout=log,stderr=subprocess.STDOUT,text=True)
            code=process.wait(timeout=45)
        text=(args.output/'probe.log').read_text()
        rows=[json.loads(line) for line in text.splitlines() if line.startswith('{')]
        result.update(exit_code=code,probe_log_sha256=digest(args.output/'probe.log'))
        assert code == 0, text[-2000:]
        assert rows[0]['kind']=='gpu_alpha_start' and 'Mali' in rows[0]['renderer']
        assert rows[-1]==dict(kind='gpu_alpha_done',success=True,cases=292,browser_accepted=False)
        jobs=rows[1:-1];assert [r['sequence'] for r in jobs]==list(range(1,293))
        assert {(r['width'],r['height']) for r in jobs}=={(16,16),(960,266),(266,960),(568,1210)}
        for r in jobs:
            assert r['source_unchanged'] and 0<=r['submit_ns']<=r['gpu_roundtrip_ns']<100000000
            expected=True if r['width']==r['height']==16 else r['pattern']%4==1
            assert r['covered'] is expected
        result.update(outcome='owned_gpu_reduction_component_passed',jobs=jobs)
    except BaseException as error:
        result.update(outcome='failed',error=str(error));raise
    finally:
        if process and process.poll() is None:
            # Native alarm is30s; allow that owner to exit before host escalation.
            process.wait(timeout=35)
        if created:
            assert not shell('for p in /proc/[0-9]*/exe; do e=$(readlink "$p" 2>/dev/null); case "$e" in '+q(remote)+'/*) echo "$p $e";; esac; done'), 'Owned probe remains'
            shell('rm -rf '+q(remote));assert shell('test ! -e '+q(remote)+' && echo ABSENT')=='ABSENT'
        for _ in range(20):
            if shell('cat /sys/devices/platform/ff320000.gpu/power/runtime_status')=='suspended':break
            time.sleep(0.1)
        (args.output/'drm-after.txt').write_text(shell('cat /sys/kernel/debug/dri/0/state'))
        result['new_kernel_diagnostics']=new_kernel_diagnostics(dmesg,shell('dmesg'))
        result['gpu_pm']=shell('cat /sys/devices/platform/ff320000.gpu/power/runtime_status')
        result['gpu_utilisation']=shell('cat /sys/devices/platform/ff320000.gpu/utilisation')
        result['restored']=(shell('cat /proc/sys/kernel/random/boot_id')==boot and shell('cat /proc/sys/kernel/tainted')==taint and
            shell('cat /proc/'+host+'/stat').rsplit(')',1)[1].split()[19]==birth and read_crash_counter(shell)==crash and
            shell('cat /proc/modules')==modules and shell('cat /sys/kernel/debug/dri/0/clients')==clients and
            result['gpu_pm']=='suspended' and result['gpu_utilisation']=='0' and not result['new_kernel_diagnostics'])
        result['limits']=['Own static buffers, not dynamic MiniApp sources, browser input arbitration or FPS.',
            'Native GL poll includes100us sleep; component timings are not Weston-loop or browser speedups.',
            'No browser installation, WPE/user data, module, kernel, refresh or memory-policy change.']
        with (args.output/'receipt.json').open('x') as stream:json.dump(result,stream,indent=2);stream.write('\n')
        assert result['restored'],result


if __name__ == '__main__':
    main()
