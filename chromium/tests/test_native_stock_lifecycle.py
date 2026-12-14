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
"""Execute the lifecycle diagnostic with explicit device/clock/observer IO fakes."""
import json
import ast
import copy
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace

import miniapp_rotation_trial

from native_stock_lifecycle import run_checks, processes, PROCESS_QUERY, POWER, APP


class DeviceIO:
    def __init__(self):
        self.counter = 1; self.now = 0.; self.awake = True; self.running = True
        self.session = '%032x' % self.counter; self.log = 'session start\n'
        self.current = dict(mode='native', session=self.session)
        self.calls = []; self.observed = []; self.fail_sleep_reply = False
        self.ignore_stop = False; self.stale_wake = False; self.bad_exit = False
        self.early_restart = False
        self.retained = False; self.receipt = {}; self.before = {'boot':'same', 'modules':''}

    def stop(self):
        if self.ignore_stop:return
        self.running = False
        self.log += 'browser database barrier and storage callbacks completed\n'
        self.log += 'Pen exit receipt: '+json.dumps(dict(session=self.session,reason='host_stop',code=143,
            shutdown='timeout' if self.bad_exit else 'orderly'))+'\n'

    def start(self):
        self.running = True; self.counter += 1
        self.session = '%032x' % self.counter; self.log = 'session start\n'

    def shell(self, command):
        self.calls.append(command)
        if command == PROCESS_QUERY:return 'PEN_STOCK_LIFECYCLE_PIDS='+('111' if self.running else '')
        if command == 'cat '+POWER:return '0' if self.awake else '4'
        if '/display-key ' in command:
            asleep = command.endswith(' --sleep'); was_awake = self.awake
            self.awake = not asleep
            if asleep:
                self.stop()
                if self.early_restart:self.start()
                if self.fail_sleep_reply:raise RuntimeError('sleep reply lost after transition')
            elif not was_awake and not self.running:self.start()
            changed = was_awake == asleep
            return json.dumps(dict(key_events=2,released=True,**{'asleep' if asleep else 'awake':True}) if changed else
                dict(key_events=0,**{'already_asleep' if asleep else 'already_awake':True}))
        if command == 'cat /work/chromium.log':return self.log
        if command == 'cat /work/browser-session':return self.session
        if command == 'miniapp_cli start 8080222437664451 index':self.stop();return '{"ret":0}'
        if command == 'miniapp_cli start '+APP+' browser':return '{"ret":0}'
        if command == 'miniapp_cli start '+APP+' frame':self.start();return '{"ret":0}'
        raise AssertionError('Unexpected IO: '+command)

    def wait(self, seconds):self.now += seconds

    def snapshot(self):return dict(self.before,modules='owned' if self.running else '')

    def capture_terminal(self):
        if self.retained:raise AssertionError('retained kernel ownership')
        assert not self.running
        self.receipt['terminal'] = dict(phase='complete',session=self.session)

    def ready(self, mode, previous):
        assert mode == 'native' and previous == self.current['session'] and self.running
        if not self.stale_wake:self.current['session'] = self.session
        return 1.

    def check(self, mode, seconds, label):self.observed.append((mode,seconds,label,self.current['session']))


class LifecycleTests(unittest.TestCase):
    def run_case(self, io, directory, power=3, home=10):
        evidence = {}
        result = run_checks(io.shell,'/work',io.current,evidence,guard=io,
            tool='/userdisk/pen-rotation-123/display-key',profile='y02',home='8080222437664451',
            wait_ready=io.ready,check=io.check,output=directory,power_rounds=power,home_rounds=home,
            clock=lambda:io.now,sleep=io.wait)
        return result

    def test_real_coordinator_observes_natural_wake_and_ten_distinct_home_restarts(self):
        with tempfile.TemporaryDirectory() as directory:
            io=DeviceIO();result=self.run_case(io,directory)
            self.assertTrue(result['completed']);self.assertEqual(len(set(result['sessions'])),14)
            self.assertEqual(len(result['power_cycles']),3);self.assertEqual(len(result['home_cycles']),10)
            self.assertEqual(len(io.observed),13)
            self.assertEqual(io.calls.count('miniapp_cli start '+APP+' frame'),10)
            self.assertEqual(sum(len(row['off_samples']) for row in result['power_cycles']),9)
            self.assertTrue(all(row['verified'] and row['terminal']['phase']=='complete'
                for row in result['power_cycles']+result['home_cycles']))
            self.assertEqual(result['test_agent_signals'],0);self.assertFalse(result['bound_driver_system_suspend_accepted'])
            self.assertEqual(json.loads((Path(directory)/'native-stock-lifecycle.json').read_text()),result)
            self.assertFalse(any(token in command for command in io.calls for token in ('insmod','rmmod','kill ','echo mem')))

    def test_missing_process_observation_is_not_success(self):
        for text in ('','111','PEN_STOCK_LIFECYCLE_PIDS=1','PEN_STOCK_LIFECYCLE_PIDS=22 22'):
            with self.subTest(text=text),self.assertRaises(AssertionError):processes(lambda _:text)

    def test_pending_owner_blocks_restart_and_restores_display(self):
        with tempfile.TemporaryDirectory() as directory:
            io=DeviceIO();io.ignore_stop=True
            with self.assertRaisesRegex(AssertionError,'do not force removal'):self.run_case(io,directory,power=1,home=0)
            self.assertTrue(io.awake);self.assertFalse(io.observed)
            self.assertFalse(any(command.startswith('miniapp_cli') for command in io.calls))
            record=json.loads((Path(directory)/'native-stock-lifecycle.json').read_text())
            self.assertFalse(record['completed']);self.assertIn('error',record)

    def test_lost_sleep_reply_restores_without_manual_browser_start(self):
        with tempfile.TemporaryDirectory() as directory:
            io=DeviceIO();io.fail_sleep_reply=True
            with self.assertRaisesRegex(RuntimeError,'reply lost'):self.run_case(io,directory,power=1,home=0)
            self.assertTrue(io.awake);self.assertFalse(io.observed)
            self.assertFalse(any(command.startswith('miniapp_cli') for command in io.calls))

    def test_stale_wake_session_never_counts_as_a_verified_round(self):
        with tempfile.TemporaryDirectory() as directory:
            io=DeviceIO();io.stale_wake=True
            with self.assertRaisesRegex(AssertionError,'Stale lifecycle'):self.run_case(io,directory,power=1,home=0)
            self.assertTrue(io.awake);self.assertFalse(io.observed)

    def test_new_background_session_is_not_misreported_as_a_stuck_old_owner(self):
        with tempfile.TemporaryDirectory() as directory:
            io=DeviceIO();io.early_restart=True
            with self.assertRaisesRegex(AssertionError,'not proof of an old-owner leak'):
                self.run_case(io,directory,power=1,home=0)
            result=json.loads((Path(directory)/'native-stock-lifecycle.json').read_text())
            self.assertIn('unexpected_session',result['power_cycles'][0])
            self.assertFalse(io.observed);self.assertTrue(io.awake)

    def test_unorderly_or_unreleased_exit_never_launches_the_next_session(self):
        for field in ('bad_exit','retained'):
            with self.subTest(field=field),tempfile.TemporaryDirectory() as directory:
                io=DeviceIO();setattr(io,field,True)
                with self.assertRaises(AssertionError):self.run_case(io,directory,power=0,home=1)
                self.assertFalse(io.observed)
                self.assertNotIn('miniapp_cli start '+APP+' frame',io.calls)

    def test_cli_scopes_lifecycle_to_the_measured_native_owner_before_device_io(self):
        source=Path(__file__).with_name('miniapp_rotation_trial.py')
        command=[sys.executable,str(source),'--serial','MEA2300009007113','--archive','/missing.amr',
            '--output','/unused','--device-profile','y02','--gpu-actions','--native-stock-gpu',
            '--fixture-directory','/missing','--native-stock-power-rounds','3','--native-stock-home-rounds','10']
        result=subprocess.run(command,text=True,capture_output=True,timeout=5)
        self.assertNotEqual(result.returncode,0)
        self.assertNotIn('unrecognized arguments',result.stderr)
        self.assertIn('package-receipt.json',result.stderr)
        unowned=[value for value in command if value!='--native-stock-gpu']
        result=subprocess.run(unowned,text=True,capture_output=True,timeout=5)
        self.assertIn('Native lifecycle requires explicit stock GPU ownership',result.stderr)

    def test_passive_power_case_is_separately_scoped_before_device_io(self):
        source=Path(__file__).with_name('miniapp_rotation_trial.py')
        command=[sys.executable,str(source),'--serial','MEA2300009007113','--archive','/missing.amr',
            '--output','/unused','--device-profile','y02','--gpu-actions','--native-stock-gpu',
            '--fixture-directory','/missing','--native-stock-power-rounds','1','--native-stock-passive-power']
        result=subprocess.run(command,text=True,capture_output=True,timeout=5)
        self.assertNotIn('unrecognized arguments',result.stderr)
        self.assertIn('package-receipt.json',result.stderr)
        for flags in (['--native-stock-home-rounds','1'],['--native-stock-power-rounds','3']):
            result=subprocess.run(command+flags,text=True,capture_output=True,timeout=5)
            self.assertIn('Passive power control requires one isolated native GPU sleep cycle',result.stderr)

    def test_actual_passive_check_prefix_does_not_inject_any_touch(self):
        tree=ast.parse(Path(miniapp_rotation_trial.__file__).read_text())
        main=next(node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name=='main')
        check=next(node for node in main.body if isinstance(node,ast.FunctionDef) and node.name=='check')
        prefix=copy.deepcopy(check)
        stop=next(i for i,node in enumerate(prefix.body) if isinstance(node,ast.If) and ast.unparse(node.test)=='args.gpu_actions')
        prefix.body=prefix.body[:stop]
        code=compile(ast.fix_missing_locations(ast.Module(body=[prefix],type_ignores=[])),str(miniapp_rotation_trial.__file__),'exec')
        for passive in (False,True):
            with self.subTest(passive=passive):
                calls=[]
                page=dict(result=dict(trusted=True,clicks=[],touches=0,downs=0),
                    targets=[dict(x=i*20,y=0,width=10,height=10) for i in range(4)])
                def inject(kind,*points):
                    calls.append(kind)
                    if kind=='tap':page['result']['clicks'].append(list(miniapp_rotation_trial.COLORS)[len(calls)-1])
                    if kind=='pair':page['result']['touches']=2
                scope=dict(native_owned=False,args=SimpleNamespace(native_stock_gpu=False,performance_shader_restart=False,
                    native_stock_passive_power=passive,gpu_actions=True),native_lifecycle=True,
                    observation_label=miniapp_rotation_trial.observation_label,read_page=lambda:page,
                    current=dict(width=936,height=280,toolbar=44),inject=inject,
                    COLORS=miniapp_rotation_trial.COLORS,time=SimpleNamespace(sleep=lambda _:None))
                exec(code,scope);scope['check']('native',1.)
                self.assertEqual(calls,[] if passive else ['tap']*4+['pair'])


if __name__=='__main__':unittest.main()
