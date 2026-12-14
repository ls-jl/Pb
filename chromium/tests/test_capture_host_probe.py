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
import os
from pathlib import Path
import struct
import select
import subprocess
import tempfile
import time
import unittest
from capture_host_probe import CaptureHostProbe,summarize_host_observations


class HostProbeTests(unittest.TestCase):
    def test_summary_rejects_missing_stale_and_incoherent_observations(self):
        def row(mono,observed,allowed=1,authority=None):
            return ('SAMPLE mono='+str(mono)+' wall=1000000 allowed='+str(allowed)+
                ' valid=1 observed='+str(observed)+' state=1 gate=49 read_us=50 authority_observed='+
                str(observed if authority is None else authority))
        text='READY 123\n'+'\n'.join([row(1010,1000),row(1220,1200),row(1430,1400),row(1600,1400)])+'\nSTOPPED\n'
        summary=summarize_host_observations(text)
        self.assertEqual(summary['unique_fresh_publications'],3)
        self.assertEqual(summary['first_seen_age_us'],dict(p50=20,p95=30,maximum=30))
        self.assertEqual(summary['observed_regressions'],0)
        self.assertEqual(summary['expired_clear_samples'],0)
        regression='READY 123\n'+row(1010,1000)+'\n'+row(1110,999)+'\n'+row(600001,1000,allowed=0,authority=0)+'\nSTOPPED\n'
        result=summarize_host_observations(regression)
        self.assertEqual(result['observed_regressions'],1);self.assertEqual(result['expired_clear_samples'],1)
        for invalid in (text.removesuffix('STOPPED\n'),text.replace('authority_observed=1000','authority_observed=garbage'),
                text.replace('mono=1220','mono=1010'),'READY 123\n'+row(1010,1000,authority=999)+'\nSTOPPED\n',
                'READY 123\n'+row(600001,1000,allowed=0,authority=0)+'\nSTOPPED\n'):
            with self.subTest(invalid=invalid),self.assertRaises(AssertionError):summarize_host_observations(invalid)

    def test_actual_probe_reads_permission_and_expiry_without_writing_evidence(self):
        project=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);binary=root/'probe'
            subprocess.run(['c++','-std=c++17','-O1','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie',
                '-I'+str(project/'chromium/shared'),str(Path(__file__).with_name('capture_host_probe.cc')),
                '-o',str(binary)],check=True,timeout=30)
            scene=struct.Struct('@IIQ32sIIIII20i4x');self.assertEqual(scene.size,152)
            observed=time.monotonic_ns()//1000
            payload=scene.pack(0x50485331,1,observed,b'a'*32,1,480,960,0,0,*([0]*20))
            (root/'host-scene').write_bytes(payload);(root/'host-scene').chmod(0o600)
            (root/'input-enabled').write_bytes(b'1');(root/'input-enabled').chmod(0o600)
            child=subprocess.Popen([str(binary),str(root),'a'*32],stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                text=True,env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',
                    UBSAN_OPTIONS='halt_on_error=1'))
            try:
                self.assertEqual(child.stdout.readline().strip(),'READY '+str(child.pid))
                # READY precedes the first read. ASan/process scheduling may
                # consume the original 500ms before that read; publish fresh
                # producer evidence until the real probe acknowledges it.
                lines=[];deadline=time.monotonic()+5
                while time.monotonic()<deadline:
                    observed=time.monotonic_ns()//1000
                    payload=scene.pack(0x50485331,1,observed,b'a'*32,1,480,960,0,0,*([0]*20))
                    (root/'host-scene').write_bytes(payload)
                    if select.select([child.stdout],[],[],.1)[0]:
                        line=child.stdout.readline();lines.append(line)
                        if 'allowed=1 valid=1' in line:break
                else:self.fail('Probe never observed fresh producer evidence')
                # Stop publishing; require the actual production expiry, not
                # an assumed sleep duration or a relaxed freshness deadline.
                deadline=time.monotonic()+3
                while time.monotonic()<deadline:
                    if select.select([child.stdout],[],[],.1)[0]:
                        line=child.stdout.readline();lines.append(line)
                        if 'allowed=0 valid=1' in line:
                            fields=dict(part.split('=',1) for part in line.split()[1:])
                            self.assertGreater(int(fields['mono'])-int(fields['observed']),500000)
                            break
                else:self.fail('Probe did not observe evidence expiry')
            finally:
                child.terminate();output,error=child.communicate(timeout=5)
            output=''.join(lines)+output
            self.assertEqual(child.returncode,0,error)
            self.assertIn('allowed=1 valid=1',output);self.assertIn('allowed=0 valid=1',output)
            self.assertTrue(output.rstrip().endswith('STOPPED'))
            self.assertEqual((root/'host-scene').read_bytes(),payload)
            self.assertEqual((root/'input-enabled').read_bytes(),b'1')
            for arguments in ((str(root),'a'*31),('relative','a'*32),(str(root),'g'*32)):
                self.assertEqual(subprocess.run([str(binary),*arguments],capture_output=True,timeout=3).returncode,2)

    def test_probe_cleanup_never_signals_a_reused_or_foreign_pid(self):
        with tempfile.TemporaryDirectory() as directory:
            for mismatch in ('','birth','exe'):
                kills=[]
                def shell(command):
                    if command.startswith('readlink'):
                        return '/foreign/probe' if mismatch=='exe' else '/owned/capture-host-probe' if not kills else ''
                    if command.startswith('cat /proc/'):
                        fields=['S']+['0']*19;fields[19]='10' if mismatch=='birth' else '9'
                        return '123 (probe) '+' '.join(fields)
                    if command=='kill -TERM 123':kills.append(123);return ''
                    raise AssertionError(command)
                probe=CaptureHostProbe('unused',shell,None,'/owned','/work','a'*32,Path(directory))
                probe.pid='123';probe.birth='9'
                if mismatch=='birth':
                    with self.assertRaises(AssertionError):probe.close()
                else:probe.close()
                self.assertEqual(kills,[123] if not mismatch else [])


if __name__=='__main__':unittest.main()
