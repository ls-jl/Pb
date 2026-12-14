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
"""Exercise the compile-only encoder inspector; this does not admit a KO."""
import importlib.util
import hashlib
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/'scripts/compile_mpp_encoder_candidate.py'
sys.path.insert(0,str(SCRIPT.parent))
SPEC=importlib.util.spec_from_file_location('mpp_encoder_candidate',SCRIPT)
BUILD=importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILD)


def symbols():
    return '\n'.join(f'{index}: 0 32 FUNC GLOBAL DEFAULT 3 {name}'
        for index,name in enumerate(BUILD.REQUIRED_DEFINITIONS,1))+'\n'+ \
        '80: 0 0 NOTYPE GLOBAL DEFAULT UND clk_prepare\n'


class IdleSourceSnapshotTests(unittest.TestCase):
    def setUp(self):
        temporary=tempfile.TemporaryDirectory(prefix='mpp-input-snapshot-')
        self.addCleanup(temporary.cleanup)
        root=Path(temporary.name)
        self.source=root/'source';self.source.mkdir()
        self.staged=root/'staged'
        self.contents={'Kbuild':b'obj-m := pen_mpp_idle.o\n',
            'pen_mpp_idle.c':b'/* helper implementation */\n',
            'pen_mpp_idle.h':b'/* helper interface */\n'}
        for name,data in self.contents.items():(self.source/name).write_bytes(data)

    def stage(self,idle_helper):
        if self.staged.exists():shutil.rmtree(self.staged)
        if idle_helper:shutil.copytree(self.source,self.staged)
        else:
            self.staged.mkdir()
            shutil.copy2(self.source/'pen_mpp_idle.h',self.staged/'pen_mpp_idle.h')

    def test_snapshot_records_exact_selected_inputs(self):
        for idle_helper in (False,True):
            with self.subTest(idle_helper=idle_helper):
                snapshot=BUILD.snapshot_idle_sources(self.source,idle_helper=idle_helper)
                names=self.contents if idle_helper else ('pen_mpp_idle.h',)
                self.assertEqual(snapshot,{name:hashlib.sha256(self.contents[name]).hexdigest() for name in names})
                self.stage(idle_helper)
                BUILD.validate_source_snapshot(self.staged,snapshot)

    def test_mutation_between_snapshot_and_copy_is_rejected(self):
        for idle_helper in (False,True):
            names=self.contents if idle_helper else ('pen_mpp_idle.h',)
            for name in names:
                with self.subTest(idle_helper=idle_helper,name=name):
                    snapshot=BUILD.snapshot_idle_sources(self.source,idle_helper=idle_helper)
                    (self.source/name).write_bytes(b'changed before copy\n')
                    self.stage(idle_helper)
                    with self.assertRaises(ValueError):BUILD.validate_source_snapshot(self.staged,snapshot)
                    (self.source/name).write_bytes(self.contents[name])

    def test_staged_mismatch_is_rejected_with_unchanged_sources(self):
        for idle_helper in (False,True):
            snapshot=BUILD.snapshot_idle_sources(self.source,idle_helper=idle_helper)
            for name in snapshot:
                with self.subTest(idle_helper=idle_helper,name=name):
                    self.stage(idle_helper)
                    BUILD.validate_source_snapshot(self.staged,snapshot)
                    (self.staged/name).write_bytes(b'changed after copy\n')
                    with self.assertRaises(ValueError):BUILD.validate_source_snapshot(self.staged,snapshot)
                    BUILD.validate_source_snapshot(self.source,snapshot)

    def test_late_source_change_does_not_redefine_staged_snapshot(self):
        for idle_helper in (False,True):
            snapshot=BUILD.snapshot_idle_sources(self.source,idle_helper=idle_helper)
            for name in snapshot:
                with self.subTest(idle_helper=idle_helper,name=name):
                    self.stage(idle_helper)
                    (self.source/name).write_bytes(b'changed after copy\n')
                    BUILD.validate_source_snapshot(self.staged,snapshot)
                    with self.assertRaises(ValueError):BUILD.validate_source_snapshot(self.source,snapshot)
                    (self.source/name).write_bytes(self.contents[name])


class EncoderCandidateTests(unittest.TestCase):
    def test_encoder_imports_separate_idle_component(self):
        imports='\n'.join(f'{90+i}: 0 0 NOTYPE GLOBAL DEFAULT UND {n}'
            for i,n in enumerate(sorted(BUILD.IDLE_APIS)))+'\n'
        BUILD.validate_symbols(symbols()+imports,idle_client=True)
        for name in BUILD.IDLE_APIS:
            with self.subTest(missing=name),self.assertRaises(ValueError):
                BUILD.validate_symbols(symbols()+imports.replace('UND '+name+'\n','UND not_idle\n'),idle_client=True)
        for bad in ('91: 0 0 NOTYPE GLOBAL DEFAULT UND rockchip_pmu_idle_request\n',
                '92: 0 32 FUNC GLOBAL DEFAULT 3 pen_mpp_idle_begin\n'):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                BUILD.validate_symbols(symbols()+imports+bad,idle_client=True)

    def test_idle_helper_owns_interface_and_refuses_resuming_providers(self):
        text='\n'.join(f'{i}: 0 32 FUNC GLOBAL DEFAULT 3 {n}' for i,n in enumerate(BUILD.IDLE_DEFINITIONS,1))+'\n'
        result=BUILD.validate_symbols(text+'91: 0 0 NOTYPE GLOBAL DEFAULT UND pm_runtime_get_if_active\n',idle_helper=True)
        self.assertEqual(result['imports'],['pm_runtime_get_if_active'])
        for name in ('rockchip_pmu_idle_request','__pm_runtime_resume','__pm_runtime_suspend','__pm_runtime_idle',
                'pm_runtime_barrier','pm_runtime_force_suspend','pm_runtime_force_resume'):
            with self.subTest(name=name),self.assertRaises(ValueError):
                BUILD.validate_symbols(text+f'91: 0 0 NOTYPE GLOBAL DEFAULT UND {name}\n',idle_helper=True)

    def test_common_and_encoder_are_defined_in_one_object(self):
        row=BUILD.validate_symbols(symbols())
        self.assertEqual(row['imports'],['clk_prepare'])
        self.assertEqual(set(row['required_definitions']),BUILD.REQUIRED_DEFINITIONS)

    def test_private_core_imports_and_decoder_driver_imports_are_rejected(self):
        for name in ('mpp_dev_probe','mpp_dma_iommu_attach','rockchip_rkvdec2_driver'):
            with self.subTest(name=name),self.assertRaises(ValueError):
                BUILD.validate_symbols(symbols()+f'81: 0 0 NOTYPE GLOBAL DEFAULT UND {name}\n')

    def test_missing_core_or_untyped_malformed_table_is_rejected(self):
        for text in ('','not readelf output',symbols().replace('mpp_dev_remove','not_mpp_remove')):
            with self.subTest(text=text[:50]),self.assertRaises(ValueError):BUILD.validate_symbols(text)

    def test_dynamic_private_symbol_bypasses_are_rejected(self):
        for name in ('__symbol_get','kallsyms_lookup_name'):
            with self.subTest(name=name),self.assertRaises(ValueError):
                BUILD.validate_symbols(symbols()+f'81: 0 0 NOTYPE GLOBAL DEFAULT UND {name}\n')

    def test_only_private_dt_identities_are_allowed(self):
        valid=b'pen,rk3562-mpp-encoder\0pen,rk3562-rkvenc\0'
        BUILD.validate_identities(valid)
        for bad in (b'',valid+b'rockchip,mpp-service\0',valid+b'rockchip,rkv-encoder-v2\0'):
            with self.subTest(bad=bad),self.assertRaises(ValueError):BUILD.validate_identities(bad)


if __name__=='__main__':unittest.main()
