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
"""Test the real test-data initializer with the production BrowserStore."""
import hashlib
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]


class StartupFixtureTest(unittest.TestCase):
    def test_fresh_seed_and_existing_database_refusal(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);program=root/'startup-fixture';directory=root/'fresh'
            libraries=subprocess.check_output(['pkg-config','--cflags','--libs','sqlite3','glib-2.0'],text=True).split()
            subprocess.run(['c++','-std=c++17','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
                '-fno-pie','-no-pie','-I'+str(ROOT/'embedder'),str(ROOT/'tests/browser_startup_fixture.cc'),
                str(ROOT/'embedder/pen_browser_store.cc'),*libraries,'-o',str(program)],check=True,timeout=30)
            environment=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:handle_segv=0:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1')
            url='http://127.0.0.1:49153/settings-seat.html'
            first=subprocess.run([str(program),str(directory),url],env=environment,text=True,capture_output=True,timeout=10)
            self.assertEqual(first.returncode,0,first.stderr)
            self.assertEqual(first.stdout,'STARTUP_FIXTURE_CREATED\n')
            database=directory/'browser.sqlite3'
            with sqlite3.connect('file:'+str(database)+'?mode=ro',uri=True) as reader:
                self.assertEqual(reader.execute('SELECT logical_id,url,active FROM tabs ORDER BY position').fetchall(),
                    [(1,url+'?tab=1',0),(2,url+'?tab=2',1)])
                self.assertEqual(reader.execute("SELECT value FROM profile_settings WHERE key='home_url'").fetchall(),[(url+'?home=initial',)])
            before=hashlib.sha256(database.read_bytes()).hexdigest()
            again=subprocess.run([str(program),str(directory),url],env=environment,capture_output=True,timeout=10)
            self.assertEqual(again.returncode,3)
            self.assertEqual(hashlib.sha256(database.read_bytes()).hexdigest(),before)
            self.assertEqual(database.stat().st_mode&0o777,0o600)
            library=root/'library'
            seeded=subprocess.run([str(program),str(library),'http://127.0.0.1:49153/library-seat.html','library'],
                env=environment,capture_output=True,timeout=10)
            self.assertEqual(seeded.returncode,0,seeded.stderr)
            with sqlite3.connect('file:'+str(library/'browser.sqlite3')+'?mode=ro',uri=True) as reader:
                self.assertEqual(reader.execute('SELECT count(*) FROM tabs').fetchone()[0],0)
                self.assertEqual(reader.execute("SELECT value FROM profile_settings WHERE key='home_url'").fetchone()[0],
                    'http://127.0.0.1:49153/library-seat.html?page=home')
            crash=root/'crash';url='http://192.168.100.110:49153/ime-controls.html?crash=1'
            seeded=subprocess.run([str(program),str(crash),url,'crash'],env=environment,capture_output=True,timeout=10)
            self.assertEqual(seeded.returncode,0,seeded.stderr)
            with sqlite3.connect('file:'+str(crash/'browser.sqlite3')+'?mode=ro',uri=True) as reader:
                self.assertEqual(reader.execute('SELECT count(*) FROM tabs').fetchone()[0],0)
                self.assertEqual(reader.execute("SELECT value FROM profile_settings WHERE key='home_url'").fetchone()[0],url+'&home=1')
            before=hashlib.sha256((crash/'browser.sqlite3').read_bytes()).hexdigest()
            again=subprocess.run([str(program),str(crash),url,'crash'],env=environment,capture_output=True,timeout=10)
            self.assertEqual(again.returncode,3)
            self.assertEqual(hashlib.sha256((crash/'browser.sqlite3').read_bytes()).hexdigest(),before)


if __name__=='__main__':unittest.main()
