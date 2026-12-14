# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import copy
import unittest
from unittest.mock import patch,Mock
from native_physical_scroll import summarize_scroll,PhysicalScroll,physical_scroll_geometry,prepare_physical_scroll


class PhysicalScrollTests(unittest.TestCase):
    def test_measured_native_geometries_never_reuse_other_sku_points(self):
        for size,panel,toolbar,points in (((960,222),(960,266),44,((480,205),(480,90))),
                ((936,236),(936,280),44,((468,219),(468,90))),
                ((568,1130),(568,1210),80,((284,900),(284,500)))):
            with self.subTest(size=size):
                geometry=physical_scroll_geometry(size)
                self.assertEqual(geometry,dict(panel=panel,toolbar=toolbar,points=points))
                self.assertTrue(all(0<x<panel[0] and toolbar+32<y<panel[1]-16 for x,y in points))
        for size in ((1210,524),(568,1210),(568,1131),(960,True),(960,),()):
            with self.subTest(size=size),self.assertRaises(AssertionError):physical_scroll_geometry(size)

    def test_real_native_setup_uses_portrait_geometry_and_only_readonly_sql(self):
        from native_rotated_chrome_checks import chrome_points
        current=dict(width=568,height=1210,toolbar=80,mode='native')
        points=chrome_points(568,1210,80);log=[];queries=[];injections=[];saved=[]
        def shell(command):
            queries.append(command)
            if command.startswith('cat '):return '\n'.join(log)
            self.assertTrue(command.startswith('sqlite3 -readonly '))
            self.assertIn("SELECT value FROM meta",command)
            return ('0\n' if saved else '')+'QUERY_STATUS:0'
        def inject(kind,point):
            injections.append((kind,point))
            index=len(injections)-1
            if index<3:log.append('Pen panel='+str((2,3,4)[index])+' epoch=1')
            elif index==3:saved.append(True);log.append('Pen preference profile=1 key=toolbar_auto_hide')
        result=prepare_physical_scroll(inject,shell,'/owned test',current)
        self.assertTrue(result['changed']);self.assertEqual(result['via'],'native-appearance-toggle')
        self.assertEqual(injections,[('tap',point) for point in
            (points['buttons'][4],points['menu'][5],points['rows'][0],points['toggles'][1],points['buttons'][4])])
        self.assertEqual(injections[3],('tap',(535,200)))
        self.assertEqual(prepare_physical_scroll(inject,shell,'/owned test',current)['changed'],False)
        self.assertEqual(len(injections),5)
        for command in queries:
            self.assertNotIn('UPDATE',command);self.assertNotIn('INSERT',command)

    def test_native_setup_refuses_unknown_geometry_read_failure_and_missing_panel(self):
        for current in (dict(width=568,height=1210,toolbar=44,mode='native'),
                dict(width=568,height=1210,toolbar=80,mode='rotate180')):
            inject=Mock();shell=Mock()
            with self.subTest(current=current),self.assertRaises(AssertionError):prepare_physical_scroll(inject,shell,'/owned',current)
            inject.assert_not_called();shell.assert_not_called()
        current=dict(width=568,height=1210,toolbar=80,mode='native')
        inject=Mock()
        with self.assertRaisesRegex(AssertionError,'read failed'):
            prepare_physical_scroll(inject,lambda _: 'QUERY_STATUS:5', '/owned',current)
        inject.assert_not_called()
        with patch('native_physical_scroll.time.monotonic',side_effect=[0,11]),self.assertRaisesRegex(AssertionError,'panel missing'):
            prepare_physical_scroll(inject,lambda cmd: 'QUERY_STATUS:0' if cmd.startswith('sqlite3') else '', '/owned',current)
        self.assertEqual(inject.call_count,1)

    def sample(self,cancel=False,count=6):
        rows=[]
        for i in range(count):
            for j,kind in enumerate(('touchstart','touchmove','scroll','touchcancel' if cancel else 'touchend')):
                rows.append(dict(type=kind,id=i,timestamp=100+i*100+j*10,
                    received=104+i*100+j*10,scrollY=i*100,width=960,height=222,x=480,y=100))
        return dict(version=1,overflow=0,invalid=0,active=0,lateStarts=0,starts=count,ends=0 if cancel else count,
            cancels=count if cancel else 0,maxTouches=1,automaticScrollCalls=0,width=960,height=222,
            minY=0,maxY=500,rows=rows,scrollY=500,photoSamples=[{'x':10,'y':50}])

    def test_real_scroll_termination_is_not_assumed_to_be_pointer_up(self):
        for cancel in (False,True):
            result=summarize_scroll(self.sample(cancel),6,(960,222))
            self.assertEqual(result['dispatch']['touchmove']['p95_ms'],4)
            self.assertEqual(result['cancels'],6 if cancel else 0)

    def test_invalid_geometry_touch_stream_and_programmatic_scrolling_fail(self):
        for key,value in (('overflow',1),('active',1),('invalid',1),('maxTouches',2),
                ('automaticScrollCalls',1),('lateStarts',1),('starts',5),('height',266),('maxY',50)):
            sample=self.sample();sample[key]=value
            with self.subTest(key=key),self.assertRaises(AssertionError):summarize_scroll(sample,6,(960,222))
        sample=self.sample();sample['rows'].pop()
        with self.assertRaises(AssertionError):summarize_scroll(sample,6,(960,222))
        sample=self.sample();sample['rows'][1]['id']=99
        with self.assertRaises(AssertionError):summarize_scroll(sample,6,(960,222))
        sample=self.sample();sample['rows'][0]['received']=float('nan')
        with self.assertRaises(AssertionError):summarize_scroll(sample,6,(960,222))

    def test_dispatch_unobserved_is_not_a_fake_zero(self):
        sample=self.sample(True);sample['rows']=[r for r in sample['rows'] if r['type']!='touchmove']
        self.assertIsNone(summarize_scroll(sample,6,(960,222))['dispatch']['touchmove'])

    def test_fixed_device_swipes_have_absolute_cadence_and_readonly_oracle(self):
        calls=[];sample=self.sample(count=12);now=[0.]
        class Client:
            def call(self,method,params):
                calls.append((method,params))
                return {'result':{'value':copy.deepcopy(sample)}}
        injected=[]
        def inject(*args):injected.append(args);now[0]+=.18
        physical=PhysicalScroll(inject,Client(),(960,222))
        def wait(delay):now[0]+=delay;return False
        with patch('native_physical_scroll.time.monotonic',side_effect=lambda:now[0]),patch.object(physical.stop,'wait',side_effect=wait):
            physical.start();physical._run()
        self.assertEqual(injected[0],('short-swipe',(480,205),(480,90)))
        self.assertEqual(injected[4],('short-swipe',(480,90),(480,205)))
        self.assertEqual(len(injected),12);self.assertIsNone(physical.error)
        self.assertAlmostEqual(now[0],10.28)
        self.assertTrue(all(abs(row['began']-row['scheduled'])<.001 for row in physical.injections))
        class Finished:
            def join(self,**_):pass
            def is_alive(self):return False
        physical.worker=Finished()
        with patch('native_physical_scroll.time.sleep'):
            result=physical.finish()
        self.assertEqual(result['pixel_oracle'],'post-inertial-settle')
        self.assertTrue(all(p['expression']=='window.trustedScrollProbe()' for _,p in calls))

    def test_host_and_target_deadlines_reject_a_late_train(self):
        with patch('native_physical_scroll.time.monotonic',return_value=1) as clock:
            injected=[];physical=PhysicalScroll(lambda *args:injected.append(args),None,(960,222));physical.start()
            with self.assertRaises(AssertionError):physical.step(1000)
            clock.return_value=12.5
            with self.assertRaises(AssertionError):physical.step(0)
            self.assertEqual(injected,[])

    def test_real_worker_cancelled_before_first_gesture_cannot_inject_later(self):
        injected=[];physical=PhysicalScroll(lambda *args:injected.append(args),None,(960,222))
        physical.start();physical.step(0);physical.close()
        self.assertFalse(physical.worker.is_alive());self.assertEqual(injected,[])

    def test_missed_cadence_is_a_failure_not_a_burst_replay(self):
        physical=PhysicalScroll(lambda *_:self.fail('No late injection'),None,(960,222));physical.started=0
        with patch('native_physical_scroll.time.monotonic',return_value=5),patch.object(physical.stop,'wait',return_value=False):
            physical._run()
        self.assertIsInstance(physical.error,AssertionError);self.assertEqual(physical.gestures,0)

    def test_failed_probe_is_retained_for_the_callers_failure_receipt(self):
        sample=self.sample(count=12);sample['lateStarts']=1
        class Client:
            def call(self,*_):return {'result':{'value':sample}}
        physical=PhysicalScroll(None,Client(),(960,222));physical.gestures=12
        physical.worker=Mock();physical.worker.is_alive.return_value=False
        with patch('native_physical_scroll.time.sleep'),self.assertRaisesRegex(AssertionError,'after the measured'):
            physical.finish()
        self.assertIs(physical.last_probe,sample)


if __name__=='__main__':unittest.main()
