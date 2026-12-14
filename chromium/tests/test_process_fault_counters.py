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
import unittest

from native_process_sample import parse_sample,sample_processes,stat_identity


class FaultCounterTests(unittest.TestCase):
    def stat(self,pid=42,minor=123,major=7,birth='900'):
        fields=['S']+['0']*21
        fields[7]=str(minor);fields[8]='999';fields[9]=str(major);fields[10]='888'
        fields[11]='12';fields[12]='3';fields[19]=birth
        return str(pid)+' (worker ) with spaces) '+' '.join(fields)

    def raw(self,*,reverse=False):
        root='/owned/runtime';rows=[]
        for pid,exe,command in ((42,root+'/pen_browser',''),(43,root+'/pen_browser','--type=renderer'),(44,root+'/weston','')):
            rows.append(f'PID={pid}\nEXE={exe}\nCMD={command}\nBEFORE={self.stat(pid)}\nPss: 1024 kB\nRss: 4096 kB\n'
                f'Swap: 200 kB\nSwapPss: 100 kB\nAFTER={self.stat(pid,minor=124,major=6 if reverse else 8)}\nEND\n')
        return ''.join(rows)+'MemAvailable: 200000 kB\nSwapFree: 300000 kB\n'

    def test_optional_counters_use_process_not_child_fault_fields_and_preserve_default_schema(self):
        raw=self.stat()
        baseline=stat_identity(raw)
        self.assertEqual(baseline,dict(state='S',birth='900',ticks=15))
        self.assertEqual(stat_identity(raw,fault_counters=True),dict(baseline,minor_faults=123,major_faults=7))
        for count in (-1,'missing'):
            with self.assertRaises(AssertionError):stat_identity(self.stat(major=count),fault_counters=True)
        with self.assertRaises(AssertionError):stat_identity(raw,fault_counters=1)

    def test_snapshot_keeps_counters_separate_from_memory_and_rejects_regression(self):
        raw=self.raw();baseline=parse_sample(raw,'/owned/runtime')
        measured=parse_sample(raw,'/owned/runtime',fault_counters=True)
        self.assertEqual(measured['pss_kb'],baseline['pss_kb']);self.assertEqual(measured['swap_pss_kb'],baseline['swap_pss_kb'])
        for process in measured['processes'].values():
            self.assertEqual(process['minor_faults'],124);self.assertEqual(process['major_faults'],8)
        self.assertNotIn('major_faults',baseline['processes']['42'])
        with self.assertRaises(AssertionError):parse_sample(self.raw(reverse=True),'/owned/runtime',fault_counters=True)

    def test_same_single_read_is_used_and_unsupported_native_mode_fails_before_io(self):
        calls=[]
        def read(command):calls.append(command);return self.raw()
        measured=sample_processes(read,'/owned/runtime',fault_counters=True)
        self.assertEqual(len(calls),1);self.assertEqual(measured['processes']['43']['major_faults'],8)
        with self.assertRaises(AssertionError):sample_processes(read,'/owned/runtime',native_probe='probe',fault_counters=True)
        self.assertEqual(len(calls),1)


if __name__=='__main__':unittest.main()
