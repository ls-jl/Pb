# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from gbm_layout_trial import (SIZES, FORMATS, summarize, summarize_segments,
                              run_cleanup_checks, verify_rga_selection, digest)


def fixture():
    rows=[]
    for w,h in SIZES:
        for format in FORMATS:
            for method in range(3):
                row=dict(kind='layout_case',sequence=len(rows)+1,method=method,width=w,height=h,format=format)
                if method==0:row.update(status='allocation_rejected',errno=95)
                else:
                    pitch=(w*4+63)&~63
                    row.update(status='allocation_only' if w==1 else 'verified',pitch=pitch,planes=1,
                        modifier=0x00ffffffffffffff,export_bytes=pitch*h if w>1 else -1,
                        gpu_frames=3 if w>1 else 0,rga_copies=12 if w>1 else 0,source_y_flipped=0 if w>1 else -1)
                rows.append(row)
    rows.append(dict(kind='layout_complete',cases=36,failed=0,drm_commit=False,production_eligible=False))
    return rows


def raw(rows):return '\n'.join(json.dumps(r,separators=(',',':')) for r in rows)


class LayoutTrial(unittest.TestCase):
    def test_actual_selection_rejects_other_headers_with_candidate_verifier_mocked(self):
        # This tests only the selector; it does not certify these dummy bytes
        # as a source-built library. Hardware admission uses the real verifier.
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);(root/'lib').mkdir();(root/'rga-manifest.json').write_text('{}')
            (root/'lib/librga.so.2').write_bytes(b'not an ELF')
            headers=('im2d.h','im2d_type.h','im2d_single.h','im2d_buffer.h')
            files={'include/rga/'+header:str(i)*64 for i,header in enumerate(headers,1)}
            binding=dict(candidate=str(root),manifest_sha256=digest(root/'rga-manifest.json'),
                input_fingerprint='a'*64,library_sha256=digest(root/'lib/librga.so.2'))
            inputs={str(root/path):value for path,value in files.items()}
            inputs[str(root/'rga-manifest.json')]=binding['manifest_sha256']
            probe=dict(rga_source=binding,header_revision=None,rga_destinations=2,rga_segments=2,flags=['-I'+str(root/'include/rga')],
                outputs={'librga.so.2':binding['library_sha256']},inputs=inputs)
            import sys
            sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
            with mock.patch('rga_source.verify_candidate',return_value=dict(input_fingerprint='a'*64,files=files)):
                self.assertEqual(verify_rga_selection(probe,True),binding)
                changed=copy.deepcopy(probe);changed['flags'][0]+='-different'
                with self.assertRaises(AssertionError):verify_rga_selection(changed,True)
                changed=copy.deepcopy(probe);del changed['inputs'][str(root/'include/rga/im2d_type.h')]
                with self.assertRaisesRegex(AssertionError,'headers'):verify_rga_selection(changed,True)

    def test_library_profiles_cannot_be_silently_interchanged(self):
        self.assertIsNone(verify_rga_selection({},False))
        with self.assertRaisesRegex(AssertionError,'selection'):
            verify_rga_selection({},True)
        with self.assertRaisesRegex(AssertionError,'selection'):
            verify_rga_selection({'rga_source':{'candidate':'unreviewed'}},False)
    def test_exact_matrix_and_unsupported_allocations_are_distinct(self):
        result=summarize(raw(fixture()))
        self.assertEqual((result['verified'],result['allocation_rejected'],result['failed']),(20,12,0))
        self.assertFalse(result['production_eligible'])

    def test_two_destination_orders_require_all_twenty_four_copies(self):
        rows=fixture();rows[-1]['destinations']=2
        for row in rows[:-1]:
            if row.get('rga_copies'):row['rga_copies']*=2
        self.assertEqual(summarize(raw(rows),2)['verified'],20)
        with self.assertRaises(AssertionError):summarize(raw(rows))
        rows[7]['rga_copies']=12
        with self.assertRaises(AssertionError):summarize(raw(rows),2)

    def test_both_native_segments_are_required_in_order(self):
        rows=fixture()
        for row in rows[:-1]:
            if row.get('rga_copies'):row['rga_copies']*=2
        parts=[]
        for start,end in ((1,18),(19,36)):
            complete=dict(rows[-1],cases=18,first=start,last=end,destinations=2)
            parts.append(raw(rows[start-1:end]+[complete]))
        result=summarize_segments(parts)
        self.assertEqual((len(result['cases']),result['verified'],result['segments']),(36,20,2))
        for wrong in (parts[:1],parts[::-1],[parts[0],parts[0]], [parts[0],raw(rows[18:])]):
            with self.assertRaises(AssertionError):summarize_segments(wrong)
        changed=json.loads(parts[0].splitlines()[-1]);changed['first']=True
        with self.assertRaises(AssertionError):
            summarize('\n'.join(parts[0].splitlines()[:-1]+[json.dumps(changed,separators=(',',':'))]),2,(1,18))

    def test_real_cleanup_coordinator_runs_after_an_audit_failure(self):
        calls=[];result={}
        def fail():
            calls.append('audit');raise AssertionError('drm')
        errors=run_cleanup_checks(result,[('drm',fail),('later',lambda:calls.append('later'))],lambda:calls.append('remove'))
        self.assertEqual(calls,['audit','later','remove'])
        self.assertEqual(errors[0]['check'],'drm');self.assertFalse(result['restored'])
        self.assertEqual(result['cleanup_checks_passed'],['later'])

    def test_cleanup_failure_and_interruption_are_never_a_restore_pass(self):
        def fail():raise RuntimeError('owned process remains')
        result={};run_cleanup_checks(result,[('ok',lambda:None)],fail)
        self.assertFalse(result['restored']);self.assertEqual(result['cleanup_errors'][0]['check'],'owned_files')
        calls=[];result={}
        def interrupt():raise KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            run_cleanup_checks(result,[('interrupt',interrupt)],lambda:calls.append('remove'))
        self.assertEqual(calls,['remove']);self.assertFalse(result['restored']);self.assertTrue(result['cleanup_incomplete'])
        result={'restored':True}
        with self.assertRaises(KeyboardInterrupt):
            run_cleanup_checks(result,[('ok',lambda:None)],interrupt)
        self.assertFalse(result['restored']);self.assertTrue(result['cleanup_incomplete'])

    def test_missing_or_forged_pixel_geometry_and_completion_are_rejected(self):
        original=fixture()
        for key,value in (('method',True),('width',960),('planes',2),('modifier',1),('export_bytes',1),
                          ('gpu_frames',2),('rga_copies',11),('source_y_flipped',True),('status','unknown')):
            rows=copy.deepcopy(original);rows[7][key]=value
            with self.subTest(key=key),self.assertRaises(AssertionError):summarize(raw(rows))
        for key,value in (('failed',False),('failed',1),('drm_commit',True),('production_eligible',True)):
            rows=copy.deepcopy(original);rows[-1][key]=value
            with self.subTest(key=key),self.assertRaises(AssertionError):summarize(raw(rows))
        with self.assertRaises(AssertionError):summarize(raw(original[:-1]))

    def test_gpu_failure_is_not_renamed_success(self):
        rows=fixture();rows[7]['status']='gpu_pixels';rows[7]['gpu_frames']=0;rows[7]['rga_copies']=0
        rows[-1]['failed']=1
        result=summarize(raw(rows));self.assertEqual(result['failed'],1);self.assertFalse(result['production_eligible'])


if __name__=='__main__':unittest.main()
