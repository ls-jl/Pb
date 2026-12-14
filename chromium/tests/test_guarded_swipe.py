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
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class GuardedSwipeTest(unittest.TestCase):
    def test_actual_injector_admission_contacts_signal_and_failure_release(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);binary=root/'touch';gate=root/'gate';session=root/'session';token='a'*32
            subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-O1','-fsanitize=address,undefined',
                '-fno-pie','-no-pie',str(Path(__file__).with_name('guarded_swipe_test.c')),'-o',str(binary)],check=True)
            def run(permission='1',expected=token,mode=0o600,points=None,command='swipe-guarded',**extra):
                gate.unlink(missing_ok=True);gate.write_text(permission);gate.chmod(mode)
                session.write_text(token);session.chmod(0o600)
                env={k:v for k,v in os.environ.items() if not k.startswith('PEN_GUARD_')}
                env.update(PEN_GUARD_GATE=str(gate),ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1',**extra)
                done=subprocess.run([str(binary),'/dev/null',command,str(gate),str(session),expected,
                    *(points or ['10','20','100','30','12','180'])],env=env,capture_output=True,text=True,timeout=5)
                self.assertNotIn('Sanitizer',done.stderr)
                protocol,events=map(json.loads,done.stdout.splitlines())
                self.assertEqual(done.returncode,protocol['guarded_swipe_status'])
                self.assertEqual(protocol['clock'],'CLOCK_MONOTONIC')
                if events['downs']:
                    self.assertTrue(0<protocol['window_ns'][0]<protocol['window_ns'][1])
                    self.assertEqual(events['ups'],1)
                return done.returncode,protocol,events
            status,_,events=run();self.assertEqual((status,events['downs'],events['ups']),(0,1,1))
            self.assertEqual(events['final_motion_reports'],0)
            # A stationary guarded dwell is a test-button press, not permission
            # to omit held-contact, identity or mid-contact revocation checks.
            stationary=['10','20','10','20','2','120']
            status,_,events=run(points=stationary)
            self.assertEqual((status,events['downs'],events['ups'],events['reports']),(0,1,1,4))
            for extra in (dict(PEN_GUARD_HELD='1'),dict(PEN_GUARD_REVOKE_SLEEP='1'),dict(PEN_GUARD_SIGNAL='1')):
                status,_,events=run(points=stationary,**extra)
                self.assertEqual(status,1)
                self.assertEqual(events['ups'],events['downs'])
            status,_,events=run(command='swipe-final-guarded',points=['10','20','100','30','2','40'])
            self.assertEqual((status,events['downs'],events['ups'],events['reports'],events['final_motion_reports']),(0,1,1,2,1))
            for extra in (dict(permission='0'),dict(PEN_GUARD_HELD='1'),
                          dict(PEN_GUARD_REVOKE_SLEEP='1'),dict(PEN_GUARD_SIGNAL='1')):
                status,_,events=run(command='swipe-final-guarded',points=['10','20','100','30','2','40'],**extra)
                self.assertEqual(status,1)
                self.assertEqual(events['final_motion_reports'],0)
                self.assertEqual(events['ups'],events['downs'])
            for args in (dict(permission='0'),dict(expected='b'*32),dict(expected='bad'),dict(mode=0o644),
                dict(PEN_GUARD_QUERY_ERROR='1'),dict(PEN_GUARD_HELD='1'),dict(PEN_GUARD_OVERSIZE='1'),
                dict(PEN_GUARD_REVOKE_INFO='1'),dict(points=['junk','20','100','30','12','180']),
                dict(points=['10','20','9999','30','12','180']),dict(points=['10','20','100','30','12','501'])):
                with self.subTest(args=args):
                    status,protocol,events=run(**args)
                    self.assertEqual(status,1);self.assertEqual(events['writes'],0)
                    self.assertEqual(protocol['window_ns'],[0,0])
            for args in (dict(PEN_GUARD_REVOKE_SLEEP='1'),dict(PEN_GUARD_SIGNAL='1'),dict(PEN_GUARD_WRITE_ERROR='4')):
                with self.subTest(args=args):
                    status,_,events=run(**args)
                    self.assertEqual((status,events['downs'],events['ups']),(1,1,1))
                    if 'PEN_GUARD_REVOKE_SLEEP' in args:self.assertEqual(gate.read_text(),'0')


if __name__=='__main__':unittest.main()
