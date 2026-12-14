# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Production diagnostic sequence and shared identity bodies; host never resets a GPU."""
import os
import copy
import hashlib
from pathlib import Path
import subprocess
import tempfile
import unittest

from project_history_fixtures import baseline


class ResetTests(unittest.TestCase):
    def test_evidence_rejects_recreation_stale_pixels_and_unadvanced_counters(self):
        import sys
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from gpu_reset_evidence import verify_result
        valid=dict(initial=True,closed=True,reset_error=False,completed=3,contexts_created=1,programs_created=1,
            rounds=[dict(before=2*i,after=2*i+2,returned=True,drawn=True,rgba=[(i+2)*32,(i+3)*32,192-(i+1)*16,255]) for i in range(3)])
        self.assertTrue(verify_result(valid)['same_egl_context_verified'])
        for change in ({'contexts_created':2},{'programs_created':2},{'completed':True},{'closed':False},{'reset_error':True}):
            with self.assertRaises(AssertionError):verify_result(dict(valid,**change))
        for key,value in (('after',0),('drawn',False),('returned',False),('rgba',[0,0,0,255])):
            bad=copy.deepcopy(valid);bad['rounds'][0][key]=value
            with self.assertRaises(AssertionError):verify_result(bad)

    def test_actual_sequence_under_sanitizers(self):
        with tempfile.TemporaryDirectory(prefix='pen-reset-sequence-') as directory:
            output=Path(directory)/'test'
            source=Path(__file__).with_name('gpu_reset_sequence_test.cc')
            done=subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-omit-frame-pointer','-fno-pie','-no-pie',
                str(source),'-o',str(output)],capture_output=True,text=True,timeout=30)
            self.assertEqual(done.returncode,0,done.stderr)
            result=subprocess.run([str(output)],capture_output=True,text=True,timeout=5,
                env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
            self.assertEqual(result.returncode,0,result.stderr)

    def test_shared_body_move_preserves_measured_pm_identity_io(self):
        old=baseline('pm-identity')['bodies']
        new=Path(__file__).with_name('gpu_bound_identity.h').read_text()
        def body(text,anchor):
            start=text.index('{',text.index(anchor));depth=1;end=start+1
            while depth:
                depth+=(text[end]=='{')-(text[end]=='}');end+=1
            return text[start:end]
        for anchor in ('std::string read(', 'std::string birth(', 'bool publish('):
            self.assertEqual(old[anchor],hashlib.sha256(body(new,anchor).encode()).hexdigest())
        self.assertEqual(old['bool Admit() override'],hashlib.sha256(body(new,'bool matches()').encode()).hexdigest())

    def test_system_driver_is_rejected_before_payload_io(self):
        script=Path(__file__).with_name('native_gpu_owner_trial.py')
        done=subprocess.run(['python3',str(script),'--serial','7G12000010905426','--existing-only',
            '--gpu-reset-test','--runtime','/nonexistent','--owner-build','/nonexistent','--output','/nonexistent'],
            capture_output=True,text=True,timeout=5)
        self.assertEqual(done.returncode,2,done.stderr)
        self.assertIn('reset requires the owned driver',done.stderr)


if __name__=='__main__':unittest.main()
