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
import subprocess
from pathlib import Path
import tempfile
from native_session_readiness import presented_identity,scoped_identity,StartupObservation,terminate_scoped_supervisor
from native_app_registry import fresh_test_home
from native_session_readiness import read_optional_session_text
from native_profile_checks import profile_restart_ready


class ReadinessTests(unittest.TestCase):
    def test_real_optional_marker_reads_and_profile_restart_do_not_hide_io_errors(self):
        def shell(command):return subprocess.check_output(['/bin/sh','-c',command],text=True)
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);ready=root/'browser-ready';permission=root/'input-enabled';session='a'*32
            self.assertIsNone(read_optional_session_text(shell,str(ready)))
            self.assertFalse(profile_restart_ready(shell,str(root),session))
            ready.write_text('');self.assertEqual(read_optional_session_text(shell,str(ready)),'')
            ready.write_text('b'*32);self.assertFalse(profile_restart_ready(shell,str(root),session))
            ready.write_text(session);self.assertFalse(profile_restart_ready(shell,str(root),session))
            permission.write_text('0');self.assertFalse(profile_restart_ready(shell,str(root),session))
            permission.write_text('1\n');self.assertTrue(profile_restart_ready(shell,str(root),session))
            ready.unlink();self.assertFalse(profile_restart_ready(shell,str(root),session))
            ready.symlink_to(permission)
            with self.assertRaises(subprocess.CalledProcessError):profile_restart_ready(shell,str(root),session)
            ready.unlink();ready.mkdir()
            with self.assertRaises(subprocess.CalledProcessError):read_optional_session_text(shell,str(ready))
            ready.rmdir();ready.write_text('a'*4097)
            with self.assertRaises(AssertionError):read_optional_session_text(shell,str(ready))
            with self.assertRaises(subprocess.CalledProcessError):read_optional_session_text(shell,str(root/'missing'/'ready'))
            ready.write_text(session)
            def failed_read(command):return shell('head() { return 74; }; '+command)
            with self.assertRaises(subprocess.CalledProcessError):profile_restart_ready(failed_read,str(root),session)
            tricky=root/'quote\' ; marker';tricky.write_text('owned')
            self.assertEqual(read_optional_session_text(shell,str(tricky)),'owned')

    def test_real_stop_script_distinguishes_concurrent_exit_and_live_signal_failure(self):
        owner=dict(version='1',pid='42',pgid='42',starttime='100',runtime='/owned/runtime',workdir='/owned/data')
        for first,last,killed,expected in (('99','99',1,'not_current'),('100','100',0,'signalled'),
                ('100','','1','already_exited'),('100','101',1,'already_exited'),('100','100',1,None)):
            with self.subTest(first=first,last=last,killed=killed):
                def shell(command):
                    # A shell variable survives kill(), unlike command substitution.
                    prefix=f'n=0; awk() {{ if [ "$n" = 0 ]; then printf %s "{first}"; else printf %s "{last}"; fi; }}; '
                    prefix+=f'kill() {{ n=1; return {killed}; }}; '
                    return subprocess.check_output(['/bin/sh','-c',prefix+command],text=True)
                if expected is None:
                    with self.assertRaises(subprocess.CalledProcessError):
                        terminate_scoped_supervisor(shell,owner,'/owned/runtime','/owned/data')
                else:self.assertEqual(terminate_scoped_supervisor(shell,owner,'/owned/runtime','/owned/data'),expected)
        with self.assertRaisesRegex(AssertionError,'unscoped'):
            terminate_scoped_supervisor(lambda _:self.fail('Must not signal'),owner,'/foreign','/owned/data')

    def test_fresh_registry_uses_the_registered_home_and_normalizes_decimal_ids(self):
        for home in ('1234567890',1234567890,'0001234567890'):
            registry={'PackageList':[dict(id=home,Category='HOME',SystemApp=True),dict(id='55',Category='APP')]}
            self.assertEqual(fresh_test_home(registry,'8001237796221269'),'1234567890')

    def test_registered_id_is_occupied_without_any_filesystem_assumption(self):
        for app in ('8001237796221269',8001237796221269,'08001237796221269'):
            registry={'PackageList':[dict(id='1234',Category='HOME',SystemApp=True),dict(id=app,Category='APP')]}
            with self.subTest(app=app),self.assertRaisesRegex(AssertionError,'Test app ID already registered'):
                fresh_test_home(registry,'8001237796221269')

    def test_unknown_registry_identifiers_or_home_cannot_authorize_an_install(self):
        good=dict(id='1234',Category='HOME',SystemApp=True)
        for registry in (None,{},dict(PackageList={}),dict(PackageList=[]),dict(PackageList=[good,good]),
                dict(PackageList=[dict(good,SystemApp=1)]),dict(PackageList=[None])):
            with self.subTest(registry=registry),self.assertRaises(AssertionError):fresh_test_home(registry,'8450')
        for invalid in (None,True,False,0,-1,8450.,'','8.45e3',' 8450','+8450','\uff18\uff14\uff15\uff10'):
            with self.subTest(invalid=invalid),self.assertRaises(AssertionError):
                fresh_test_home(dict(PackageList=[good,dict(id=invalid)]),'8450')

    def test_startup_observation_separates_presented_file_permission_and_blocked_query(self):
        probe=StartupObservation('native_rotation',10,10.3,'a'*32)
        probe.snapshot('a'*32,'a'*32,'1',True,10.3,10.4)
        probe.snapshot('b'*32,'','0',True,10.5,10.6)
        probe.snapshot('b'*32,'b'*32,'0',True,10.7,10.8)
        probe.snapshot('b'*32,'b'*32,'1',True,10.9,11)
        probe.query(False,11,11.5)
        probe.snapshot('b'*32,'b'*32,'1',True,11.6,11.7)
        probe.query(True,11.7,12)
        value=probe.report()
        self.assertEqual(value['session'],'b'*32)
        self.assertAlmostEqual(value['phases']['presentation_receipt']['lower_ms'],500)
        self.assertAlmostEqual(value['phases']['presentation_receipt']['upper_ms'],800)
        self.assertAlmostEqual(value['phases']['fixture_qualified']['lower_ms'],1000)
        self.assertAlmostEqual(value['phases']['fixture_qualified']['upper_ms'],2000)
        self.assertAlmostEqual(value['queries']['max_ms'],500)
        self.assertEqual(value['queries']['count'],2)

    def test_receipt_needs_owner_and_early_positive_is_left_censored(self):
        probe=StartupObservation('cli_frame',10,10.2)
        probe.snapshot('b'*32,'b'*32,'1',False,10.3,10.4)
        with self.assertRaises(AssertionError):probe.report()
        probe.snapshot('b'*32,'b'*32,'1',True,10.5,10.6)
        probe.query(True,10.6,10.7)
        value=probe.report()
        self.assertTrue(value['phases']['session_file']['left_censored'])
        self.assertEqual(value['phases']['session_file']['lower_ms'],0)
        self.assertFalse(value['phases']['presentation_receipt']['left_censored'])

    def test_changed_generation_invalid_clock_or_premature_fixture_are_not_accepted(self):
        for started,returned in ((2,1),(float('nan'),2)):
            with self.assertRaises(AssertionError):StartupObservation('cli_frame',started,returned)
        probe=StartupObservation('cli_frame',1,2)
        with self.assertRaises(AssertionError):probe.query(True,2,3)
        probe.snapshot('b'*32,'','0',True,2,3)
        with self.assertRaises(AssertionError):probe.snapshot('c'*32,'c'*32,'1',True,3,4)
        with self.assertRaises(AssertionError):probe.snapshot('b'*32,'','0',True,1,2)

    def test_generation_and_identity_are_both_required(self):
        old='a'*32;new='b'*32;runtime='/owned/runtime';work='/owned/data'
        payload='version=1\npid=42\npgid=42\nstarttime=100\nruntime=/owned/runtime\nworkdir=/owned/data\n'
        def check(s=new,r=new,p=payload):return presented_identity(s,r,p,old,runtime,work)
        self.assertEqual(check()['pid'],'42')
        self.assertIsNone(check(old,old));self.assertIsNone(check(new,old));self.assertIsNone(check('broken',new))
        for bad in ('','42','cat: missing identity',payload+'pid=44\n',payload.replace('starttime=100','starttime=0'),
                    payload.replace('pgid=42','pgid=43'),payload.replace('pid=42','pid=-1'),payload.replace('version=1','version=2'),
                    payload.replace('workdir=/owned/data','workdir=/foreign/data')):
            with self.subTest(bad=bad):self.assertIsNone(check(p=bad))
            with self.subTest(cleanup=bad):self.assertIsNone(scoped_identity(bad,runtime,work))
        self.assertIsNotNone(check(p=payload.replace('/owned/','/owned//')))
        self.assertEqual(scoped_identity(payload,runtime,work)['pid'],'42')


if __name__=='__main__':unittest.main()
