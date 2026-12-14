# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from gpu_fault_evidence import verify_result,remaining_kernel_faults


class FaultSequenceTests(unittest.TestCase):
    def test_actual_policy_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as directory:
            binary=Path(directory)/'fault'
            subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',str(Path(__file__).with_name('gpu_fault_sequence_test.cc')),
                '-o',str(binary)],check=True,capture_output=True,text=True,timeout=30)
            result=subprocess.run([str(binary)],capture_output=True,text=True,timeout=5,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
            self.assertEqual(result.returncode,0,result.stderr)

    def test_evidence_rejects_skipped_injection_or_unretired_context(self):
        valid=dict(initial=True,injected=True,retired=True,kernel_close_requested=True,
            arm=2,status=3,write_errno=5,contexts_created=1,programs_created=1)
        self.assertTrue(verify_result(valid)['synthetic_init_failure_verified'])
        for key,value in (('arm',3),('status',2),('write_errno',0),('contexts_created',2),('programs_created',True),
                          ('retired',False),('injected',False),('kernel_close_requested',False)):
            with self.subTest(key=key),self.assertRaises(AssertionError):verify_result(dict(valid,**{key:value}))

    def test_only_one_exact_owned_failure_is_expected_not_other_kernel_faults(self):
        trial='1'*16;expected='[ 123.456] pen-mali-'+trial+' ff320000.gpu: GPU reset failed=-5; submitted work retained'
        self.assertEqual(remaining_kernel_faults([expected],trial),[])
        for lines in ([],[expected,expected],[expected.replace('-5;','-110;')],
                      [expected.replace(trial,'2'*16)]):
            with self.assertRaises(AssertionError):remaining_kernel_faults(lines,trial)
        warning='[ 124.000] WARNING: GPU timeout'
        self.assertEqual(remaining_kernel_faults([expected,warning],trial),[warning])

    def test_actor_refuses_fault_without_diagnostic_scope_before_payload_io(self):
        done=subprocess.run(['python3',str(Path(__file__).with_name('native_gpu_owner_trial.py')),
            '--serial','MEB0400008900794','--gpu-fault-test','--runtime','/nonexistent',
            '--owner-build','/nonexistent','--output','/nonexistent'],capture_output=True,text=True,timeout=5)
        self.assertEqual(done.returncode,2,done.stderr);self.assertIn('requires --diagnostic-owner',done.stderr)


if __name__=='__main__':unittest.main()
