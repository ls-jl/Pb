#!/usr/bin/env python3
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
"""Collector validation only, never an RGA/device or bandwidth simulation."""
import copy
import json
import unittest
import subprocess
import tempfile
from pathlib import Path
from unittest.mock import Mock,patch
import visibility_copy_trial as trial
from visibility_copy_trial import summarize


def rows():
    out=[]
    for w,h in ((568,1210),(1210,568),(960,266)):
        for transparent in (False,True):
            out.append(dict(kind='owned_pattern',width=w,height=h,transparent=transparent,source_unchanged=True,
                all_pixel_words_equal=True,direct_scan_ns=100,direct_sync_ns=20,copy_ns=30,cached_scan_ns=5,cached_sync_ns=20))
    for i in range(12):
        out.append(dict(kind='primary_copy',round=i,width=568,height=1210,fb=125,source_pitch=2304,
            all_pixel_words_equal=True,direct_scan_ns=100,direct_sync_ns=20,import_ns=10,copy_ns=30,cached_scan_ns=5,cached_sync_ns=20,
            source_stable_samples=2,binding_and_object_stable=True,alpha_or=255))
    return out


def text(value):return 'vendor version line\n'+'\n'.join(json.dumps(row,separators=(',',':')) for row in value)


class CollectorTests(unittest.TestCase):
    def runner(self,failure=None):
        manifest={'outputs':{name:str(index+1)*64 for index,name in enumerate(('probe','librga.so.2','libdrm.so.2','RGA-headers-COPYING'))}}
        commands=[];polls=iter(('42','42',''))
        def shell(command,*unused):
            commands.append(command)
            if command.startswith('sha256sum '):return manifest['outputs'][command.rsplit('/',1)[1]]+'  file'
            if command=='/bin/timeout --help':return '--kill-after'
            if command.startswith('LD_LIBRARY_PATH='):
                if failure:raise failure
                return text(rows())
            if command=='pidof probe || true':return next(polls)
            if command.startswith('readlink '):return '/owned/probe'
            return ''
        return manifest,commands,shell

    def test_one_finite_execution_and_retirement(self):
        manifest,commands,shell=self.runner()
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory);(path/'manifest.json').write_text('{}')
            with patch.object(trial,'verify_probe',return_value=manifest),patch.object(trial.time,'sleep'):
                result=trial.run_probe(shell,Mock(),path,'/owned',path/'probe.log')
        self.assertEqual(result['outcome'],'verified')
        self.assertEqual(sum(c.startswith('LD_LIBRARY_PATH=') for c in commands),1)
        self.assertEqual(commands.count('pidof probe || true'),3)

    def test_rejected_copy_is_not_success(self):
        manifest,commands,shell=self.runner(subprocess.CalledProcessError(1,['adb'],output='rejected'))
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory);(path/'manifest.json').write_text('{}')
            with patch.object(trial,'verify_probe',return_value=manifest),patch.object(trial.time,'sleep'):
                result=trial.run_probe(shell,Mock(),path,'/owned',path/'probe.log')
            self.assertEqual((path/'probe.log').read_text(),'rejected\n')
        self.assertEqual(result['outcome'],'rejected');self.assertNotIn('summary',result)
        self.assertEqual(sum(c.startswith('LD_LIBRARY_PATH=') for c in commands),1)

    def test_observation_timeout_waits_for_same_process_without_restart(self):
        manifest,commands,shell=self.runner(subprocess.TimeoutExpired(['adb'],45))
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)
            with patch.object(trial,'verify_probe',return_value=manifest),patch.object(trial.time,'sleep'):
                with self.assertRaises(subprocess.TimeoutExpired):trial.run_probe(shell,Mock(),path,'/owned',path/'probe.log')
        self.assertEqual(sum(c.startswith('LD_LIBRARY_PATH=') for c in commands),1)
        self.assertEqual(commands.count('pidof probe || true'),3)

    def test_complete(self):
        value=summarize(text(rows()),12)
        self.assertEqual(value['copy_components']['mean_ms'],65/1e6)
        self.assertTrue(value['limits'])

    def test_missing_or_duplicate_rows(self):
        for value in (rows()[:-1],rows()+[rows()[0]],rows()[1:]):
            with self.assertRaises(AssertionError):summarize(text(value),12)
        value=rows();value[6]['round']=1
        with self.assertRaises(AssertionError):summarize(text(value),12)

    def test_invalid_evidence(self):
        cases=[(0,'source_unchanged',False),(0,'transparent',0),(1,'all_pixel_words_equal',False),
            (6,'source_pitch',2304.0),(6,'source_pitch',65540),(6,'fb',0),(6,'alpha_or',256),
            (6,'binding_and_object_stable',False),(6,'source_stable_samples',1),
            (6,'round',0.0),(6,'direct_scan_ns',True),(6,'copy_ns',0),(6,'import_ns',float('nan'))]
        for index,key,value in cases:
            with self.subTest(key=key,value=value):
                data=copy.deepcopy(rows());data[index][key]=value
                with self.assertRaises(AssertionError):summarize(text(data),12)


if __name__=='__main__':unittest.main()
