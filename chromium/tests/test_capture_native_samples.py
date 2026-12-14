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
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock
from capture_native_samples import CaptureNativeSamples,profile_summary


def profile():
    return dict(samples=[dict(size=1280,total=65536,stack=['0x1234','owner']),
        dict(size=4096,total=4096,stack=['<V8 Heap>'])],modules=[
            dict(name='pen_browser',uuid='fixture',baseAddress='0x1000',size=8192)])


def idle():return dict(profile=dict(samples=[],modules=[]))


class NativeSampleTests(unittest.TestCase):
    def test_stopped_collection_diagnostic_is_explicit_once_and_never_a_policy(self):
        with tempfile.TemporaryDirectory() as root:
            client=Mock();client.call.side_effect=[idle(),{},dict(profile=profile()),{},dict(profile=profile()),{}]
            sampler=CaptureNativeSamples(client,Path(root),'41','99')
            read=Mock(side_effect=[dict(heap_bytes=dict(embedderHeapUsedSize=1000)),
                dict(heap_bytes=dict(embedderHeapUsedSize=100))])
            with self.assertRaises(AssertionError):sampler.collect_stopped(read,lambda:True)
            sampler.snapshot('released')
            for state in (False,None,1):
                with self.assertRaises(AssertionError):sampler.collect_stopped(read,lambda:state)
            read.assert_not_called()
            sampler.collect_stopped(read,lambda:True)
            self.assertFalse(sampler.receipt['no_forced_gc'])
            self.assertEqual(read.call_count,2)
            self.assertTrue(sampler.receipt['collection_diagnostic']['completed'])
            self.assertFalse(sampler.receipt['collection_diagnostic']['production_accepted'])
            self.assertEqual([c.args[0] for c in client.call.call_args_list].count('HeapProfiler.collectGarbage'),1)
            self.assertIn('collected',sampler.receipt['points'])
            with self.assertRaises(AssertionError):sampler.collect_stopped(read,lambda:True)
            sampler.close()
            with self.assertRaises(AssertionError):sampler.collect_stopped(read,lambda:True)

    def test_collection_failure_is_not_retried_or_reported_as_no_forced_gc(self):
        with tempfile.TemporaryDirectory() as root:
            client=Mock();client.call.side_effect=[idle(),{},dict(profile=profile()),RuntimeError('closed target'),{}]
            sampler=CaptureNativeSamples(client,Path(root),'41','99');sampler.snapshot('released')
            with self.assertRaises(RuntimeError):sampler.collect_stopped(
                lambda:dict(heap_bytes=dict(embedderHeapUsedSize=100)),lambda:True)
            self.assertFalse(sampler.receipt['no_forced_gc'])
            self.assertFalse(sampler.receipt['collection_diagnostic']['completed'])
            with self.assertRaises(AssertionError):sampler.collect_stopped(Mock(),lambda:True)
            sampler.close();self.assertTrue(sampler.receipt['stopped'])

    def test_high_heap_checkpoint_is_once_owner_bound_and_not_a_memory_policy(self):
        with tempfile.TemporaryDirectory() as root:
            client=Mock();client.call.side_effect=[idle(),{},dict(profile=profile()),{}]
            sampler=CaptureNativeSamples(client,Path(root),'41','99')
            def sample(size=6*1024*1024,pid='41',birth='99'):
                return dict(at=125.5,resources=dict(renderer_memory=dict(pid=pid,birth=birth,
                    heap_bytes=dict(embedderHeapUsedSize=size))))
            read=Mock(return_value=dict(heap_bytes=dict(embedderHeapUsedSize=1024*1024)))
            self.assertFalse(sampler.observe_heap(sample(5*1024*1024),read))
            self.assertEqual(client.call.call_count,2);read.assert_not_called()
            for observation in (sample(pid='42'),sample(birth='100'),sample(float('nan')),sample(True)):
                with self.assertRaises(AssertionError):sampler.observe_heap(observation,read)
            self.assertTrue(sampler.observe_heap(sample(),read));read.assert_called_once_with()
            point=sampler.receipt['high_heap_observation']
            self.assertEqual(point['threshold_bytes'],6*1024*1024)
            self.assertEqual(point['observed_at'],125.5)
            self.assertTrue(point['counter_decreased_after_capture'])
            self.assertFalse(point['atomic'])
            self.assertIn('high-heap',sampler.receipt['points'])
            self.assertEqual((Path(root)/'capture-native-high-heap.json').stat().st_mode&0o777,0o600)
            self.assertFalse(sampler.observe_heap(sample(),read));self.assertEqual(client.call.call_count,3)
            sampler.close()
            with self.assertRaises(AssertionError):sampler.observe_heap(sample(),read)

    def test_high_heap_rejects_bad_time_and_keeps_snapshot_when_counter_read_fails(self):
        for at in (True,-1,float('nan'),float('inf')):
            with tempfile.TemporaryDirectory() as root:
                client=Mock();client.call.side_effect=[idle(),{}]
                sampler=CaptureNativeSamples(client,Path(root),'41','99')
                sample=dict(at=at,resources=dict(renderer_memory=dict(pid='41',birth='99',
                    heap_bytes=dict(embedderHeapUsedSize=6*1024*1024))))
                with self.assertRaises(AssertionError):sampler.observe_heap(sample,Mock())
                self.assertEqual(client.call.call_count,2)
        for value in (None,True,-1,float('nan')):
            with tempfile.TemporaryDirectory() as root:
                client=Mock();client.call.side_effect=[idle(),{},dict(profile=profile()),{}]
                sampler=CaptureNativeSamples(client,Path(root),'41','99')
                sample=dict(at=10,resources=dict(renderer_memory=dict(pid='41',birth='99',
                    heap_bytes=dict(embedderHeapUsedSize=6*1024*1024))))
                with self.assertRaises(AssertionError):sampler.observe_heap(sample,
                    lambda:dict(heap_bytes=dict(embedderHeapUsedSize=value)))
                self.assertIn('high-heap',sampler.receipt['points'])
                self.assertNotIn('high_heap_observation',sampler.receipt)
                sampler.close();self.assertTrue(sampler.receipt['stopped'])

    def test_parser_separates_synthetic_heap_and_preserves_native_stack(self):
        value=profile();row=profile_summary(value)
        self.assertEqual(row['native_samples'],1);self.assertEqual(row['synthetic_samples'],1)
        self.assertEqual(row['weighted_native_bytes'],65536)
        for fault in ('nan','bool','negative','stack','module','address','count'):
            bad=copy.deepcopy(value)
            if fault=='nan':bad['samples'][0]['total']=float('nan')
            elif fault=='bool':bad['samples'][0]['size']=True
            elif fault=='negative':bad['samples'][0]['total']=-1
            elif fault=='stack':bad['samples'][0]['stack']=[]
            elif fault=='module':bad['modules'][0]['size']=0
            elif fault=='address':bad['modules'][0]['baseAddress']='private text'
            else:bad['samples']*=9000
            with self.subTest(fault=fault),self.assertRaises(AssertionError):profile_summary(bad)

    def test_actual_sampler_is_opt_in_bounded_private_and_stops_once(self):
        with tempfile.TemporaryDirectory() as root:
            client=Mock();client.call.side_effect=[idle(),{},dict(profile=profile()),{}]
            sampler=CaptureNativeSamples(client,Path(root),'41','99');sampler.snapshot('end')
            sampler.close();sampler.close()
            self.assertEqual([call.args[0] for call in client.call.call_args_list],
                ['Memory.getAllTimeSamplingProfile','Memory.startSampling','Memory.getSamplingProfile','Memory.stopSampling'])
            self.assertEqual(client.call.call_args_list[1].args[1],dict(samplingInterval=65536,suppressRandomness=False))
            path=Path(root)/'capture-native-end.json'
            self.assertEqual(json.loads(path.read_bytes()),profile());self.assertEqual(path.stat().st_mode&0o777,0o600)
            self.assertTrue(sampler.receipt['stopped']);self.assertFalse(sampler.receipt['performance_accepted'])
            with self.assertRaises(AssertionError):sampler.snapshot('released')

    def test_failure_does_not_claim_stop_or_overwrite_and_can_retry_owned_stop(self):
        with tempfile.TemporaryDirectory() as root:
            client=Mock();client.call.return_value=idle();sampler=CaptureNativeSamples(client,Path(root),'41','99')
            path=Path(root)/'capture-native-end.json';path.write_text('retained')
            with self.assertRaises(AssertionError):sampler.snapshot('end')
            self.assertEqual(path.read_text(),'retained');self.assertEqual(client.call.call_count,2)
            client.call.side_effect=RuntimeError('stop unavailable')
            with self.assertRaises(RuntimeError):sampler.close()
            self.assertFalse(sampler.receipt['stopped']);self.assertTrue(sampler.active)
            client.call.side_effect=None;sampler.close();self.assertTrue(sampler.receipt['stopped'])
            client=Mock();client.call.return_value=idle();sampler=CaptureNativeSamples(client,Path(root),'41','99')
            bad=profile();bad['samples'][0]['stack']=[]
            client.call.return_value=dict(profile=bad)
            with self.assertRaises(AssertionError):sampler.snapshot('warm')
            self.assertEqual(json.loads((Path(root)/'capture-native-warm.json').read_bytes()),bad)
            self.assertNotIn('warm',sampler.receipt['points']);sampler.close()
            client=Mock();client.call.return_value=dict(profile=profile())
            with self.assertRaisesRegex(AssertionError,'pre-existing native sampling'):
                CaptureNativeSamples(client,Path(root),'41','99')
            self.assertEqual([call.args[0] for call in client.call.call_args_list],['Memory.getAllTimeSamplingProfile'])


if __name__=='__main__':unittest.main()
