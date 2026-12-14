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
from concurrent.futures import Future
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from analyze_thread_stacks import aggregate_libc
from native_libc_symbols import bounded_names, verify_libc, mapped_libc
from native_thread_stacks import digest, validate_samples, ThreadStacks
import test_native_thread_stacks as legacy


class LibcStacksTests(unittest.TestCase):
    def test_sized_functions_only_no_nearest_symbol_guess_and_explicit_aliases(self):
        rows=[(100,120,'copy'),(100,120,'copy_alias'),(115,130,'overlap')]
        self.assertEqual(bounded_names([99,100,119,120,129,130],rows),{
            99:'[unresolved libc text]',100:'libc:copy / copy_alias',
            119:'libc:copy / copy_alias / overlap',120:'libc:overlap',
            129:'libc:overlap',130:'[unresolved libc text]'})
        for rows in ([(1,1,'zero')],[(2,1,'bad')],[(1,2,'')]):
            with self.assertRaises(AssertionError):bounded_names([1],rows)

    def version2(self):
        value=legacy.NativeStacksTests().samples()
        value.update(version=2,library_begin='16384',library_end='20480')
        for row in value['samples']:row['library_current_pc']=None
        row=value['samples'][0]
        row.update(foreign=1,pcs=[dict(pc='0000000000001204',depth=1)],library_current_pc='0000000000004000')
        return value

    def test_version2_requires_opt_in_disjoint_bounds_and_foreign_current(self):
        value=self.version2()
        self.assertEqual(len(validate_samples(value,42,99,4096,12288,(16384,20480))),160)
        with self.assertRaises(AssertionError):validate_samples(value,42,99,4096,12288)
        for bounds in ((4096,20480),(16384,16384),(16384,20481)):
            with self.assertRaises(AssertionError):validate_samples(value,42,99,4096,12288,bounds)
        for change in (dict(library_current_pc='0000000000005000'),dict(library_current_pc=16384),
                dict(foreign=0),dict(pcs=[dict(pc='0000000000001100',depth=0)])):
            bad=copy.deepcopy(value);bad['samples'][0].update(change)
            with self.assertRaises(AssertionError):validate_samples(bad,42,99,4096,12288,(16384,20480))
        bad=copy.deepcopy(value);bad['samples'][1].pop('library_current_pc')
        with self.assertRaises(AssertionError):validate_samples(bad,42,99,4096,12288,(16384,20480))

    def test_libc_current_is_not_an_engine_parent_or_a_cpu_percentage(self):
        rows=self.version2()['samples'][:3]
        rows[0]['pre_state']='S';rows[1]['library_current_pc']='0000000000004010'
        rows[1].update(foreign=1,pcs=[dict(pc='0000000000001204',depth=1)])
        result=aggregate_libc(rows,16384,{0:'libc:wait',16:'[unresolved libc text]'})
        self.assertEqual(result['observations'],3)
        self.assertEqual(result['library_current_samples'],2)
        self.assertEqual(result['functions'][0],dict(function='libc:wait',samples=1,pre_states={'S':1}))
        self.assertEqual(sum(result['current_categories'].values()),3)
        self.assertEqual(result['library_current_with_engine_ancestors'],2)

    def test_exact_file_and_actual_mapped_inode_hash_are_both_required(self):
        exe='/usr/lib/libc.so.6';sha='a'*64
        snapshot={'mappings':[dict(start=f'{a:016x}',end=f'{b:016x}',path_hex=exe.encode().hex())
            for a,b in ((0x10000,0x12000),(0x12000,0x13000),(0x13000,0x14000))]}
        commands={'sha256sum /usr/lib/libc.so.6':sha+'  libc',
            'sha256sum /proc/42/map_files/10000-12000':sha+'  actual'}
        result=mapped_libc(commands.__getitem__,42,snapshot,{'sha256':sha,'code_segment':[0,0x1800]})
        self.assertEqual((result['load_bias'],result['code_begin'],result['code_end']),(0x10000,0x10000,0x11800))
        self.assertEqual(result['mapped_file_sha256'],sha)
        commands['sha256sum /proc/42/map_files/10000-12000']='b'*64+'  changed'
        with self.assertRaises(AssertionError):mapped_libc(commands.__getitem__,42,snapshot,{'sha256':sha,'code_segment':[0,0x1800]})

    def test_preflight_does_not_accept_symlinks_or_non_arm64_files(self):
        with tempfile.TemporaryDirectory() as temporary:
            source=Path(temporary)/'libc';source.write_bytes(b'not ELF')
            link=source.with_name('link');link.symlink_to(source)
            for path in (source,link):
                with self.assertRaises(AssertionError):verify_libc(path)

    @unittest.skipUnless(importlib.util.find_spec('elftools'),'Explicit libc symbolization requires pyelftools; ordinary mode does not')
    def test_real_aarch64_dynamic_symbols_keep_aliases_but_not_hidden_code(self):
        from native_libc_symbols import exported_functions
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);source=root/'fixture.c';library=root/'libc-fixture.so'
            source.write_text('int visible(int n) { return n + 1; }\n'
                'extern __typeof(visible) alias __attribute__((alias("visible")));\n'
                '__attribute__((visibility("hidden"))) int hidden(int n) { return n + 2; }\n')
            subprocess.run(['clang-18','--target=aarch64-linux-gnu','-fuse-ld=lld-18',
                '-shared','-nostdlib','-O0',str(source),'-o',str(library)],check=True)
            image=verify_libc(library);rows=exported_functions(library)
            self.assertEqual({row[2] for row in rows},{'visible','alias'})
            begin,end=rows[0][:2]
            self.assertEqual(bounded_names([begin,end],rows)[begin],'libc:alias / visible')
            self.assertEqual(bounded_names([end],rows)[end],'[unresolved libc text]')
            self.assertTrue(image['code_segment'][0]<=begin<end<=image['code_segment'][1])

    def test_sampler_binds_before_after_inode_and_refuses_changed_library(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);engine=root/'engine';legacy.NativeStacksTests().elf(engine)
            libc=root/'libc';legacy.NativeStacksTests().elf(libc)
            runtime='/userdisk/owned';exe=runtime+'/pen_browser';fields=['S']+['0']*20;fields[19]='99'
            commands={'cat /work/browser-session':'a'*32,'sha256sum /userdisk/pen-owned/thread-stacks':'b'*64+'  probe',
                'readlink /proc/42/exe':exe,'cat /proc/42/stat':'42 (pen_browser) '+' '.join(fields),
                'sha256sum /usr/lib/libc.so.6':digest(libc)+'  libc',
                'sha256sum /proc/42/map_files/21000-24000':digest(libc)+'  actual'}
            mapping={'mappings':[dict(start=f'{a:016x}',end=f'{b:016x}',path_hex=path.encode().hex())
                for path,a,b in ((exe,0x10000,0x11000),(exe,0x11000,0x14000),(exe,0x14000,0x15000),
                    ('/usr/lib/libc.so.6',0x20000,0x21000),('/usr/lib/libc.so.6',0x21000,0x24000),
                    ('/usr/lib/libc.so.6',0x24000,0x25000))]}
            def make():return ThreadStacks('fixture',commands.__getitem__,runtime,'/work','a'*32,
                '/userdisk/pen-owned','b'*64,'/userdisk/pen-owned/proc-maps',engine,digest(engine),root/'samples',libc=libc)
            with patch('native_thread_stacks.read_snapshot',return_value=mapping):
                sampler=make();sampler.prepare([{'type':'renderer','id':42}])
                with patch('native_thread_stacks.subprocess.check_output',return_value='fixture') as remote, \
                        patch('native_thread_stacks.checked_shell',side_effect=lambda command,run:run(command)):
                    sampler.start();sampler.close()
                    command=remote.call_args.args[0][-1]
                    self.assertIn('160 50 69632 77824 135168 143360',command)
                value=self.version2();value.update(code_begin='69632',code_end='77824',library_begin='135168',library_end='143360')
                for row in value['samples']:
                    row.update(library_current_pc=None,foreign=0,pcs=[dict(pc='0000000000011100',depth=0)])
                sampler=make();sampler.prepare([{'type':'renderer','id':42}])
                sampler.future=Future();sampler.future.set_result(json.dumps(value))
                commands['sha256sum /proc/42/map_files/21000-24000']='c'*64+'  replaced'
                with self.assertRaises(AssertionError):sampler.finish()
                self.assertFalse((root/'samples').exists());sampler.close()


if __name__=='__main__':unittest.main()
