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
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from analyze_thread_stacks import aggregate,symbolize
from miniapp_rotation_trial import verify_stack_engine
from native_thread_stacks import digest,image_bounds,text_segment,validate_samples,ThreadStacks


class NativeStacksTests(unittest.TestCase):
    def samples(self):
        return dict(version=1,complete=True,pid=42,birth='99',period_ms=50,code_begin='4096',code_end='12288',
            samples=[dict(began_ns=1000000000+i*50000000,stopped_ns=1000100000+i*50000000,
                finished_ns=1000200000+i*50000000,pre_state='R',foreign=0,unwind='end',
                pcs=[dict(pc='0000000000001100',depth=0),dict(pc='0000000000001204',depth=1)]) for i in range(160)])

    def elf(self,path):
        data=bytearray(0x4000);data[:6]=b'\x7fELF\x02\x01';struct.pack_into('<HH',data,16,3,183)
        struct.pack_into('<Q',data,32,64);struct.pack_into('<HH',data,54,56,2)
        struct.pack_into('<IIQQQQQQ',data,64,1,4,0,0,0,0x1000,0x1000,0x1000)
        struct.pack_into('<IIQQQQQQ',data,120,1,5,0x1000,0x1000,0x1000,0x2000,0x2000,0x1000)
        path.write_bytes(data)

    def test_exact_image_binding_and_pre_adb_archive_admission(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);engine=root/'engine';self.elf(engine)
            self.assertEqual(text_segment(engine),(0x1000,0x3000))
            manifest=dict(unstripped_content_sha256=digest(engine),engine_build={'outputs':{'pen_browser':digest(engine)}})
            archive=root/'test.amr'
            with zipfile.ZipFile(archive,'w') as package:package.writestr('assets/browser-runtime/runtime-manifest.json',json.dumps(manifest))
            self.assertEqual(verify_stack_engine(archive,engine),digest(engine))
            link=root/'link';link.symlink_to(engine)
            with self.assertRaises(AssertionError):verify_stack_engine(archive,link)
            engine.write_bytes(engine.read_bytes()+b'x')
            with self.assertRaises(AssertionError):verify_stack_engine(archive,engine)
            engine.write_bytes(b'bad')
            with self.assertRaises(AssertionError):text_segment(engine)
        exe='/userdisk/owned/pen_browser'
        mapping={'mappings':[dict(start=f'{start:016x}',end=f'{end:016x}',path_hex=exe.encode().hex()) for start,end in
            ((0x10000,0x11000),(0x11000,0x14000),(0x14000,0x15000))]}
        self.assertEqual(image_bounds(mapping,exe,(0x1000,0x3000)),(0x10000,0x11000,0x13000))
        with self.assertRaises(AssertionError):image_bounds(mapping,exe,(0x1000,0x6000))

    def test_complete_samples_do_not_conceal_partial_walks_or_invalid_identity(self):
        good=self.samples();self.assertEqual(len(validate_samples(good,42,99,4096,12288)),160)
        for change in (dict(pid=43),dict(birth='100'),dict(complete=False),dict(period_ms=True),dict(samples=good['samples'][:-1]),dict(code_begin='0')):
            with self.subTest(change=change),self.assertRaises(AssertionError):validate_samples(dict(good,**change),42,99,4096,12288)
        for change in (dict(pre_state='T'),dict(foreign=48),dict(unwind='guessed'),dict(finished_ns=1),
                dict(pcs=[dict(pc='0000000000000001',depth=0)]),dict(pcs=[dict(pc='0000000000001100',depth=True)])):
            bad=copy.deepcopy(good);bad['samples'][0].update(change)
            with self.subTest(change=change),self.assertRaises(AssertionError):validate_samples(bad,42,99,4096,12288)
        partial=copy.deepcopy(good);partial['samples'][0].update(pcs=[],foreign=2,unwind='invalid_frame_pointer')
        self.assertEqual(len(validate_samples(partial,42,99,4096,12288)),160)

    def test_aggregation_never_calls_a_parent_the_current_pc_or_counts_recursion_twice(self):
        samples=self.samples()['samples'][:2]
        samples[1].update(pre_state='S',foreign=1,pcs=[dict(pc='0000000000001104',depth=1)],unwind='unavailable_frame_memory')
        result=aggregate(samples,0,{0x1100:'paint',0x1200:'paint'})
        self.assertEqual(result['inclusive'][0],dict(function='paint',samples=2))
        self.assertEqual(result['runnable_inclusive'][0],dict(function='paint',samples=1))
        self.assertIn(dict(function='[foreign/JIT/frameless current PC]',samples=1),result['current_pc'])

    def test_gpu_samples_require_explicit_role_and_cannot_masquerade_as_renderer(self):
        gpu=dict(self.samples(),version=3,process_type='gpu-process')
        self.assertEqual(len(validate_samples(gpu,42,99,4096,12288,process_type='gpu-process')),160)
        with self.assertRaises(AssertionError):validate_samples(gpu,42,99,4096,12288)
        with self.assertRaises(AssertionError):validate_samples(self.samples(),42,99,4096,12288,process_type='gpu-process')
        for change in (dict(version=1),dict(process_type='renderer'),dict(process_type='browser')):
            with self.subTest(change=change),self.assertRaises(AssertionError):
                validate_samples(dict(gpu,**change),42,99,4096,12288,process_type='gpu-process')

    def test_link_register_is_explicit_and_never_added_to_the_unwound_frames(self):
        value=dict(self.samples(),version=5,process_type='gpu-process')
        for row in value['samples']:row['code_link_pc']=None
        value['samples'][0]['code_link_pc']='0000000000002100'
        rows=validate_samples(value,42,99,4096,12288,process_type='gpu-process',link_register=True)
        self.assertEqual(rows[0]['pcs'],self.samples()['samples'][0]['pcs'])
        for pc in ('0000000000000000','0000000000001000','0000000000002101','0000000000003000','guessed',True):
            bad=copy.deepcopy(value);bad['samples'][0]['code_link_pc']=pc
            with self.subTest(pc=pc),self.assertRaises(AssertionError):
                validate_samples(bad,42,99,4096,12288,process_type='gpu-process',link_register=True)
        with self.assertRaises(AssertionError):validate_samples(value,42,99,4096,12288,process_type='gpu-process')
        with self.assertRaises(AssertionError):validate_samples(value,42,99,4096,12288,link_register=True)

    def test_async_remote_error_is_propagated_and_executor_always_closes(self):
        with tempfile.TemporaryDirectory() as temporary:
            engine=Path(temporary)/'engine';self.elf(engine)
            sampler=ThreadStacks('fixture',None,'/userdisk/owned','/work','a'*32,'/userdisk/pen-owned','b'*64,
                '/userdisk/pen-owned/proc-maps',engine,digest(engine),Path(temporary)/'samples.json')
            sampler.prepared=True;sampler.bounds=(0,4096,12288);sampler.pid='42';sampler.birth='99';sampler.exe='/userdisk/owned/pen_browser'
            with patch('native_thread_stacks.subprocess.check_output',side_effect=subprocess.CalledProcessError(1,['fixture'],output='owned stack sampling failed: timeout\n')):
                sampler.start()
                with self.assertRaises(subprocess.CalledProcessError):sampler.finish()
                with self.assertRaises(subprocess.CalledProcessError):sampler.close()
            self.assertTrue(sampler.closed);sampler.close()
            failure=Path(temporary)/'samples.failed.json';value=json.loads(failure.read_text())
            self.assertFalse(value['complete']);self.assertEqual(value['returncode'],1)
            self.assertIn('timeout',value['helper_output']);self.assertEqual(failure.stat().st_mode&0o777,0o600)
            self.assertFalse((Path(temporary)/'samples.json').exists())

    def test_prepare_uses_browser_child_identity_not_proc_title_token_guesses(self):
        with tempfile.TemporaryDirectory() as temporary:
            engine=Path(temporary)/'engine';self.elf(engine);runtime='/userdisk/owned';exe=runtime+'/pen_browser'
            fields=['S']+['0']*20;fields[19]='99'
            commands={'cat /work/browser-session':'a'*32,'sha256sum /userdisk/pen-owned/thread-stacks':'b'*64+'  thread-stacks',
                'readlink /proc/42/exe':exe,'cat /proc/42/stat':'42 (pen_browser) '+' '.join(fields)}
            mapping={'mappings':[dict(start=f'{start:016x}',end=f'{end:016x}',path_hex=exe.encode().hex()) for start,end in
                ((0x10000,0x11000),(0x11000,0x14000),(0x14000,0x15000))]}
            def make():return ThreadStacks('fixture',commands.__getitem__,runtime,'/work','a'*32,'/userdisk/pen-owned','b'*64,
                '/userdisk/pen-owned/proc-maps',engine,digest(engine),Path(temporary)/'out.json')
            with patch('native_thread_stacks.read_snapshot',return_value=mapping):
                sampler=make();sampler.prepare([{'type':'renderer','id':42},{'type':'gpu-process','id':43}])
                self.assertEqual((sampler.pid,sampler.birth,sampler.bounds),('42','99',(0x10000,0x11000,0x13000)))
                for children in ([],[{'type':'renderer','id':42},{'type':'renderer','id':44}],
                        [{'type':'gpu-process','id':42}],[{'type':'renderer','id':True}]):
                    with self.subTest(children=children),self.assertRaises(AssertionError):make().prepare(children)

    def test_actual_c_identity_unwind_and_tracer_death_under_sanitizers(self):
        project=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory(prefix='thread-stack-tests-') as temporary:
            root=Path(temporary);unit=root/'unit';probe=root/'probe'
            common=['cc','-std=c11','-O1','-g','-fno-omit-frame-pointer','-Wall','-Wextra','-Werror','-fno-pie','-no-pie']
            subprocess.run([*common,'-fsanitize=address,undefined',str(Path(__file__).with_name('thread_stacks_test.c')),'-o',str(unit)],check=True)
            subprocess.run([str(unit)],check=True,timeout=20,env=dict(os.environ,
                ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
            subprocess.run([*common,str(project/'tools/diagnostics/pen_thread_stacks.c'),'-o',str(probe)],check=True)
            for args in ([],['1','99','/wrong','160','50','4096','12288'],
                [str(os.getpid()),'99','/wrong','160','50','4096','12288'],
                *[[str(os.getpid()),'99','/userdisk/secondary/miniapp/data/mini_app/pkg/8001237796221269/a/assets/browser-runtime/pen_browser',
                    '160','50','4096','12288',*bounds] for bounds in (['8192','16384'],['16384','16384'],['16384','999999999'])]):
                result=subprocess.run([str(probe),*args],text=True,capture_output=True,timeout=3)
                self.assertEqual(result.returncode,2);self.assertEqual(result.stdout,'')

    def test_actual_host_symbolizer_preserves_input_order_and_native_function_names(self):
        project=Path(__file__).resolve().parents[2]
        with tempfile.TemporaryDirectory() as temporary:
            engine=Path(temporary)/'unit'
            subprocess.run(['cc','-std=c11','-O0','-g0','-fno-pie','-no-pie',str(project/'tools/diagnostics/pen_thread_stacks.c'),'-o',str(engine)],check=True)
            rows=subprocess.check_output(['nm','--defined-only',str(engine)],text=True).splitlines()
            address=next(int(line.split()[0],16) for line in rows if line.endswith(' main'))
            result=symbolize(engine,[address,address+1],Path('/usr/bin/llvm-symbolizer-18'))
            self.assertEqual(result,{address:'main',address+1:'main'})


if __name__=='__main__':unittest.main()
