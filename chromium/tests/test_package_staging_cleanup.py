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
import hashlib
import fcntl
import importlib.util
import json
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest
from unittest.mock import patch
import zipfile

spec=importlib.util.spec_from_file_location('prune',Path(__file__).resolve().parents[1]/'prune_package_staging.py')
prune=importlib.util.module_from_spec(spec);spec.loader.exec_module(prune)


class StagingCleanup(unittest.TestCase):
    def fixture(self, root, native=False):
        package=root/'miniapp-test1234';package.mkdir()
        files={'pen_browser':b'fixture elf','runtime-manifest.json':b'{}'}
        archive=package/prune.ARCHIVE
        with zipfile.ZipFile(archive,'w') as z:
            for n,b in files.items():z.writestr('assets/browser-runtime/'+n,b)
            if native:z.writestr('libs/libjsapi_browser_12345.so',b'owned native fixture')
        metadata=dict(kind='private_miniapp_integration_test',appid='8001237796221269',
            archive_sha256=hashlib.sha256(archive.read_bytes()).hexdigest())
        if native:metadata['jsapi_sha256']=hashlib.sha256(b'owned native fixture').hexdigest()
        (package/'package-receipt.json').write_text(json.dumps(metadata))
        for prefix in prune.TREES:
            tree=package/prefix;tree.mkdir(parents=True)
            for n,b in files.items():(tree/n).write_bytes(b)
        if native:
            for prefix in prune.NATIVE_TREES:
                tree=package/prefix;tree.mkdir(parents=True)
                (tree/'libjsapi_browser_12345.so').write_bytes(b'owned native fixture')
        (package/'keep.log').write_text('evidence')
        return package

    def test_default_dry_run_and_explicit_cleanup_keep_archive_and_other_files(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=self.fixture(root);before=(p/prune.ARCHIVE).read_bytes()
            plan=prune.prune_package(p,root)
            self.assertEqual(len(plan['candidates']),2)
            self.assertEqual(plan['logical_bytes_removed'],0)
            self.assertTrue((p/prune.TREES[0]).is_dir())
            done=prune.prune_package(p,root,True)
            self.assertGreater(done['logical_bytes_removed'],0)
            self.assertEqual((p/prune.ARCHIVE).read_bytes(),before)
            self.assertEqual((p/'keep.log').read_text(),'evidence')
            self.assertTrue((p/'package-receipt.json').exists())
            self.assertEqual(prune.prune_package(p,root,True)['candidates'],[])

    def test_mismatch_in_second_tree_preserves_both(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=self.fixture(root)
            (p/prune.TREES[1]/'pen_browser').write_bytes(b'bad')
            with self.assertRaises(AssertionError):prune.prune_package(p,root,True)
            self.assertTrue(all((p/n).is_dir() for n in prune.TREES))

    def test_native_libraries_require_opt_in_and_remain_recoverable_from_archive(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=self.fixture(root,True);before=(p/prune.ARCHIVE).read_bytes()
            default=prune.prune_package(p,root,True)
            self.assertEqual(len(default['candidates']),2)
            self.assertTrue(all((p/n).is_dir() for n in prune.NATIVE_TREES))
            plan=prune.prune_package(p,root,native_libs=True)
            self.assertEqual(len(plan['candidates']),2);self.assertEqual(plan['logical_bytes_removed'],0)
            done=prune.prune_package(p,root,True,True)
            self.assertEqual(done['logical_bytes_removed'],2*len(b'owned native fixture'))
            self.assertTrue(all(not (p/n).exists() for n in (*prune.TREES,*prune.NATIVE_TREES)))
            self.assertEqual((p/prune.ARCHIVE).read_bytes(),before)
            self.assertEqual((p/'keep.log').read_text(),'evidence')
            self.assertEqual(prune.prune_package(p,root,True,True)['candidates'],[])
            with zipfile.ZipFile(p/prune.ARCHIVE) as z:
                self.assertEqual(z.read('libs/libjsapi_browser_12345.so'),b'owned native fixture')

    def test_bad_native_tree_or_receipt_preserves_all_runtime_and_library_copies(self):
        for fault in ('content','extra','link','metadata','missing-native'):
            with self.subTest(fault=fault),tempfile.TemporaryDirectory() as d:
                root=Path(d);p=self.fixture(root,fault!='missing-native')
                if fault!='missing-native':
                    last=p/prune.NATIVE_TREES[-1]/'libjsapi_browser_12345.so'
                    if fault=='content':last.write_bytes(b'incorrect native data')
                    elif fault=='extra':(last.parent/'keep-me').write_text('unrelated')
                    elif fault=='link':last.unlink();last.symlink_to(p/'keep.log')
                    elif fault=='metadata':
                        meta=json.loads((p/'package-receipt.json').read_text());meta['jsapi_sha256']='0'*64
                        (p/'package-receipt.json').write_text(json.dumps(meta))
                with self.assertRaises(AssertionError):prune.prune_package(p,root,True,True)
                self.assertTrue(all((p/n).is_dir() for n in prune.TREES))
                if fault!='missing-native':self.assertTrue(all((p/n).is_dir() for n in prune.NATIVE_TREES))

    def test_links_special_inventory_foreign_app_and_bad_archive_are_refused(self):
        for mode in ('file-link','parent-link','extra','appid','retired-appid','hash','duplicate','outside'):
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as d:
                root=Path(d);p=self.fixture(root);first=p/prune.TREES[0]
                if mode=='file-link':
                    f=first/'pen_browser';f.unlink();f.symlink_to(p/'keep.log')
                elif mode=='parent-link':
                    import shutil
                    shutil.rmtree(p/'.falcon_');(p/'.falcon_').symlink_to(first,target_is_directory=True)
                elif mode=='extra':(first/'unexpected').write_text('keep')
                elif mode in ('appid','retired-appid'):
                    meta=json.loads((p/'package-receipt.json').read_text())
                    meta['appid']='8001779591038450' if mode=='retired-appid' else '8449'
                    (p/'package-receipt.json').write_text(json.dumps(meta))
                elif mode=='hash':(p/prune.ARCHIVE).write_bytes(b'changed')
                elif mode=='duplicate':
                    import warnings
                    with warnings.catch_warnings(),zipfile.ZipFile(p/prune.ARCHIVE,'a') as z:
                        warnings.simplefilter('ignore');z.writestr('assets/browser-runtime/pen_browser',b'fixture elf')
                    meta=json.loads((p/'package-receipt.json').read_text());meta['archive_sha256']=hashlib.sha256((p/prune.ARCHIVE).read_bytes()).hexdigest();(p/'package-receipt.json').write_text(json.dumps(meta))
                elif mode=='outside':root=root/'other';root.mkdir()
                with self.assertRaises(AssertionError):prune.prune_package(p,root,True)
                self.assertEqual((p/'keep.log').read_text(),'evidence')
                self.assertTrue(first.is_dir())

    def test_actual_cli_refuses_a_busy_build_without_deleting(self):
        with tempfile.TemporaryDirectory() as d:
            parent=Path(d);root=parent/'packages';root.mkdir();p=self.fixture(root)
            with (parent/'build.lock').open('w') as lock:
                fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
                output=parent/'busy.json'
                done=subprocess.run([sys.executable,str(Path(prune.__file__)),'--root',str(root),
                    '--package',str(p),'--receipt',str(output),'--apply'],text=True,capture_output=True,timeout=5)
                self.assertNotEqual(done.returncode,0)
                self.assertFalse(json.loads(output.read_text())['completed'])
                self.assertTrue(all((p/tree).is_dir() for tree in prune.TREES))

    def test_change_after_hashing_cannot_delete_either_tree(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);p=self.fixture(root);original=prune.inventory;calls=0
            def change(tree):
                nonlocal calls
                calls+=1
                if calls==3:(p/prune.TREES[0]/'pen_browser').write_bytes(b'changed after validation')
                return original(tree)
            with patch.object(prune,'inventory',side_effect=change),self.assertRaisesRegex(AssertionError,'Stage changed'):
                prune.prune_package(p,root,True)
            self.assertTrue(all((p/tree).is_dir() for tree in prune.TREES))


if __name__=='__main__':
    unittest.main()
