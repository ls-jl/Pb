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
"""Real diagnostic transaction and file/parser code; no host PM writes."""
from pathlib import Path
import os
import subprocess
import tempfile
import unittest


class PmDeviceTests(unittest.TestCase):
    def test_fault_tokens_do_not_misclassify_debug_and_ramoops_devices(self):
        import sys
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from pm_device_evidence import kernel_faults
        normal=['[1] PM: suspend debug: Waiting for 5 second(s).',
            '[1] platform fed90000.debug: calling platform_pm_suspend',
            '[1] ramoops 110000.ramoops: platform_pm_resume returned 0 after 0 usecs']
        bad=['[1] WARNING: CPU: 0 PID: 2','[1] BUG: unable to handle kernel request',
            '[1] Internal error: Oops: 96000006','[1] regulator: underflow',
            '[1] mali GPU reset failed','[1] Unbalanced enable for vdd','[1] GPU fault']
        self.assertEqual(kernel_faults(normal),[])
        self.assertEqual(kernel_faults(normal+bad),bad)

    def test_callback_evidence_is_bound_ordered_and_nonzero_errors_are_rejected(self):
        import sys
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from pm_device_evidence import verify_callbacks
        trial='a'*16;prefix='[1.0] pen-mali-'+trial+' ff320000.gpu: '
        calls=[]
        for name in ('suspend','resume'):
            function='kbase_device_'+name+'+0x0/0x98 [bifrost_kbase]'
            calls.extend((prefix+'calling '+function+' @ 123, parent: platform',
                prefix+function+' returned 0 after 100 usecs'))
        lines=calls+['[1.5] PM: suspend debug: Waiting for 5 second(s).']
        self.assertTrue(verify_callbacks(lines,trial)['driver_callbacks_verified'])
        for bad in (lines[1:],lines[:-1],lines+calls[:1],list(reversed(lines)),
                    [line.replace('returned 0','returned -16') for line in lines],
                    [line.replace(trial,'b'*16) for line in lines]):
            with self.assertRaises(AssertionError):verify_callbacks(bad,trial)

    def test_deep_evidence_requires_clock_irq_kernel_phases_and_counter_progress(self):
        import sys
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from pm_device_evidence import verify_deep_evidence
        trial='a'*16;prefix='[1.0] pen-mali-'+trial+' ff320000.gpu: '
        calls=[]
        for name in ('suspend','resume'):
            function='kbase_device_'+name+'+0x0/0x98 [bifrost_kbase]'
            calls.extend((prefix+'calling '+function+' @ 123, parent: platform',
                prefix+function+' returned 0 after 100 usecs'))
        lines=['[0] PM: suspend entry (deep)',*calls[:2],'[1] Disabling non-boot CPUs ...',
            '[2] Enabling non-boot CPUs ...',*calls[2:],'[3] PM: suspend exit']
        result=dict(attempted=True,kernel_returned=True,restored=True,rtc_fired=True,suspended_ns=13000000000)
        self.assertTrue(verify_deep_evidence(lines,trial,result,(3,0),(4,0))['physical_sleep_observed'])
        for change in ({'suspended_ns':0},{'rtc_fired':False},{'attempted':1},{'restored':False}):
            with self.assertRaises(AssertionError):verify_deep_evidence(lines,trial,dict(result,**change),(3,0),(4,0))
        with self.assertRaises(AssertionError):verify_deep_evidence(lines,trial,result,(3,0),(3,0))
        with self.assertRaises(AssertionError):verify_deep_evidence(lines+['PM: suspend debug: Waiting for 5 second(s).'],trial,result,(3,0),(4,0))

    def test_system_owned_driver_is_rejected_before_any_payload_io(self):
        actor=Path(__file__).with_name('native_gpu_owner_trial.py')
        done=subprocess.run(['python3',str(actor),'--serial','7G12000010905426',
            '--existing-only','--pm-devices-test','--runtime','/nonexistent',
            '--owner-build','/nonexistent','--output','/nonexistent'],
            capture_output=True,text=True,timeout=5)
        self.assertEqual(done.returncode,2,done.stderr)
        self.assertIn('requires this trial to own the bound driver',done.stderr)

    def test_real_transaction_and_io(self):
        here=Path(__file__).resolve().parent
        with tempfile.TemporaryDirectory(prefix='pen-pm-device-host-') as directory:
            root=Path(directory)
            environment=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:abort_on_error=1',
                UBSAN_OPTIONS='halt_on_error=1')
            fixture=root/'input';fixture.write_text('fixture\n')
            for name in ('transaction','io','rtc','deep'):
                source=here/({'rtc':'rtc_alarm_test.cc','deep':'pm_deep_transaction_test.cc'}.get(name,'pm_device_'+name+'_test.cc'))
                output=root/name
                compiled=subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
                    '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                    str(source),'-o',str(output)],capture_output=True,text=True)
                self.assertEqual(compiled.returncode,0,compiled.stderr)
                result=subprocess.run([str(output),str(fixture)],env=environment,
                    capture_output=True,text=True,timeout=5)
                self.assertEqual(result.returncode,0,result.stderr)


if __name__=='__main__':unittest.main()
