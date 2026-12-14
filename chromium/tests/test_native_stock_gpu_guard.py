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
"""Exercise the real read-only lifecycle observer at explicit device IO boundaries."""
import base64
import hashlib
import unittest
from unittest.mock import patch

from native_stock_gpu_guard import NativeStockGpuGuard, DEVICE
from gpu_module_trial import unexpected_taint


BENIGN_PM_LINES = (
    '[ 2427.817966] platform fed90000.debug: calling platform_pm_suspend+0x0/0x54 @ 2519, parent: platform',
    '[ 2427.817972] platform fed90000.debug: platform_pm_suspend+0x0/0x54 returned 0 after 0 usecs',
    '[ 2428.344376] ramoops 110000.ramoops: calling platform_pm_suspend+0x0/0x54 @ 2519, parent: platform',
    '[ 2428.344383] ramoops 110000.ramoops: platform_pm_suspend+0x0/0x54 returned 0 after 0 usecs',
    '[ 2428.344490] PM: suspend debug: Waiting for 5 second(s).',
    '[ 2433.345341] ramoops 110000.ramoops: calling platform_pm_resume+0x0/0x50 @ 2519, parent: platform',
    '[ 2433.345347] ramoops 110000.ramoops: platform_pm_resume+0x0/0x50 returned 0 after 0 usecs',
    '[ 2433.378654] platform fed90000.debug: calling platform_pm_resume+0x0/0x50 @ 2519, parent: platform',
    '[ 2433.378660] platform fed90000.debug: platform_pm_resume+0x0/0x50 returned 0 after 0 usecs',
)
REAL_KERNEL_FAULTS = (
    '[ 2427.817966] WARNING: CPU: 1 PID: 2519 at drivers/gpu/arm/example.c:42',
    '[ 2427.817966] BUG: unable to handle kernel NULL pointer dereference',
    '[ 2427.817966] Oops: 96000004 [#1] SMP',
    '[ 2427.817966] kernel BUG at drivers/gpu/arm/example.c:42!',
    '[ 2427.817966] regulator: Underflow in reference count',
    '[ 2427.817966] Unbalanced regulator_disable for vdd_gpu',
    '[ 2427.817966] GPU fault 0x0001',
    '[ 2427.817966] SError Interrupt on CPU1, code 0xbf000002',
    '[ 2427.817966] Call trace:',
    '[ 2427.817966] mali: reset failed',
    '[ 2427.817966] GPU: context creation failed',
    '[ 2427.817966] mali: probe failed with error -12',
    '[ 2427.817966] GPU: job timed out',
    '[ 2427.817966] mali: job timeout',
    '[ 2427.817966] pen-mali: driver initialization failed',
    '[ 2427.817966] mali_kbase: reference_count_underflow=1',
)


class NativeStockGuardTests(unittest.TestCase):
    def setUp(self):
        self.baseline=dict(boot='boot',taint='4096',modules='',node='',platform='77',override='(null)',dt='okay',rail='1')
        self.state=dict(boot='boot',session='a'*32,generation='2',pid='1234',birth='99',phase='ready',
            borrowed='0',uncertain='0',operation='-1',trial='0123456789abcdef')
        self.modules={name+'.ko':dict(sha256=str(index)*64,note_sha256=hashlib.sha256(name.encode()).hexdigest())
            for index,name in enumerate(('pen_gpu_power','pen_gpu_platform','bifrost_kbase'),1)}
        self.rows={'dmesg':'old\nanchor','cat /proc/1234/stat':'fake proc boundary',
            "grep -Ei 'libmali|libwpe-mali' /proc/1234/maps || true":'',
            'readlink -f '+DEVICE+'/driver/module':'/sys/module/bifrost_kbase',
            'cat '+DEVICE+'/driver_override':'pen-mali-'+self.state['trial']}
        for index,(name,pin) in enumerate(self.modules.items()):
            self.state['module'+str(index)]=':'.join((pin['sha256'],'10',str(index+20),pin['note_sha256']))
            root='/sys/module/'+name[:-3]
            self.rows['stat -c %d:%i '+root]='10:'+str(index+20)
            self.rows['base64 '+root+'/notes/.note.gnu.build-id']=base64.b64encode(name[:-3].encode()).decode()
        self.calls=[]

    def shell(self, command):
        self.calls.append(command)
        return self.rows[command]

    def guard(self):
        with patch.object(NativeStockGpuGuard,'snapshot',return_value=dict(self.baseline)):
            return NativeStockGpuGuard(self.shell,'MEB0400008900794','stock-owned-development-v1','/work')

    def owned_guard(self, taint='0'):
        self.baseline.update(taint=taint, rail='4')
        guard=self.guard()
        ack='\n'.join((self.state['session'],self.state['generation'],self.state['pid'],'gpu'))
        with patch.object(guard,'journal',return_value=dict(self.state)),patch.object(guard,'private',return_value=ack),\
                patch('native_stock_gpu_guard.proc_birth',return_value=self.state['birth']),\
                patch('native_stock_gpu_guard.pins',return_value=self.modules):
            guard.verify_active(self.state['session'],'native')
        return guard

    def terminal(self):
        return dict(self.state,phase='complete',**{'module'+str(i):pin['sha256'] for i,pin in enumerate(self.modules.values())})

    def capture(self, guard, after, terminal=None, private_state=None):
        state=self.terminal() if terminal is None else terminal
        private=self.state if private_state is None else private_state
        with patch.object(guard,'journal',return_value=state),patch.object(guard,'snapshot',return_value=after),\
                patch('native_stock_gpu_guard.pins',return_value=self.modules),\
                patch.object(guard,'private',side_effect=lambda name:private['session'] if name=='browser-session' else
                    '\n'.join((private['session'],private['generation'],private['pid'],'released'))):
            guard.capture_terminal()

    def after(self, guard, snapshot):
        with patch.object(guard,'snapshot',return_value=snapshot),patch('native_stock_gpu_guard.pins',return_value=self.modules):
            return guard.verify_after()

    def test_clean_boot_permitted_taint_is_recorded_by_both_real_guard_paths(self):
        for before,after in ((0,4096),(4096,4096),(8192,12288),(12288,12288),(1,4097)):
            with self.subTest(before=before,after=after):
                guard=self.owned_guard(str(before))
                snapshot=dict(self.baseline,taint=str(after))
                added=after & ~before
                expected=dict(before=before,after=after,added=added,added_permitted=added,
                    added_permitted_bits=[bit for bit in range(14) if added & (1 << bit)],unexpected_added=0,cleared=0)
                self.capture(guard,snapshot)
                self.assertEqual(guard.receipt['after'],snapshot)
                self.assertEqual(guard.receipt['taint_change'],expected)
                self.assertEqual(self.after(guard,snapshot)['taint_change'],expected)
                self.assertTrue(guard.receipt['owner_returned'])
                self.assertFalse(any('tainted' in call and not call.startswith('cat ') for call in self.calls))

    def test_every_other_new_bit_is_rejected_even_with_permitted_bits(self):
        for bit in (*range(64),64,127):
            if bit == 12:continue
            for method in ('capture','after'):
                with self.subTest(bit=bit,method=method):
                    guard=self.owned_guard()
                    self.capture(guard,self.baseline)
                    snapshot=dict(self.baseline,taint=str((1 << bit) | 4096))
                    with self.assertRaises(AssertionError):getattr(self,method)(guard,snapshot)
                    self.assertEqual(guard.receipt['after'],snapshot)
                    self.assertEqual(guard.receipt['taint_change']['unexpected_added'],1 << bit)
                    self.assertFalse(guard.receipt['owner_returned'])

    def test_new_unsigned_bit_is_not_expected_for_the_exact_normal_gpl_cohort(self):
        for taint in ('8192','12288'):
            for method in ('capture','after'):
                with self.subTest(taint=taint,method=method):
                    guard=self.owned_guard()
                    self.capture(guard,self.baseline)
                    snapshot=dict(self.baseline,taint=taint)
                    with self.assertRaises(AssertionError):getattr(self,method)(guard,snapshot)
                    self.assertEqual(guard.receipt['after'],snapshot)
                    self.assertEqual(guard.receipt['taint_change']['unexpected_added'],8192)

    def test_permitted_taint_requires_verified_owned_active_cohort(self):
        for active in ([],[{}],[{'journal':dict(self.state)}],[{'journal':dict(self.state,module2='foreign')}],
                       [{'journal':dict(self.state,borrowed='1')}], [{'journal':dict(self.state,uncertain='1')}]):
            for method in ('capture','after'):
                with self.subTest(active=active,method=method):
                    self.baseline['taint']='0'
                    guard=self.guard()
                    guard.receipt['active']=active
                    snapshot=dict(self.baseline,taint='4096')
                    with self.assertRaises(AssertionError):getattr(self,method)(guard,snapshot)
                    self.assertEqual(guard.receipt['after'],snapshot)

    def test_resource_differences_and_stale_terminals_still_fail_with_oot(self):
        changes=dict(boot='other',modules='bifrost_kbase retained',node='88',platform='78',override='pen-mali-other',dt='disabled',rail='5')
        for key,value in changes.items():
            for method in ('capture','after'):
                with self.subTest(resource=key,method=method):
                    guard=self.owned_guard()
                    self.capture(guard,self.baseline)
                    snapshot=dict(self.baseline,taint='4096',**{key:value})
                    with self.assertRaises(AssertionError):getattr(self,method)(guard,snapshot)
                    self.assertEqual(guard.receipt['after'],snapshot)
        for key,value in dict(boot='other',session='b'*32,generation='3',pid='1235',birth='100',trial='f'*16,
                              phase='retained',uncertain='1',operation='2',module2='still:owned').items():
            with self.subTest(terminal=key):
                guard=self.owned_guard()
                terminal=dict(self.terminal(),**{key:value})
                snapshot=dict(self.baseline,taint='4096')
                with self.assertRaises(AssertionError):self.capture(guard,snapshot,terminal,terminal)
                self.assertEqual(guard.receipt['after'],snapshot)
                self.assertIsNone(guard.receipt['terminal'])

    def test_taint_is_sticky_and_malformed_values_fail_with_after_evidence(self):
        for before,after in (('4096','0'),('12288','4096'),('1','4096'),('0','-1'),('0','bad'),('bad','4096')):
            for method in ('capture','after'):
                with self.subTest(before=before,after=after,method=method):
                    guard=self.owned_guard(before)
                    snapshot=dict(self.baseline,taint=after)
                    with self.assertRaises((AssertionError,ValueError)):getattr(self,method)(guard,snapshot)
                    self.assertEqual(guard.receipt['after'],snapshot)

    def test_existing_taint_policy_helper_is_used_without_broadening(self):
        guard=self.owned_guard()
        snapshot=dict(self.baseline,taint='4096')
        with patch('native_stock_gpu_guard.unexpected_taint',wraps=unexpected_taint) as policy:
            self.capture(guard,snapshot)
            self.after(guard,snapshot)
        self.assertEqual(policy.call_count,2)
        self.assertTrue(all(call.args==(0,4096) for call in policy.call_args_list))

    def test_permitted_taint_does_not_hide_dmesg_faults_or_lost_continuity(self):
        for line in ('WARNING: test','BUG: test','Oops: test','GPU fault','mali reset failed','Call trace:','SError'):
            with self.subTest(line=line):
                self.rows['dmesg']='old\nanchor'
                guard=self.owned_guard()
                snapshot=dict(self.baseline,taint='4096')
                self.capture(guard,snapshot)
                self.rows['dmesg']='old\nanchor\n'+line
                with self.assertRaisesRegex(AssertionError,'kernel/GPU fault'):self.after(guard,snapshot)
                self.assertEqual(guard.receipt['after'],snapshot)
                self.assertEqual(guard.receipt['new_kernel_faults'],[line])
                self.assertFalse(guard.receipt['owner_returned'])
        self.rows['dmesg']='old\nanchor'
        guard=self.owned_guard()
        snapshot=dict(self.baseline,taint='4096')
        self.capture(guard,snapshot)
        self.rows['dmesg']='unrelated log'
        with self.assertRaisesRegex(ValueError,'continuity'):self.after(guard,snapshot)
        self.assertEqual(guard.receipt['after'],snapshot)
        self.assertFalse(guard.receipt['owner_returned'])

    def test_actual_benign_pm_debug_and_ramoops_lines_are_not_fault_banners(self):
        guard=self.guard()
        self.assertEqual(guard.kernel_errors(BENIGN_PM_LINES),[])
        for line in BENIGN_PM_LINES:
            with self.subTest(line=line):self.assertEqual(guard.kernel_errors([line]),[])

    def test_real_fault_coverage_is_preserved_amid_benign_pm_messages(self):
        guard=self.guard()
        for line in REAL_KERNEL_FAULTS:
            for actual in (line,line.swapcase()):
                with self.subTest(line=actual):
                    self.assertEqual(guard.kernel_errors([*BENIGN_PM_LINES,actual]),[actual])
        # A benign component prefix must not hide a real banner later on the line.
        for prefix in ('platform fed90000.debug: ', 'ramoops 110000.ramoops: '):
            line=prefix+'WARNING: CPU: 1 PID: 2519'
            with self.subTest(prefix=prefix):self.assertEqual(guard.kernel_errors([line]),[line])

    def test_real_return_path_accepts_benign_pm_logs_but_rejects_every_real_fault(self):
        for fault in (None,*REAL_KERNEL_FAULTS):
            with self.subTest(fault=fault):
                self.rows['dmesg']='old\nanchor'
                guard=self.owned_guard()
                snapshot=dict(self.baseline,taint='4096')
                self.capture(guard,snapshot)
                self.rows['dmesg']='old\nanchor\n'+'\n'.join(BENIGN_PM_LINES)
                if fault is None:
                    result=self.after(guard,snapshot)
                    self.assertTrue(result['owner_returned'])
                    self.assertEqual(result['new_kernel_faults'],[])
                else:
                    self.rows['dmesg']+='\n'+fault
                    with self.assertRaisesRegex(AssertionError,'kernel/GPU fault'):self.after(guard,snapshot)
                    self.assertFalse(guard.receipt['owner_returned'])
                    self.assertEqual(guard.receipt['new_kernel_faults'],[fault])
                self.assertTrue(guard.receipt['kernel_log_continuity'])

    def test_wrong_role_and_foreign_gpu_are_rejected_without_mutation(self):
        with self.assertRaises(AssertionError):NativeStockGpuGuard(self.shell,'7G12000010905426','stock-owned-development-v1','/work')
        with patch.object(NativeStockGpuGuard,'snapshot',return_value=dict(self.baseline,node='89')):
            with self.assertRaises(AssertionError):NativeStockGpuGuard(self.shell,'MEA2300009007113','stock-owned-development-v1','/work')
        self.assertEqual(self.calls,[])

    def test_live_ready_requires_actual_session_process_and_three_module_identities(self):
        guard=self.guard()
        ack='\n'.join((self.state['session'],'2','1234','gpu'))
        with patch.object(guard,'journal',return_value=self.state),patch.object(guard,'private',return_value=ack),\
                patch('native_stock_gpu_guard.proc_birth',return_value='99'),patch('native_stock_gpu_guard.pins',return_value=self.modules):
            guard.verify_active(self.state['session'],'native')
            with self.assertRaises(AssertionError):guard.verify_active('b'*32,'native')
            self.rows['stat -c %d:%i /sys/module/bifrost_kbase']='10:999'
            with self.assertRaises(AssertionError):guard.verify_active(self.state['session'],'rotate90')
        self.assertEqual(len(guard.receipt['active']),1)
        self.assertFalse(any(token in call for call in self.calls for token in ('insmod','rmmod','kill ')))

    def test_unproven_terminal_must_preserve_installed_recovery_data(self):
        guard=self.guard()
        with patch.object(guard,'journal',return_value=self.state),patch.object(guard,'snapshot',return_value=self.baseline):
            with self.assertRaisesRegex(AssertionError,'preserve installed recovery'):guard.capture_terminal()
        terminal=dict(self.state,phase='complete',**{'module'+str(i):pin['sha256'] for i,pin in enumerate(self.modules.values())})
        with patch.object(guard,'journal',return_value=terminal),patch.object(guard,'snapshot',return_value=self.baseline),\
                patch.object(guard,'private',side_effect=lambda name:terminal['session'] if name=='browser-session' else '\n'.join((terminal['session'],'2','1234','released'))):
            guard.capture_terminal()
        self.assertEqual(guard.receipt['terminal'],terminal)
        guard.receipt['active'].append({'test':'observed'})
        with patch.object(guard,'snapshot',return_value=self.baseline):self.assertTrue(guard.verify_after()['owner_returned'])
        with patch.object(guard,'snapshot',return_value=dict(self.baseline,rail='2')):
            with self.assertRaises(AssertionError):guard.verify_after()


if __name__=='__main__':unittest.main()
