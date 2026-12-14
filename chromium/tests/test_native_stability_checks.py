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
import unittest
from unittest.mock import patch

from native_stability_checks import CORE, sample_stability_resources, summarize_stability
import native_stability_checks as production
from unittest.mock import Mock


class BetweenWindowActivityTests(unittest.TestCase):
    def page(self):
        return dict(url='http://127.0.0.1:49153/rotation-seat.html?gpu=1', width=280, height=856,
            result=dict(trusted=True, clicks=['tl','tr','bl','br']),
            targets=[dict(id='tl',x=12,y=12,width=64,height=52)])

    def test_real_fixture_ack_is_required_and_activity_is_outside_the_window(self):
        before=self.page();after=copy.deepcopy(before);after['result']['clicks'].append('tl')
        read=Mock(side_effect=[before,after]);inject=Mock()
        observed=production.between_window_activity(read,inject,before['url'],80)
        inject.assert_called_once_with('tap',(44.0,118.0))
        self.assertEqual(observed['phase'],'between_windows_only')
        self.assertTrue(observed['trusted'])
        self.assertEqual((observed['before_clicks'],observed['after_clicks']),(4,5))

    def test_foreign_untrusted_missing_or_offscreen_target_is_never_tapped(self):
        for change in ('url','trusted','target','offscreen','overflow'):
            before=self.page();inject=Mock()
            if change=='url':before['url']='http://foreign/'
            elif change=='trusted':before['result']['trusted']=False
            elif change=='target':before['targets']=[]
            elif change=='offscreen':before['targets'][0]['x']=300
            elif change=='overflow':before['result']['clicks']=['tl']*100
            with self.subTest(change=change),self.assertRaises(AssertionError):
                production.between_window_activity(lambda:before,inject,self.page()['url'],80)
            inject.assert_not_called()

    def test_failed_authority_or_wrong_ack_is_not_retried(self):
        before=self.page();inject=Mock(side_effect=AssertionError('Host has not admitted this session'))
        with self.assertRaisesRegex(AssertionError,'Host has not admitted'):
            production.between_window_activity(lambda:before,inject,before['url'],80)
        self.assertEqual(inject.call_count,1)
        for change in ('no-click','duplicate','untrusted','url','viewport'):
            after=copy.deepcopy(before);after['result']['clicks'].append('tl')
            if change=='no-click':after=copy.deepcopy(before)
            elif change=='duplicate':after['result']['clicks'].append('tl')
            elif change=='untrusted':after['result']['trusted']=False
            elif change=='url':after['url']='http://foreign/'
            elif change=='viewport':after['height']-=44
            inject=Mock()
            with self.subTest(change=change),self.assertRaises(AssertionError):
                production.between_window_activity(Mock(side_effect=[before,after]),inject,before['url'],80)
            self.assertEqual(inject.call_count,1)

def sample(at):
    processes={str(index+1):{'role':role,'birth':'99'} for index,role in enumerate(CORE)}
    return {'at':at,'pss_kb':200000,'swap_pss_kb':0,'system':{'MemAvailable':300000},'processes':processes,
        'descriptors':{pid:{'role':p['role'],'birth':p['birth'],'fd_count':20,'named_dma_buf_fds':2,'descriptor_census':'complete'} for pid,p in processes.items()}}

def fixture():
    trials=[{'round':i,'sampling':'full','result':{'elapsedMs':60000,'workload':{'durationMs':60000}},
        'samples':[sample(i*70+tick) for tick in range(0,60,2)]} for i in range(15)]
    released=[{'round':i,'resources':sample(i*70+65)} for i in range(15)]
    return trials,released

class StabilityTests(unittest.TestCase):
    def test_full_duration_fixed_warmup_and_optional_gpu_cohort(self):
        trials,released=fixture()
        released[0]['resources']['pss_kb']=400000
        result=summarize_stability(trials,released)
        self.assertEqual(result['active_seconds'],900)
        self.assertEqual(result['released_memory_growth_kb'],0)
        self.assertEqual(result['peak_pss_swap_pss_kb'],400000)
        for row in [s for t in trials for s in t['samples']]+[s['resources'] for s in released]:
            row['processes'].pop('5');row['descriptors'].pop('5')
        self.assertNotIn('gpu',summarize_stability(trials,released)['released_growth'])

    def test_incomplete_stale_sparse_or_instrumented_windows_fail(self):
        for change in ('missing','order','short','edges','trace','sparse','gap','coverage','pressure','restart','fd-missing','fd-partial','fd-growth','dma-growth','memory-growth'):
            trials,released=fixture()
            if change=='missing':trials.pop()
            elif change=='order':released[-1]['round']=0
            elif change=='short':trials[0]['result']['elapsedMs']=59000
            elif change=='edges':trials[0]['sampling']='edges'
            elif change=='trace':trials[0]['frame_trace']={'diagnostic':True}
            elif change=='sparse':trials[0]['samples']=trials[0]['samples'][:10]
            elif change=='gap':trials[0]['samples'][10]['at']+=4
            elif change=='coverage':
                for i,s in enumerate(trials[0]['samples']):s['at']=i
            elif change=='pressure':trials[0]['samples'][0]['system']['MemAvailable']=1
            elif change=='restart':released[4]['resources']['processes']['3']['birth']='100'
            elif change=='fd-missing':released[4]['resources']['descriptors'].pop('1')
            elif change=='fd-partial':released[4]['resources']['descriptors']['1']['descriptor_census']='not_requested'
            elif change=='fd-growth':released[-1]['resources']['descriptors']['1']['fd_count']+=9
            elif change=='dma-growth':released[-1]['resources']['descriptors']['5']['named_dma_buf_fds']+=5
            elif change=='memory-growth':released[3]['resources']['pss_kb']+=33*1024
            with self.subTest(change=change),self.assertRaises(AssertionError):summarize_stability(trials,released)

    def test_actual_fd_decoder_and_identity_checks_at_io_boundary(self):
        row=sample(0);row.pop('descriptors')
        stat='9 (owned worker) '+' '.join(['S']+['0']*18+['99'])
        def shell(command):
            if command.startswith('ls -l '):return 'x 1 owner owner 0 date 0 -> /dev/null\nx 1 owner owner 0 date 1 -> /dmabuf:owned'
            if command.startswith('cat /proc/'):return stat
            if command.startswith('readlink '):
                pid=command.split('/')[2]
                return '/owned/'+{'weston':'weston','supervisor':'browser-supervisor'}.get(row['processes'][pid]['role'],'pen_browser')
            raise AssertionError(command)
        with patch('native_stability_checks.sample_processes',return_value=row):
            result=sample_stability_resources(shell,'/owned')
        self.assertEqual(len(result['descriptors']),5)
        self.assertTrue(all(d['fd_count']==2 and d['named_dma_buf_fds']==1 for d in result['descriptors'].values()))
        for replacement in ('/foreign/pen_browser',''):
            with patch('native_stability_checks.sample_processes',return_value=copy.deepcopy(row)):
                with self.assertRaises(AssertionError):sample_stability_resources(lambda c:replacement if c.startswith('readlink ') else shell(c),'/owned')

    def test_native_reader_validates_every_role_and_never_falls_back_to_shell_listing(self):
        row=sample(0);row.pop('descriptors');calls=[]
        stat='9 (worker) '+' '.join(['S']+['0']*18+['99'])
        def shell(command):
            if command.startswith('cat /proc/'):return stat
            if command.startswith('readlink '):
                pid=command.split('/')[2];role=row['processes'][pid]['role']
                return '/owned/'+{'weston':'weston','supervisor':'browser-supervisor'}.get(role,'pen_browser')
            self.fail('Unexpected shell FD listing: '+command)
        def reader(pid,birth,exe):
            calls.append((pid,birth,exe))
            return dict(version=1,pid=int(pid),birth=birth,complete=True,atomic=False,
                fd_count=20,named_dma_buf_fds=2,mpp_fds=0,retries=0,duration_ns=1000000)
        with patch('native_stability_checks.sample_processes',return_value=row):
            result=sample_stability_resources(shell,'/owned',reader)
        self.assertEqual(len(calls),5)
        self.assertEqual({exe for _,_,exe in calls},{'/owned/pen_browser','/owned/weston','/owned/browser-supervisor'})
        self.assertTrue(all(p['descriptor_census']=='complete' and p['descriptor_method']=='native-proc-v1'
            for p in result['descriptors'].values()))
        def wrong(pid,birth,exe):return dict(reader(pid,birth,exe),complete=False)
        with patch('native_stability_checks.sample_processes',return_value=row),self.assertRaises(AssertionError):
            sample_stability_resources(shell,'/owned',wrong)

if __name__=='__main__':unittest.main()
