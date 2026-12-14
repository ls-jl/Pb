# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Read-only proof around the production native owner's real browser lifecycle."""
import base64
import configparser
import hashlib
import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gpu_owner_inputs import pins, STOCK_POLICY
from gpu_module_trial import added_kernel_lines, proc_birth, unexpected_taint

DEVICE = '/sys/bus/platform/devices/ff320000.gpu'
MODULE_QUERY = "grep -E '^(pen_gpu_power|pen_gpu_platform|bifrost_kbase|x7_gpu_dt_enable) ' /proc/modules || true"
# Exact normal GPL cohort is out-of-tree, not an unsigned-module experiment.
NORMAL_ADDED_TAINT = 1 << 12


class NativeStockGpuGuard:
    def __init__(self, shell, serial, policy, work):
        assert serial in ('MEB0400008900794', 'MEA2300009007113') and policy == STOCK_POLICY, 'Native owned GPU trial is measured Orange/Y02 only'
        self._initialize(shell,serial,work)

    def _initialize(self,shell,serial,work):
        self.shell, self.work = shell, work
        self.before = self.snapshot()
        assert not self.before['modules'] and self.before['node'] == '', 'Preserve existing GPU users/modules'
        self.kernel = shell('dmesg')
        self._active_cohort = None
        self.receipt = dict(mode='native_supervisor_owned_stock', serial=serial, before=self.before,
                            active=[], terminal=None, mutates_modules=False, full_driver_accepted=False)

    def module_pins(self):
        return pins()

    def snapshot(self):
        shell = self.shell
        return dict(boot=shell('cat /proc/sys/kernel/random/boot_id'), taint=shell('cat /proc/sys/kernel/tainted'),
            modules=shell(MODULE_QUERY), node=shell('if test -c /dev/mali0; then stat -c %i /dev/mali0; fi'),
            platform=shell('if test -d '+DEVICE+'; then stat -L -c %i '+DEVICE+'; fi'),
            override=shell('if test -f '+DEVICE+'/driver_override; then cat '+DEVICE+'/driver_override; fi'),
            dt=shell('cat /sys/firmware/devicetree/base/gpu@ff320000/status'),
            rail=shell('for d in /sys/class/regulator/regulator.*; do if test -r "$d/name" && '
                'test "$(cat "$d/name")" = vdd_cpu_npu_gpu; then cat "$d/num_users"; fi; done'))

    def private(self, name):
        path=shlex.quote(self.work+'/'+name)
        assert self.shell('stat -c %a '+path) == '600', 'Unsafe native GPU state'
        return self.shell('cat '+path)

    def journal(self):
        config=configparser.ConfigParser(interpolation=None, strict=True)
        config.read_string(self.private('gpu-owner-state'))
        return dict(config['owner'])

    def verify_active(self, session, mode):
        state=self.journal()
        assert state['boot'] == self.before['boot'] and state['session'] == session and state['phase'] == 'ready'
        assert state['borrowed'] == '0' and state['uncertain'] == '0' and state['operation'] == '-1'
        assert re.fullmatch('[1-9][0-9]*', state['pid']) and re.fullmatch('[1-9][0-9]*', state['generation'])
        assert proc_birth(self.shell('cat /proc/'+state['pid']+'/stat')) == state['birth'], 'Stale native GPU worker'
        assert not self.shell("grep -Ei 'libmali|libwpe-mali' /proc/"+state['pid']+"/maps || true"), 'Mali leaked into native ownership process'
        assert self.private('gpu-owner-ready') == '\n'.join((session,state['generation'],state['pid'],'gpu'))
        for index, (name, pin) in enumerate(self.module_pins().items()):
            root='/sys/module/'+name[:-3]
            identity=state['module'+str(index)].split(':')
            assert len(identity) == 4 and identity[0] == pin['sha256'] and identity[3] == pin['note_sha256']
            assert self.shell('stat -c %d:%i '+root) == ':'.join(identity[1:3]), 'Native module identity changed'
            raw=base64.b64decode(''.join(self.shell('base64 '+root+'/notes/.note.gnu.build-id').split()), validate=True)
            assert hashlib.sha256(raw).hexdigest() == pin['note_sha256']
        assert self.shell('readlink -f '+DEVICE+'/driver/module') == '/sys/module/bifrost_kbase'
        assert self.shell('cat '+DEVICE+'/driver_override') == 'pen-mali-'+state['trial']
        self.receipt['active'].append(dict(mode=mode, journal=state))
        self._active_cohort = dict(state)
        self.receipt['terminal'] = None
        self.receipt['owner_returned'] = False

    def record_after(self):
        self.receipt['owner_returned'] = False
        self.receipt.pop('taint_change', None)
        after = self.snapshot()
        self.receipt['after'] = after
        return after

    def owned_active(self):
        active = self.receipt['active']
        state = active[-1].get('journal') if active else None
        assert isinstance(state, dict), 'New module taint requires verified native owned cohort'
        assert state == self._active_cohort, 'Native owned cohort was not verified by this guard'
        assert state.get('boot') == self.before['boot'] and state.get('phase') == 'ready'
        assert state.get('borrowed') == '0' and state.get('uncertain') == '0' and state.get('operation') == '-1'
        for index, pin in enumerate(self.module_pins().values()):
            identity = state.get('module'+str(index), '').split(':')
            assert len(identity) == 4 and identity[0] == pin['sha256'] and identity[3] == pin['note_sha256'], 'Unverified native module cohort'
        return state

    def verify_return(self, after):
        before_raw, after_raw = self.before['taint'], after['taint']
        self.receipt['taint_change'] = dict(before=before_raw, after=after_raw)
        assert all(isinstance(value, str) and re.fullmatch('[0-9]+', value) for value in (before_raw, after_raw)), 'Malformed kernel taint'
        before_taint, after_taint = int(before_raw), int(after_raw)
        added = after_taint & ~before_taint
        unexpected = unexpected_taint(before_taint, after_taint) | (added & ~NORMAL_ADDED_TAINT)
        permitted = added & ~unexpected
        cleared = before_taint & ~after_taint
        self.receipt['taint_change'] = dict(before=before_taint, after=after_taint, added=added,
            added_permitted=permitted, added_permitted_bits=[bit for bit in range(permitted.bit_length()) if permitted & (1 << bit)],
            unexpected_added=unexpected, cleared=cleared)
        assert not unexpected and not cleared, 'Unexpected new or cleared kernel taint'
        if permitted:
            self.owned_active()
        assert {key:value for key,value in after.items() if key != 'taint'} == {
            key:value for key,value in self.before.items() if key != 'taint'}, 'Native GPU module/platform/power state not restored'

    def verify_terminal_identity(self, state):
        active = self.receipt['active']
        observed = active[-1].get('journal') if active else None
        if observed is not None:
            assert all(state.get(key) == observed.get(key) for key in
                ('boot','session','generation','pid','birth','trial')), 'Stale terminal native owner identity'
            assert all(state.get('module'+str(index)) == observed['module'+str(index)].split(':')[0]
                for index in range(3)), 'Terminal native module cohort changed'

    def capture_terminal(self):
        self.receipt['terminal'] = None
        after=self.record_after()
        self.verify_return(after)
        state=self.journal()
        assert state['phase'] == 'complete' and state['uncertain'] == '0' and state['operation'] == '-1', 'Native GPU ownership retained; preserve installed recovery state'
        assert state['boot'] == self.before['boot'] and state['session'] == self.private('browser-session'), 'Stale terminal GPU session'
        assert self.private('gpu-owner-exit') == '\n'.join((state['session'],state['generation'],state['pid'],'released'))
        assert all(':' not in state['module'+str(index)] for index in range(3)), 'Native GPU module still owned'
        self.verify_terminal_identity(state)
        self.receipt['terminal'] = state

    def verify_after(self):
        after=self.record_after()
        self.verify_return(after)
        assert not self.receipt['active'] or self.receipt['terminal'], 'Missing terminal ownership proof'
        if self.receipt['terminal']:
            self.verify_terminal_identity(self.receipt['terminal'])
        self.receipt['kernel_log_continuity'] = False
        errors=self.kernel_errors(added_kernel_lines(self.kernel,self.shell('dmesg')))
        self.receipt.update(kernel_log_continuity=True,new_kernel_faults=errors)
        assert not errors, 'New kernel/GPU fault during native browser trial'
        self.receipt.update(after=after,new_kernel_faults=errors,owner_returned=True)
        return self.receipt

    def kernel_errors(self,lines):
        # Diagnostic banners are tokens, not suffixes of debug:/ramoops:.
        # Keep the independent driver, trace and error rules intact.
        return [line for line in lines if re.search(
            r'\b(?:WARNING:|BUG:|Oops:|kernel BUG at\b)|'
            r'underflow|Unbalanced|GPU fault|SError|Call trace:|(?:GPU|mali).*(?:timed out|timeout|failed)',line,re.I)]
