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
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from native_host_resources import parse_smaps, sample_host, summarize_host_samples
from host_residency_trial import collect, drm_driver, system_memory


class HostResourceTests(unittest.TestCase):
    def segment(self, inode, path, pss=12, at=1000):
        return f'{at:x}-{at+4096:x} r-xp 00000000 b3:0c {inode} {path}\nSize: 4 kB\nRss: 20 kB\nPss: {pss} kB\nPrivate_Clean: 2 kB\nPrivate_Dirty: 1 kB\nSwapPss: 0 kB\n'

    def test_identity_not_path_counts_deleted_versions_and_filters_foreign_maps(self):
        package='/owned/8001237796221269';path=package+'/a/libs/libjsapi_browser_12345_7.so'
        raw=self.segment(5,path+' (deleted)')+self.segment(5,path+' (deleted)',at=9000)
        raw+=self.segment(6,path)+self.segment(7,'/foreign/libs/libjsapi_browser_12345_7.so')
        result=parse_smaps(raw,package)
        self.assertEqual(len(result['bridge_objects']),2)
        self.assertEqual(result['named_bridge_pss_kb'],36)
        self.assertEqual(result['host_memory_kb']['Pss'],48)
        with self.assertRaises(AssertionError):parse_smaps('',package)
        with self.assertRaises(AssertionError):parse_smaps(raw.replace('SwapPss: 0 kB\n',''),package)

    def test_residency_partitions_the_actual_parser_without_retaining_private_paths(self):
        package='/owned/8001237796221269'
        paths=('', '[heap]', '[stack:123]', '[anon:private-note]', '/memfd:secret (deleted)',
            '/dev/ashmem/private-name', '/dev/dri/card0', '/usr/lib/libsecret.so',
            '/owned/8001237796221269/a/libs/libjsapi_browser_123.so (deleted)', '/owned/8001237796221269/data/private',
            '/userdisk/secondary/miniapp/data/mini_app/pkg/other/private',
            '/private/directory/secret-name', '[vdso]')
        raw=''.join(self.segment(0 if not path or path.startswith('[') else index+1,
            path, pss=index+1, at=(index+1)*8192) for index,path in enumerate(paths))
        value=parse_smaps(raw,package,residency=True)
        detail=value['residency'];self.assertEqual(len(detail['categories']),len(paths))
        self.assertEqual(sum(row['vmas'] for row in detail['categories'].values()),len(paths))
        for field,amount in value['host_memory_kb'].items():
            self.assertEqual(sum(row['memory_kb'][field] for row in detail['categories'].values()),amount)
        self.assertEqual(len(detail['largest_mappings']),12)
        self.assertEqual(detail['largest_mappings'][0]['memory_kb']['Pss'],13)
        self.assertEqual(detail['categories']['owned_browser_bridge']['memory_kb']['Pss'],9)
        self.assertEqual(set(detail['device_nodes']),{'/dev/dri/card0'})
        for path in paths:
            if path and path!='/dev/dri/card0':self.assertNotIn(path,json.dumps(value))
        self.assertNotIn('residency',parse_smaps(raw,package))

    def test_residency_rejects_duplicate_counters_and_invalid_spans(self):
        raw=self.segment(0,'',at=8192)
        for bad in (raw.replace('Pss: 12 kB','Pss: 12 kB\nPss: 1 kB'),
                    raw.replace('2000-3000','3000-2000'),raw.replace('2000-3000','2000-2001')):
            with self.subTest(raw=bad),self.assertRaises(AssertionError):parse_smaps(bad,'/owned',residency=True)

    def test_system_pressure_requires_complete_nonduplicated_counters(self):
        raw='MemTotal: 100 kB\nMemAvailable: 50 kB\nSwapTotal: 30 kB\nSwapFree: 0 kB\n'
        self.assertEqual(system_memory(raw)['SwapFree'],0)
        for bad in ('',raw.replace('MemAvailable: 50','MemAvailable: -1'),
                    raw+'SwapFree: 0 kB\n',raw.replace('SwapFree: 0','SwapFree: 31'),
                    raw.replace('MemAvailable: 50','MemAvailable: 101')):
            with self.subTest(raw=bad),self.assertRaises(AssertionError):system_memory(bad)

    def test_device_breakdown_and_driver_identity_do_not_guess_card_one_is_gpu(self):
        raw=self.segment(5,'/dev/dri/card1',at=8192)
        value=parse_smaps(raw,'/owned',residency=True)['residency']
        self.assertEqual(value['device_nodes']['/dev/dri/card1']['memory_kb']['Pss'],12)
        calls=[]
        def shell(command):
            calls.append(command)
            self.assertIn('/sys/class/drm/card1/device/uevent',command)
            return 'DRIVER=RKNPU\nOF_NAME=npu\n'
        self.assertEqual(drm_driver(shell,'/dev/dri/card1'),'RKNPU')
        self.assertEqual(len(calls),1)
        self.assertIsNone(drm_driver(lambda command:'unavailable','/dev/dri/card1'))
        with self.assertRaises(AssertionError):
            drm_driver(lambda command:'DRIVER=a\nDRIVER=b\n','/dev/dri/card1')
        for path in ('/dev/dri/card1; echo unsafe','/dev/dri/card1/../data','/private/name'):
            with self.subTest(path=path),self.assertRaises(AssertionError):drm_driver(shell,path)
        self.assertEqual(len(calls),1)

    def test_readonly_census_refuses_a_live_browser_or_invalid_budget_before_sampling(self):
        calls=[]
        def shell(command):
            calls.append(command)
            if command=='uname -m':return 'aarch64'
            if command=='pidof miniapp':return '123'
            if command.endswith('/stat'):
                fields=['S']+['0']*20;fields[19]='99';return '123 (miniapp) '+' '.join(fields)
            if command.startswith('pidof pen_browser'):return '456'
            return ''
        with self.assertRaisesRegex(AssertionError,'already be stopped'):collect(shell,1,1)
        self.assertFalse(any('/smaps' in command for command in calls))
        calls.clear()
        with self.assertRaises(AssertionError):collect(shell,6,1)
        self.assertEqual(calls,[])

    def test_same_install_growth_fails_without_claiming_anonymous_memory_is_freed(self):
        sample=parse_smaps(self.segment(1,'/owned/8001237796221269/a/libs/libjsapi_browser_123.so'),'/owned/8001237796221269')
        sample['fd_count']=123
        rows=[copy.deepcopy(sample) for _ in range(13)]
        self.assertEqual(summarize_host_samples(rows)['post_home_bridge_objects'],1)
        rows[-1]['bridge_objects']['new']={}
        with self.assertRaises(AssertionError):summarize_host_samples(rows)

    def test_host_pid_reuse_is_not_a_valid_snapshot(self):
        calls=0
        def shell(command):
            nonlocal calls
            if command.endswith('/stat'):
                calls+=1;fields=['S']+['0']*20;fields[19]='99' if calls==1 else '100'
                return '123 (host name) '+' '.join(fields)
            if command.endswith('/smaps'):return self.segment(1,'/owned/8001237796221269/a/libs/libjsapi_browser_123.so')
            return '0\n1\n2\nFD_LIST_STATUS:0'
        with self.assertRaisesRegex(AssertionError,'Host exited, paused or changed identity'):
            sample_host(shell,'123','99','/owned/8001237796221269')

    def test_actual_sampler_counts_only_complete_successful_fd_enumeration(self):
        def run(listing):
            def shell(command):
                if command.endswith('/stat'):
                    fields=['S']+['0']*20;fields[19]='99';return '123 (miniapp) '+' '.join(fields)
                if command.endswith('/smaps'):return self.segment(1,'/owned/8001237796221269/a/libs/libjsapi_browser_123.so')
                self.assertIn('FD_LIST_STATUS',command)
                return listing
            return sample_host(shell,'123','99','/owned/8001237796221269')
        self.assertEqual(run('0\n1\n2\nFD_LIST_STATUS:0')['fd_count'],3)
        for listing in ('', '0', 'FD_LIST_STATUS:0', 'ls: Permission denied\nFD_LIST_STATUS:1',
                        '0\n1\nFD_LIST_STATUS:1', '0\n0\nFD_LIST_STATUS:0', 'garbled\nFD_LIST_STATUS:0'):
            with self.subTest(listing=listing),self.assertRaises(AssertionError):run(listing)

    def test_actual_shell_protocol_retains_partial_enumeration_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            executable=Path(directory)/'ls'
            def shell(command):
                if command.endswith('/stat'):
                    fields=['S']+['0']*20;fields[19]='99';return '123 (miniapp) '+' '.join(fields)
                if command.endswith('/smaps'):return self.segment(1,'/owned/8001237796221269/a/libs/libjsapi_browser_123.so')
                return subprocess.check_output(['/bin/sh','-c',command],text=True,
                    env=dict(os.environ,PATH=directory),timeout=5)
            for code in (0,1):
                executable.write_text("#!/bin/sh\nprintf '0\\n1\\n'\nexit "+str(code)+'\n')
                executable.chmod(0o755)
                if code:
                    with self.assertRaisesRegex(AssertionError,'Unreadable FD directory'):
                        sample_host(shell,'123','99','/owned/8001237796221269')
                else:
                    self.assertEqual(sample_host(shell,'123','99','/owned/8001237796221269')['fd_count'],2)


if __name__=='__main__':unittest.main()
