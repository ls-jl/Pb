# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Replay0480 and execute the actual GBM allocation/blocklist methods."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

PROJECT=Path(__file__).resolve().parents[2]
SOURCE=Path(os.environ.get('CHROMIUM_SOURCE','/srv/Pb-build/research/chromium/chromium-150'))
SDK=Path(os.environ.get('CHROMIUM_SDK_ROOT','/srv/Pb-build/sdk'))/'debian12-arm64'
BASE='d3091a1912a6669eb7bf4afac17352c9c314b04d'
UNIT='ui/gfx/linux/gbm_wrapper.cc'
ORIGINAL='982cadbf770a4149c6f54746e85cc2c44c0aad60e3aa059e6ee90adcebfd6a54'
PATCH=PROJECT/'chromium/patches/0480-retry-allowed-linear-gbm-allocation.patch'


def methods(text):
    start=text.index('  std::unique_ptr<ui::GbmBuffer> CreateBufferWithModifiers(')
    end=text.index('  std::unique_ptr<ui::GbmBuffer> CreateBufferFromHandle(',start)
    helpers=text[text.index('  std::vector<uint64_t> GetFilteredModifiers('):text.index('  const ScopedGbmDevice device_;')]
    return text[start:end],helpers


class LinearFallback(unittest.TestCase):
    def test_replayed_actual_methods_and_fault_cleanup(self):
        self.assertEqual(subprocess.check_output(['git','-C',str(SOURCE),'rev-parse','HEAD'],text=True).strip(),BASE)
        original=subprocess.check_output(['git','-C',str(SOURCE),'show',BASE+':'+UNIT],text=True)
        self.assertEqual(hashlib.sha256(original.encode()).hexdigest(),ORIGINAL)
        candidate=(SOURCE/UNIT).read_text();fixture=(PROJECT/'chromium/tests/gbm-linear-fallback-fixture.cc').read_text()
        outcomes=[]
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);unit=root/UNIT;unit.parent.mkdir(parents=True);unit.write_text(original)
            subprocess.run(['git','apply','--check','--whitespace=error-all',str(PATCH)],cwd=root,check=True)
            subprocess.run(['git','apply','--whitespace=error-all',str(PATCH)],cwd=root,check=True)
            self.assertEqual(unit.read_text(),candidate)
            self.assertEqual(methods(original)[1],methods(candidate)[1],'Blocklist semantics changed')
            for label,text,cases in (
                ('original',original,['linear','bad_planes']),
                ('candidate',candidate,['linear','reuse_verify','no_linear','blocked_linear','singleton_reject',
                 'mixed_success','import_fail','fullsize_fail','bad_planes','zero_planes','max_planes',
                 'fd_fail','second_fd_fail','reported_other','empty','alias_import'])):
                allocation,helpers=methods(text)
                source=root/(label+'.cc');source.write_text(fixture.replace('/* ACTUAL_ALLOCATION_METHOD */',allocation).replace('/* ACTUAL_BLOCKLIST_METHODS */',helpers))
                binary=root/label
                subprocess.run(['c++','-std=c++20','-O1','-g','-Wall','-Wextra','-Werror',
                    '-Wno-missing-field-initializers',
                    '-fsanitize=address,undefined','-fno-pie','-no-pie','-idirafter',str(SDK/'usr/include'),
                    '-I'+str(SDK/'usr/include/libdrm'),str(source),'-o',str(binary)],check=True,timeout=60)
                for case in cases:
                    with self.subTest(implementation=label,case=case):
                        run=subprocess.run([str(binary),case],capture_output=True,text=True,timeout=10,
                            env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:abort_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
                        outcomes.append(dict(implementation=label,case=case,exit_code=run.returncode,
                            stdout=run.stdout,stderr=run.stderr))
                        if label=='original':
                            self.assertNotEqual(run.returncode,0)
                            self.assertIn('LINEAR_RETRY_OR_GUARD_NOT_REACHED' if case=='linear' else 'runtime error:',run.stderr)
                        else:self.assertEqual(run.returncode,0,run.stdout+run.stderr)
        if os.environ.get('GBM_LINEAR_TEST_RECEIPT'):
            path=Path(os.environ['GBM_LINEAR_TEST_RECEIPT']);self.assertFalse(path.exists())
            with path.open('x') as stream:
                json.dump(dict(kind='actual_gbm_allocation_method_test_v1',baseline=BASE,
                    original_sha256=ORIGINAL,candidate_sha256=hashlib.sha256(candidate.encode()).hexdigest(),
                    patch_sha256=hashlib.sha256(PATCH.read_bytes()).hexdigest(),
                    fixture_sha256=hashlib.sha256(fixture.encode()).hexdigest(),outcomes=outcomes,
                    boundaries_mocked=['GBM allocation/import/export/reference API','logging','GbmBuffer wrapper','size and checked-cast types'],
                    whole_engine_sanitized=False,hardware_accepted=False),stream,indent=2)
                stream.write('\n')


if __name__=='__main__':
    if not SOURCE.is_dir():print('SKIP actual GBM method test: provide CHROMIUM_SOURCE; no download')
    else:unittest.main()
