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
"""Actual context/protocol implementation with a waitable host text producer."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from native_input_activity import ActivityWindow


class InputWindowTests(unittest.TestCase):
    def record(self):return dict(label='power-1',expected_power_presses=2)

    def payload(self):
        return dict(complete=True,ended_ns=20,sources=[
            dict(name='rk805 pwrkey',records=8,meaningful=4,contacts=0,keys=2,dropped=0,kind_overflow=0,
                kinds=[dict(type=1,code=116,value_class=1,count=2),dict(type=1,code=116,value_class=0,count=2)]),
            dict(name='sitronix_ts_spi',records=0,meaningful=0,contacts=0,keys=0,dropped=0,kind_overflow=0,kinds=[])])

    def window(self, root, record, payload):
        def producer(command, **kwargs):
            self.assertEqual(command[:3],['adb','-s','MEA2300009007113'])
            self.assertIn(' /dev/input/by-path/rk805-pwrkey ',command[4])
            ready=dict(ready=True,read_only=True,devices=2,monotonic_ns=10,accounting_version=2)
            source='import time;print('+repr(json.dumps(ready))+',flush=True);time.sleep(.05);print('+repr(json.dumps(payload))+',flush=True)'
            return subprocess.Popen([sys.executable,'-c',source],**kwargs)
        return ActivityWindow('MEA2300009007113','/userdisk/pen-rotation-123/input-activity',
            '/dev/input/by-path/sitronix_ts_spi','sitronix_ts_spi',root,record,popen=producer)

    def test_complete_counts_require_the_exact_sources_and_injected_key_count(self):
        with tempfile.TemporaryDirectory() as root:
            record=self.record()
            with self.window(root,record,self.payload()):pass
            self.assertEqual(record['input_activity']['state'],'complete')
            self.assertTrue(record['input_activity']['no_additional_key_or_touch'])
            self.assertEqual((Path(root)/'power-1-input-activity.err').stat().st_mode&0o777,0o600)

    def test_extra_key_or_touch_invalidates_an_otherwise_successful_trial(self):
        for source,key in ((0,'keys'),(1,'meaningful')):
            with self.subTest(source=source),tempfile.TemporaryDirectory() as root:
                record=self.record();payload=self.payload();payload['sources'][source][key]+=1
                row=payload['sources'][source]
                if source==0:
                    row['kinds'][0]['count']+=1;row['meaningful']+=1;row['records']+=2
                else:
                    row['kinds'].append(dict(type=3,code=47,value_class=-1,count=1));row['records']+=2
                with self.assertRaisesRegex(AssertionError,'Additional input'):
                    with self.window(root,record,payload):pass
                self.assertFalse(record['input_activity']['no_additional_key_or_touch'])

    def test_an_extra_key_release_is_not_hidden_by_the_press_only_counter(self):
        with tempfile.TemporaryDirectory() as root:
            record=self.record();payload=self.payload();power=payload['sources'][0]
            power['kinds'][1]['count']+=1;power['meaningful']+=1;power['records']+=2
            with self.assertRaisesRegex(AssertionError,'Additional input'):
                with self.window(root,record,payload):pass
            self.assertFalse(record['input_activity']['no_additional_key_or_touch'])

    def test_incomplete_or_inconsistent_type_accounting_is_unproven(self):
        for fault in ('overflow','missing','duplicate','wrong-total'):
            with self.subTest(fault=fault),tempfile.TemporaryDirectory() as root:
                record=self.record();payload=self.payload();power=payload['sources'][0]
                if fault=='overflow':power['kind_overflow']=1
                elif fault=='missing':del power['kinds']
                elif fault=='duplicate':power['kinds'].append(dict(power['kinds'][0]))
                else:power['kinds'][0]['count']=99
                with self.assertRaises(AssertionError):
                    with self.window(root,record,payload):pass
                self.assertEqual(record['input_activity']['state'],'unproven')

    def test_dropped_stream_or_wrong_source_cannot_be_reported_clear(self):
        for field in ('dropped','name'):
            with self.subTest(field=field),tempfile.TemporaryDirectory() as root:
                record=self.record();payload=self.payload()
                payload['sources'][1][field]=1 if field=='dropped' else 'unapproved-device'
                with self.assertRaises(AssertionError):
                    with self.window(root,record,payload):pass
                self.assertEqual(record['input_activity']['state'],'unproven')

    def test_incomplete_activity_does_not_hide_the_original_lifecycle_failure(self):
        with tempfile.TemporaryDirectory() as root:
            record=self.record();payload=self.payload();payload['complete']=False
            with self.assertRaisesRegex(RuntimeError,'original lifecycle failure'):
                with self.window(root,record,payload):raise RuntimeError('original lifecycle failure')
            self.assertEqual(record['input_activity']['state'],'unproven')


if __name__=='__main__':unittest.main()
