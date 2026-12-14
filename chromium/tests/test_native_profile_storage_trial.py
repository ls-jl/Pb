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
"""Real seed database and host-only input gates; never contacts a device."""
import contextlib
import io
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import native_profile_storage_trial as trial


class StorageTrialInputs(unittest.TestCase):
    def test_real_store_seed_is_private_complete_and_never_overwrites(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);binary=root/'seed';data=root/'owned'
            flags=subprocess.check_output(['pkg-config','--cflags','--libs','sqlite3','glib-2.0'],text=True).split()
            subprocess.run(['c++','-std=c++20','-O1','-Wall','-Wextra','-Werror',
                '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(trial.PROJECT/'chromium/embedder'),
                str(trial.PROJECT/'chromium/tests/profile_storage_seed.cc'),
                str(trial.PROJECT/'chromium/embedder/pen_browser_store.cc'),*flags,'-o',str(binary)],check=True,timeout=45)
            env=dict(os.environ,ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1')
            subprocess.run([str(binary),str(data)],check=True,env=env,timeout=10)
            seed=data/'browser.sqlite3';before=trial.digest(seed)
            self.assertEqual(data.stat().st_mode&0o777,0o700);self.assertEqual(seed.stat().st_mode&0o777,0o600)
            with sqlite3.connect(seed) as database:
                self.assertEqual(database.execute('SELECT kind,position,url FROM tab_navigation ORDER BY kind').fetchall(),
                    [(0,0,'about:blank#back'),(1,0,'about:blank#forward')])
                self.assertEqual(database.execute('SELECT logical_id,url,active FROM tabs ORDER BY position').fetchall(),
                    [(1,'about:blank#first',1),(2,'about:blank#second',0)])
                self.assertEqual(database.execute('SELECT count(*) FROM visits').fetchone(),(1,))
                self.assertEqual(database.execute('SELECT count(*) FROM bookmarks').fetchone(),(1,))
                dump_before='\n'.join(database.iterdump())
                database.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('engine','chromium')")
                dump_reordered='\n'.join(database.iterdump())
                self.assertNotEqual(dump_before,dump_reordered)
                self.assertEqual(trial.database_rows(dump_before),trial.database_rows(dump_reordered))
                database.execute("UPDATE tabs SET title='lost data' WHERE logical_id=1")
                self.assertNotEqual(trial.database_rows(dump_before),trial.database_rows('\n'.join(database.iterdump())))
                database.rollback()
            self.assertEqual(subprocess.run([str(binary),str(data)],env=env,timeout=10).returncode,3)
            self.assertEqual(before,trial.digest(seed))
            runtime=root/'runtime';runtime.mkdir();(runtime/'pen_browser').write_bytes(b'host-only fixture, not an ELF')
            manifest=dict(engine='pen_browser',distribution_variant='cpu-clean',files=[
                dict(path='pen_browser',sha256=trial.digest(runtime/'pen_browser'))],embedder_inputs={
                'pen_browser/'+name:trial.digest(trial.PROJECT/'chromium/embedder'/name) for name in (
                    'pen_browser_context.cc','pen_browser_context.h','pen_browser_main_parts.cc','pen_cookie_key.h')})
            path=runtime/'runtime-manifest.json';path.write_text(json.dumps(manifest))
            trial.validate_inputs(runtime,seed)
            budget=trial.space_budget(runtime,seed)
            self.assertEqual(budget['reserve_bytes'],512*1024**2)
            self.assertEqual(budget['log_cache_allowance'],64*1024**2)
            self.assertEqual(budget['required_bytes'],budget['payload_bytes']+576*1024**2)
            self.assertGreaterEqual(budget['payload_bytes'],seed.stat().st_size*len(trial.FAULTS))
            (runtime/'linked').symlink_to(seed)
            with self.assertRaisesRegex(AssertionError,'Linked/special'):trial.space_budget(runtime,seed)
            (runtime/'linked').unlink()
            for mutation in ('engine','source','version','seed'):
                with self.subTest(mutation=mutation):
                    if mutation=='engine':(runtime/'pen_browser').write_bytes(b'other')
                    elif mutation=='source':
                        manifest['embedder_inputs']['pen_browser/pen_cookie_key.h']='0'*64;path.write_text(json.dumps(manifest))
                    elif mutation=='version':
                        with sqlite3.connect(seed) as database:database.execute('PRAGMA user_version=0')
                    else:
                        with sqlite3.connect(seed) as database:database.execute('DELETE FROM tabs')
                    with patch.object(trial.subprocess,'check_output') as adb:
                        with self.assertRaises(AssertionError):trial.validate_inputs(runtime,seed)
                        adb.assert_not_called()
                    (runtime/'pen_browser').write_bytes(b'host-only fixture, not an ELF')
                    manifest['embedder_inputs']['pen_browser/pen_cookie_key.h']=trial.digest(trial.PROJECT/'chromium/embedder/pen_cookie_key.h')
                    path.write_text(json.dumps(manifest))
                    with sqlite3.connect(seed) as database:database.execute('PRAGMA user_version=1')

    def test_unknown_serial_is_rejected_before_adb(self):
        with patch('sys.argv',['trial','--serial','unapproved-phone']), \
                patch.object(trial.subprocess,'check_output') as adb,contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as error:trial.main()
            self.assertEqual(error.exception.code,2);adb.assert_not_called()


if __name__=='__main__':unittest.main()
