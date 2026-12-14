# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Test-only admission of an explicitly retained Orange GPU; never load/unload."""
import hashlib
import json
from pathlib import Path
import re

MODULES = {
    'bifrost_kbase.ko': 'a06aeccd04f13038b4473c30dfb3073e4126354a03945a99509954cbe7e5607f',
    'x7_gpu_dt_enable.ko': '07c6e10025fa7e6e14b61a1d259c04d4b18236db485def4d6280da946934a938',
}
MODULE_QUERY = "grep -E '^(bifrost_kbase|x7_gpu_dt_enable) ' /proc/modules || true"


class RetainedGpuTrial:
    def __init__(self, shell, serial, ownership=None, kernel_policy=None):
        self.shell = shell
        self.before = shell(MODULE_QUERY)
        self.receipt = {'mode': 'no_modules', 'before': self.before}
        if ownership is None:
            assert not self.before, 'Unexpected Mali modules; preserve them and require explicit ownership admission'
            return
        assert serial == 'MEB0400008900794', 'Retained legacy GPU is measured Orange only'
        assert kernel_policy == 'existing-device-only', 'Browser must not own module load/unload'
        path = Path(ownership)
        assert path.is_file() and not path.is_symlink(), 'Regular ownership receipt required'
        raw = path.read_bytes()
        value = json.loads(raw)
        assert set(value) == {'version', 'serial', 'boot_id', 'owner', 'modules', 'policy', 'production_autoload_changed'}
        assert value['version'] == 1 and value['serial'] == serial and value['modules'] == MODULES
        assert value['production_autoload_changed'] is False
        assert value['policy'] == 'retain until reboot; do not rmmod known legacy teardown'
        assert re.fullmatch(r'explicit-user-request-\d{8}', value['owner'])
        assert re.fullmatch(r'[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}', value['boot_id'])
        assert shell('uname -m') == 'aarch64' and shell('uname -r') == '5.10.160'
        assert shell('cat /proc/sys/kernel/random/boot_id') == value['boot_id'], 'Stale boot ownership'
        assert shell('cat /sys/firmware/devicetree/base/compatible').split('\0')[0] == 'rockchip,rk3562-orange-v10'
        assert shell('test -c /dev/mali0 && echo present') == 'present'
        assert shell('readlink -f /sys/class/misc/mali0/device/driver/module') == '/sys/module/bifrost_kbase'
        assert shell('cat /sys/module/bifrost_kbase/srcversion') == '4667E398C639FBA28A919A9'
        assert shell('cat /sys/module/bifrost_kbase/version') == 'g17p0-01eac0 (UK version 11.37)'
        rows = [line.split() for line in self.before.splitlines()]
        assert len(rows) == 2 and {row[0] for row in rows} == {'bifrost_kbase', 'x7_gpu_dt_enable'}
        assert all(len(row) >= 6 and row[2] == '0' and row[4] == 'Live' for row in rows), 'Busy or malformed modules'
        taint = shell('cat /proc/sys/kernel/tainted')
        assert taint == '4096', 'Unexpected existing kernel diagnostic state'
        assert self.idle() == ('suspended', '0'), 'GPU must be idle before the trial'
        self.kernel_before = shell('dmesg')
        self.receipt.update(mode='explicit_retained_legacy', serial=serial, boot_id=value['boot_id'],
            owner=value['owner'], ownership_sha256=hashlib.sha256(raw).hexdigest(), modules=value['modules'],
            taint_before=taint, module_cycle_accepted=False)

    def idle(self):
        return (self.shell('cat /sys/devices/platform/ff320000.gpu/power/runtime_status'),
                self.shell('cat /sys/devices/platform/ff320000.gpu/utilisation'))

    def verify_after(self):
        after = self.shell(MODULE_QUERY)
        self.receipt['after'] = after
        assert after == self.before, 'Modules/refcounts changed; do not forcibly reconcile'
        if self.receipt['mode'] == 'no_modules':
            return self.receipt
        assert self.shell('cat /proc/sys/kernel/random/boot_id') == self.receipt['boot_id']
        self.receipt['taint_after'] = self.shell('cat /proc/sys/kernel/tainted')
        assert self.receipt['taint_after'] == self.receipt['taint_before'], 'New kernel taint'
        self.receipt['idle_after'] = list(self.idle())
        assert self.receipt['idle_after'] == ['suspended', '0'], 'GPU is not idle after cleanup'
        old = set(self.kernel_before.splitlines())
        new = [line for line in self.shell('dmesg').splitlines() if line not in old]
        self.receipt['new_recognized_faults'] = [line for line in new if re.search(
            r'WARNING:|BUG:|Oops:|underflow|Unbalanced|GPU fault|SError|Call trace:', line, re.I)]
        assert not self.receipt['new_recognized_faults'], 'New kernel fault'
        return self.receipt
