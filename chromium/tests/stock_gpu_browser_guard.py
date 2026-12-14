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
"""Read-only browser child admission under the live stock-Mali owning actor.

This never loads/removes modules. Legacy retained-driver and Y07 system-driver
admission remain separate. The outer actor owns all kernel resource return.
"""
import base64
import hashlib
import json
import os
from pathlib import Path
import re

from gpu_module_trial import added_kernel_lines, proc_birth
from stock_mali_trial import DEVICE, MODULES, SERIALS, sha


def host_parent():
    pid = os.getppid()
    return dict(pid=pid, birth=proc_birth(Path('/proc/'+str(pid)+'/stat').read_text()))


def actor_sha():
    return sha(Path(__file__).with_name('stock_mali_trial.py'))


def validate_owner(value, serial, policy, parent):
    if serial not in SERIALS or policy != 'existing-device-only':
        raise ValueError('Stock-owned browser trial requires its explicit SKU and existing-node policy')
    token = value.get('trial', '')
    if (value.get('kind') != 'bounded-stock-mali-trial-v1' or value.get('serial') != serial or
            value.get('status') != 'bound' or not re.fullmatch('[0-9a-f]{16}', token) or
            value.get('host_owner') != parent or type(parent.get('pid')) is not int or parent['pid'] <= 1 or
            not str(parent.get('birth', '')).isdecimal() or
            value.get('remote') != '/tmp/pen-stock-mali-'+token or
            set(value.get('modules', {})) != set(MODULES) or
            not value.get('jobs') or any(job.get('state') != 'done' or job.get('code') != 0
                                       for job in value['jobs']) or
            value.get('browser_task', {}).get('state') not in ('starting', 'running')):
        raise ValueError('Missing/stale/failed parent driver ownership')
    boot = value.get('before', {}).get('boot')
    if not boot or value.get('bound', {}).get('boot') != boot:
        raise ValueError('Parent binding boot is inconsistent')


class StockGpuBrowserGuard:
    def __init__(self, shell, serial, ownership, kernel_policy):
        self.shell, self.serial, self.path, self.policy = shell, serial, Path(ownership), kernel_policy
        self.owner = self.read_owner()
        self.check_binding(self.owner)
        self.before = {name: self.identity(name) for name in MODULES}
        self.taint = shell('cat /proc/sys/kernel/tainted')
        self.kernel = shell('dmesg')
        self.receipt = dict(mode='parent_owned_stock_trial', serial=serial,
            ownership_sha256=sha(self.path), nonce=self.owner['trial'], boot_id=self.owner['before']['boot'],
            before=self.before, idle_before=self.idle(), mutates_modules=False,
            module_cycle_accepted=False, full_driver_accepted=False)

    def read_owner(self):
        if not self.path.is_file() or self.path.is_symlink():
            raise ValueError('Regular private parent receipt required')
        value = json.loads(self.path.read_text())
        validate_owner(value, self.serial, self.policy, host_parent())
        if value.get('actor_sha256') != actor_sha():
            raise ValueError('Owning actor source changed')
        required = {'mali', 'helper', 'platform', 'mali_receipt', 'helper_receipt',
                    'stock_module', 'kernel_exports', 'platform_abi'}
        if not required <= set(value.get('inputs', {})):
            raise ValueError('Driver trial lacks bound build/layout inputs')
        for row in value['inputs'].values():
            if sha(row['path']) != row['sha256']:
                raise ValueError('Parent driver input changed')
        return value

    def identity(self, name):
        root = '/sys/module/'+name
        raw = base64.b64decode(''.join(self.shell('base64 '+root+'/notes/.note.gnu.build-id').split()), validate=True)
        return dict(note=hashlib.sha256(raw).hexdigest(), inode=self.shell('stat -c %i '+root).strip(),
                    state=self.shell('cat '+root+'/initstate').strip(),
                    refs=int(self.shell('cat '+root+'/refcnt').strip()))

    def check_binding(self, value):
        shell, token = self.shell, value['trial']
        if shell('uname -m') != 'aarch64' or shell('uname -r') != '5.10.160':
            raise ValueError('Wrong device architecture/kernel')
        if shell('cat /proc/sys/kernel/random/boot_id') != value['before']['boot']:
            raise ValueError('Driver owner boot changed')
        if (shell('cat '+value['remote']+'/owner') != token or
                shell('stat -L -c %i '+DEVICE) != value.get('platform_inode') or
                shell('cat '+DEVICE+'/driver_override') != 'pen-mali-'+token or
                shell('readlink -f '+DEVICE+'/driver/module') != '/sys/module/bifrost_kbase' or
                shell('cat /sys/module/pen_gpu_platform/version') != 'guarded-platform-4' or
                shell('cat /sys/module/pen_gpu_platform/parameters/trial') != token or
                shell('cat /sys/module/bifrost_kbase/parameters/pen_platform_trial') != token):
            raise ValueError('Actual stock GPU binding/nonce differs from parent ownership')
        shell('test -c /dev/mali0')
        for name in MODULES:
            current, admitted = self.identity(name), value['modules'][name]
            if (current['note'] != admitted['note'] or current['inode'] != admitted['inode'] or
                    current['state'] != 'live' or name == 'bifrost_kbase' and current['refs'] != 0):
                raise ValueError('Actual module changed or still has a GPU client: '+name)

    def idle(self):
        # Diagnostic observations only; runtime_status is not physical DMA-stop proof.
        return (self.shell('cat '+DEVICE+'/power/runtime_status'),
                self.shell('cat '+DEVICE+'/utilisation'))

    def verify_after(self):
        owner = self.read_owner()
        for key in ('serial', 'trial', 'remote', 'host_owner', 'before', 'bound', 'modules', 'inputs'):
            if owner.get(key) != self.owner.get(key):
                raise ValueError('Driver owner changed while the browser was running')
        self.check_binding(owner)
        after = {name: self.identity(name) for name in MODULES}
        if after != self.before or self.shell('cat /proc/sys/kernel/tainted') != self.taint:
            raise ValueError('Browser left module references or new kernel taint')
        added = added_kernel_lines(self.kernel, self.shell('dmesg'))
        errors = [line for line in added if re.search(
            r'WARNING:|BUG:|Oops:|underflow|Unbalanced|GPU fault|(?:GPU|mali).*(?:timed out|timeout|reset failed)', line, re.I)]
        if errors:
            raise ValueError('New kernel/GPU fault during browser trial')
        self.receipt.update(after=after, idle_after=self.idle(), new_kernel_faults=errors, owner_preserved=True)
        return self.receipt
