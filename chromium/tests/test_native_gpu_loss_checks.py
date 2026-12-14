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
import io
import os
from pathlib import Path
import select
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from native_gpu_loss_checks import validate_loss_records,validate_recovery_page,RendererRecording,recovery_scanout_points
from native_profile_geometry import ProfileGeometry
from native_renderer_evidence import WIRE,decode_renderer

ROOT=Path(__file__).resolve().parents[2]

def packet(sequence=1,epoch=1,lost=False,browser=42):
    return WIRE.pack(b'PNRS',1,96,0 if lost else 1,510|(512 if lost else 0),1,browser,99,43,epoch,88,b'a'*32,sequence,10000+sequence)

class LossTests(unittest.TestCase):
    def test_scanout_samples_fit_real_canvas_in_both_short_landscape_viewports(self):
        for geometry,top,points in (
                (ProfileGeometry(960,266,270,(113,378,0,960)),126,[(238,899),(246,891),(254,883)]),
                (ProfileGeometry(936,280,270,(0,280,0,936)),140,[(252,875),(260,867),(268,859)])):
            canvas=dict(x=20,y=top,width=96,height=96)
            self.assertEqual(recovery_scanout_points(geometry,canvas),points)
            for key,value in (('y',200),('x',0),('width',95),('height',True),('y',float('nan'))):
                with self.subTest(width=geometry.width,key=key),self.assertRaises(AssertionError):
                    recovery_scanout_points(geometry,dict(canvas,**{key:value}))
            with self.assertRaises(AssertionError):recovery_scanout_points(geometry,{})
            with self.assertRaises(AssertionError):recovery_scanout_points(geometry,dict(canvas,foreign=0))

    def test_recorder_keeps_completion_already_buffered_after_ready(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            process=SimpleNamespace(stdout=io.StringIO('READY 123\n{"completed":true,"records":1}\n'),returncode=0)
            waits=[];process.wait=lambda timeout:waits.append(timeout)
            def shell(command):
                if command=='readlink /proc/123/exe':return '/owned/watch'
                if command=='cat /proc/123/stat':return '123 (watch) S '+'0 '*18+'99'
                self.assertIn('stat -c %a:%u:%s',command);return '600:0:96'
            def adb(*args):
                self.assertEqual(args[:2],('pull','/owned/renderer-observations.bin'))
                Path(args[2]).write_bytes(packet())
            with patch('native_gpu_loss_checks.subprocess.Popen',return_value=process), \
                    patch('native_gpu_loss_checks.select.select',return_value=([process.stdout],[],[])):
                recorder=RendererRecording('fixture',shell,adb,'/owned/watch','/owned','/work','a'*32,root)
                result,raw=recorder.close()
            self.assertEqual(result['records'],1);self.assertEqual(raw,packet());self.assertEqual(waits,[18])

    def test_actual_record_chain_requires_lost_then_same_browser_recovery(self):
        first=packet();last=packet(3,2)
        raw=first+packet(2,2,True)+last
        self.assertEqual(len(validate_loss_records(raw,decode_renderer(first),decode_renderer(last))),3)
        for bad in (first+last,raw[:-1],first+packet(2,2,True,browser=44)+last,
                first+packet(2,2,True)+first+last,first+packet(2,3,True)+last):
            with self.subTest(size=len(bad)),self.assertRaises(AssertionError):
                validate_loss_records(bad,decode_renderer(first),decode_renderer(last))

    def test_page_reload_duplicate_restore_or_missing_input_cannot_pass(self):
        before=dict(token='same',url='owned',builds=1,lost=0,restored=0,frames=20)
        after=dict(token='same',url='owned',builds=2,lost=1,restored=1,frames=40,error='',renderer='Mali-G52',
            trusted=True,clicks=2,width=568,height=1130)
        validate_recovery_page(before,after)
        for key,value in (('token','new'),('url','other'),('restored',2),('lost',0),('frames',21),
            ('error','failed'),('renderer','softpipe'),('trusted',False),('clicks',1),('height',1210)):
            with self.subTest(key=key),self.assertRaises(AssertionError):validate_recovery_page(before,{**after,key:value})


class NativeWatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary=tempfile.TemporaryDirectory();cls.binary=Path(cls.temporary.name)/'renderer-watch'
        subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-O1','-fsanitize=address,undefined',
            '-fno-pie','-no-pie','-I'+str(ROOT/'chromium/shared'),str(ROOT/'tools/diagnostics/pen_renderer_watch.c'),
            '-o',str(cls.binary)],check=True,timeout=20)
    @classmethod
    def tearDownClass(cls):cls.temporary.cleanup()

    def prepare(self,root,data=None):
        work=root/'work';work.mkdir(mode=0o700)
        path=work/'browser-renderer';path.write_bytes(packet() if data is None else data);path.chmod(0o600)
        return work,path,root/'result.bin'

    def command(self,work,out,duration=150):return [str(self.binary),str(work),'a'*32,str(out),str(duration)]

    def test_real_inotify_captures_atomic_pending_and_recovery_under_sanitizers(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);work,path,out=self.prepare(root)
            process=subprocess.Popen(self.command(work,out,500),stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
            try:
                self.assertTrue(select.select([process.stdout],[],[],3)[0])
                self.assertEqual(process.stdout.readline().strip(),'READY '+str(process.pid))
                for value in (packet(2,2,True),packet(3,2)):
                    temporary=work/'temp';temporary.write_bytes(value);temporary.chmod(0o600);os.replace(temporary,path)
                    time.sleep(.08)
                stdout,stderr=process.communicate(timeout=3)
                self.assertEqual(process.returncode,0,stderr)
                self.assertEqual(json.loads(stdout),dict(completed=True,records=3))
                raw=out.read_bytes();self.assertEqual(len(raw),3*96)
                validate_loss_records(raw,decode_renderer(packet()),decode_renderer(packet(3,2)))
                self.assertEqual(out.stat().st_mode&0o777,0o600)
            finally:
                if process.poll() is None:process.kill();process.wait(timeout=3)
                process.stdout.close();process.stderr.close()

    def test_unsafe_source_or_existing_output_is_refused_without_overwrite(self):
        for kind in ('short','session','mode','link','fifo','output','directory'):
            with self.subTest(kind=kind),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);work,path,out=self.prepare(root)
                if kind=='short':path.write_bytes(b'PNRS')
                elif kind=='session':path.write_bytes(packet().replace(b'a'*32,b'b'*32))
                elif kind=='mode':path.chmod(0o644)
                elif kind=='directory':work.chmod(0o777)
                elif kind in ('link','fifo'):
                    path.unlink()
                    if kind=='link':path.symlink_to(root/'absent')
                    else:os.mkfifo(path,0o600)
                elif kind=='output':out.write_bytes(b'preserved')
                result=subprocess.run(self.command(work,out),capture_output=True,text=True,timeout=3)
                self.assertGreater(result.returncode,0,result.stderr)
                self.assertNotIn('READY',result.stdout)
                if kind=='output':self.assertEqual(out.read_bytes(),b'preserved')

    def test_foreign_producer_or_sequence_rollback_terminates_recording(self):
        for value in (packet(2,2,True,browser=44),packet(sequence=1,epoch=2,lost=True)):
            with self.subTest(value=value.hex()[:16]),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);work,path,out=self.prepare(root)
                process=subprocess.Popen(self.command(work,out,500),stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
                try:
                    self.assertTrue(select.select([process.stdout],[],[],3)[0]);self.assertTrue(process.stdout.readline().startswith('READY '))
                    temporary=work/'temp';temporary.write_bytes(value);temporary.chmod(0o600);os.replace(temporary,path)
                    stdout,stderr=process.communicate(timeout=3)
                    self.assertEqual(process.returncode,5,stderr);self.assertNotIn('completed',stdout)
                finally:
                    if process.poll() is None:process.kill();process.wait(timeout=3)
                    process.stdout.close();process.stderr.close()

if __name__=='__main__':unittest.main()
