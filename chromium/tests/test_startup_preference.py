# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run the production read-only startup preference under sanitizers."""
import ast
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix='pen-startup-test-') as folder:
    binary = Path(folder) / 'test'
    subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra', '-Werror',
        '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
        '-I'+str(ROOT/'chromium/embedder'), '-I'+str(ROOT/'chromium/shared'),
        str(ROOT/'chromium/tests/startup_preference_test.cc'), '-lsqlite3', '-o', str(binary)], check=True, timeout=60)
    subprocess.run([str(binary)], check=True, timeout=20, env=dict(os.environ,
        ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
    chromium=Path(os.environ.get('CHROMIUM_SOURCE','/srv/Pb-build/research/chromium/chromium-150'))
    sqlite=chromium/'third_party/sqlite/src/amalgamation/sqlite3.c'
    if sqlite.is_file():
        # The system library auto-initializes and masked the production crash.
        # Link the real pinned amalgamation with Chromium's critical build flag.
        flags=chromium/'third_party/sqlite/sqlite_chromium_configuration_flags.gni'
        assert '"SQLITE_OMIT_AUTOINIT"' in flags.read_text()
        defines=ast.literal_eval(flags.read_text().split('sqlite_chromium_configuration_flags =',1)[1].strip())
        assert isinstance(defines,list) and all(isinstance(flag,str) and flag.startswith('SQLITE_') for flag in defines)
        common=ast.literal_eval((chromium/'third_party/sqlite/sqlite_common_configuration_flags.gni').read_text().split(
            'sqlite_common_configuration_flags =',1)[1].strip())
        assert 'SQLITE_DEFAULT_LOCKING_MODE=1' in common and 'SQLITE_THREADSAFE=1' in common
        defines+=['SQLITE_DEFAULT_LOCKING_MODE=1','SQLITE_THREADSAFE=1']
        obj=Path(folder)/'sqlite.o'
        subprocess.run(['cc','-O1','-g',*['-D'+flag for flag in defines],'-DSQLITE_THREADSAFE=1',
            '-DSQLITE_OMIT_LOAD_EXTENSION','-fsanitize=address,undefined','-fno-pie',
            '-c',str(sqlite),'-o',str(obj)],check=True,timeout=180)
        native=Path(folder)/'no-autoinit'
        subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
            '-fsanitize=address,undefined','-fno-pie','-no-pie',
            '-I'+str(ROOT/'chromium/embedder'),'-I'+str(ROOT/'chromium/shared'),
            str(ROOT/'chromium/tests/startup_preference_test.cc'),str(obj),'-lpthread','-ldl','-lm',
            '-o',str(native)],check=True,timeout=60)
        subprocess.run([str(native)],check=True,timeout=20,env=dict(os.environ,
            ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
        print('Actual Chromium SQLite with OMIT_AUTOINIT and EXCLUSIVE default: cold/WAL reads passed')
    else:
        print('SKIP no-autoinit source check: provide CHROMIUM_SOURCE')
print('Startup preference: missing/default, Profile isolation, WAL, damaged database, invalid value/schema, symlinks and orphaned state passed')
