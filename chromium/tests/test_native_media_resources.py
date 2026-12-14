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
"""Reject incomplete resource observations; not hardware or leak acceptance."""
import copy
import subprocess
import unittest
from unittest.mock import patch
from native_media_resources import fd_counts,sample_media_memory,sample_media_resources,summarize_media_resources,owned_fd_listing


class ResourceChecks(unittest.TestCase):
    def test_descriptor_snapshot_retries_only_verified_live_entry_churn(self):
        fields=['S']+['0']*20;fields[19]='99';identity='123 (worker) '+' '.join(fields)
        count=0
        def shell(command):
            nonlocal count
            if command=='cat /proc/123/stat':return identity
            if command=='readlink /proc/123/exe':return '/owned/pen_browser'
            self.assertEqual(command,'LC_ALL=C ls -l /proc/123/fd');count+=1
            if count==1:raise subprocess.CalledProcessError(1,command,output='ls: /proc/123/fd/9: No such file or directory\n')
            return 'valid snapshot'
        with patch('native_media_resources.time.sleep'):
            self.assertEqual(owned_fd_listing(shell,'/owned','123','99'),('valid snapshot',1))
        for status,message in ((1,'ls: /proc/123/fd/9: Permission denied'),
                (2,'ls: /proc/123/fd: No such file or directory'),(1,'ls: /proc/123/fd: No such file or directory'),
                (1,'ls: /proc/124/fd/9: No such file or directory'),(1,'unknown error')):
            calls=[]
            def failed(command):
                if command=='cat /proc/123/stat':return identity
                if command=='readlink /proc/123/exe':return '/owned/pen_browser'
                calls.append(command);raise subprocess.CalledProcessError(status,command,output=message)
            with self.subTest(status=status,message=message),self.assertRaises(subprocess.CalledProcessError) as failed_read:
                owned_fd_listing(failed,'/owned','123','99')
            self.assertEqual(len(calls),1)
            self.assertEqual(failed_read.exception.pen_fd_observation,
                dict(pid='123',birth='99',attempt=0,returncode=status,output=message,truncated=False))
        count=0
        def repeated(command):
            nonlocal count
            if command=='cat /proc/123/stat':return identity
            if command=='readlink /proc/123/exe':return '/owned/pen_browser'
            count+=1;raise subprocess.CalledProcessError(1,command,output='ls: /proc/123/fd/9: No such file or directory')
        with patch('native_media_resources.time.sleep'),self.assertRaises(subprocess.CalledProcessError):
            owned_fd_listing(repeated,'/owned','123','99')
        self.assertEqual(count,3)
        listing=0
        def reused(command):
            nonlocal listing
            if command=='cat /proc/123/stat':return identity if not listing else identity.replace(' 99 ',' 100 ')
            if command=='readlink /proc/123/exe':return '/owned/pen_browser'
            listing+=1;raise subprocess.CalledProcessError(1,command,output='ls: /proc/123/fd/9: No such file or directory')
        with self.assertRaisesRegex(AssertionError,'Descriptor owner changed'):
            owned_fd_listing(reused,'/owned','123','99')
        self.assertEqual(listing,1)

    def sample(self, fds=80, dma=8, memory=300000):
        return {'gpu':{'pid':'123','birth':'99','fd_count':fds,'named_dma_buf_fds':dma,'descriptor_census':'complete'},
            'processes':{str(index):{'birth':'99','role':role} for index,role in
                enumerate(('browser','renderer','weston','supervisor','gpu'))},
            'pss_kb':memory,'swap_pss_kb':0,'system':{'MemAvailable':300000}}

    def cycles(self):
        return [{'cycle':cycle,'playing':self.sample(fds=100,dma=16),'released':self.sample()} for cycle in range(1,11)]

    def test_counts_are_fds_not_unique_buffers_and_unknown_names_are_not_guessed(self):
        raw='total 0\n'+''.join('lrwx------ 1 root root 64 Oct 15 12:00 '+str(index)+' -> '+target+'\n'
            for index,target in enumerate(('anon_inode:dmabuf','anon_inode:dmabuf','/dmabuf (deleted)',
                'anon_inode:[dmabuf]','/dev/dri/card0','/unknown','/dmabuf:','/dmabuf:decoder (deleted)')))
        self.assertEqual(fd_counts(raw),{'fd_count':8,'named_dma_buf_fds':6})
        with self.assertRaisesRegex(AssertionError,'Missing descriptor'):fd_counts('total 0\n')
        with self.assertRaisesRegex(AssertionError,'Malformed'):fd_counts(raw+raw)

    def test_fixed_warmup_and_growth_budgets(self):
        rows=self.cycles();rows[0]['released']['gpu']['fd_count']=100
        result=summarize_media_resources(rows)
        self.assertTrue(result['verified']);self.assertEqual(result['growth']['gpu_fds'],0)
        for field,value in (('fd_count',89),('named_dma_buf_fds',13)):
            failed=copy.deepcopy(rows);failed[-1]['released']['gpu'][field]=value
            with self.subTest(field=field),self.assertRaises(AssertionError):summarize_media_resources(failed)
        failed=copy.deepcopy(rows);failed[-1]['released']['swap_pss_kb']=32*1024+1
        with self.assertRaisesRegex(AssertionError,'32MiB'):summarize_media_resources(failed)
        with self.assertRaises(AssertionError):summarize_media_resources(rows[:9])
        failed=copy.deepcopy(rows);failed[-1]['cycle']=9
        with self.assertRaises(AssertionError):summarize_media_resources(failed)

    def test_memory_only_observations_cannot_certify_resource_lifecycle(self):
        for phase in ('playing','released'):
            rows=self.cycles();rows[0][phase]['gpu']['descriptor_census']='not_requested'
            with self.subTest(phase=phase),self.assertRaisesRegex(AssertionError,'complete descriptor'):
                summarize_media_resources(rows)

    def test_pid_reuse_and_non_gpu_restart_do_not_pass(self):
        for field in ('pid','birth'):
            rows=self.cycles();rows[-1]['playing']['gpu'][field]='100'
            with self.subTest(field=field),self.assertRaisesRegex(AssertionError,'GPU restarted'):
                summarize_media_resources(rows)
        rows=self.cycles();rows[-1]['released']['processes']['1']['birth']='100'
        with self.assertRaisesRegex(AssertionError,'renderer restarted'):summarize_media_resources(rows)
        rows=self.cycles()
        for row in rows:
            row['playing']['gpu']['named_dma_buf_fds']=row['released']['gpu']['named_dma_buf_fds']=0
        with self.assertRaisesRegex(AssertionError,'unknown buffers'):summarize_media_resources(rows)

    def test_live_sampling_is_owned_stable_and_headroom_guarded(self):
        root='/owned/runtime';row=self.sample()
        row['processes']={'123':{'role':'gpu','birth':'99'}}
        fields=['S']+['0']*20;fields[19]='99'
        commands={'readlink /proc/123/exe':root+'/pen_browser',
            'LC_ALL=C ls -l /proc/123/fd':'lrwx------ 1 root root 64 Oct 15 12:00 3 -> anon_inode:dmabuf',
            'cat /proc/123/stat':'123 (worker) '+' '.join(fields)}
        memory_commands={k:v for k,v in commands.items() if not k.startswith('LC_ALL=')}
        with patch('native_media_resources.sample_processes',return_value=copy.deepcopy(row)):
            memory=sample_media_memory(memory_commands.__getitem__,root)
        self.assertEqual(memory['gpu'],dict(pid='123',birth='99',descriptor_census='not_requested'))
        self.assertNotIn('fd_count',memory['gpu'])
        def observe(value):
            with patch('native_media_resources.sample_processes',return_value=value):
                return sample_media_resources(commands.__getitem__,root)
        self.assertEqual(observe(copy.deepcopy(row))['gpu']['fd_count'],1)
        for update in ({'pss_kb':640*1024+1},{'swap_pss_kb':400000},{'system':{'MemAvailable':79*1024}}):
            failed=copy.deepcopy(row);failed.update(update)
            with self.subTest(update=update),self.assertRaises(AssertionError):observe(failed)
        commands['cat /proc/123/stat']=''
        with self.assertRaisesRegex(AssertionError,'Missing process identity'):observe(copy.deepcopy(row))

    def test_native_reader_preserves_identity_and_complete_census_contract(self):
        row=self.sample();row['processes']={'123':{'role':'gpu','birth':'99'}}
        fields=['S']+['0']*20;fields[19]='99'
        values={'readlink /proc/123/exe':'/owned/pen_browser','cat /proc/123/stat':'123 (gpu) '+' '.join(fields)}
        snapshot=dict(version=1,pid=123,birth='99',complete=True,atomic=False,
            fd_count=90,named_dma_buf_fds=10,mpp_fds=1,retries=1,duration_ns=2000000)
        calls=[]
        def reader(pid,birth,exe):calls.append((pid,birth,exe));return snapshot
        with patch('native_media_resources.sample_processes',return_value=row):
            result=sample_media_resources(values.__getitem__,'/owned',reader)
        self.assertEqual(calls,[('123','99','/owned/pen_browser')])
        self.assertEqual(result['gpu']['descriptor_census'],'complete')
        self.assertEqual(result['gpu']['descriptor_method'],'native-proc-v1')
        self.assertEqual(result['gpu']['fd_count'],90)
        for update in (dict(pid=124),dict(birth='100'),dict(complete=False),dict(fd_count=0)):
            bad=dict(snapshot,**update)
            with self.subTest(update=update),patch('native_media_resources.sample_processes',return_value=row),self.assertRaises(AssertionError):
                sample_media_resources(values.__getitem__,'/owned',lambda *args:bad)


if __name__=='__main__':unittest.main()
