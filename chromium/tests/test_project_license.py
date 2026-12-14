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
"""Original-code license routing, without editing third-party grants."""
import hashlib
import json
from pathlib import Path
import re
import unittest

ROOT=Path(__file__).resolve().parents[2]
EXPRESSION='AGPL-3.0-only OR LicenseRef-Pb-Alternative'
MARKER=b'----- BEGIN AGPL-3.0-only TEXT -----\n'
AGPL_SHA='0d96a4ff68ad6d4b6f1f30f713b18d5184912ba8dd389f86aa7710db079abcb0'
SCOPES=('src','scripts','jsapi/src','jsapi/tests','jsapi/tools','chromium/shared',
    'chromium/platform','chromium/runtime','chromium/media','chromium/encoder',
    'chromium/embedder','chromium/gpu','chromium/scripts','chromium/tests')
SUFFIXES={'.c','.cc','.cpp','.h','.inc','.js','.mjs','.cjs','.sh','.py'}

class ProjectLicenseTest(unittest.TestCase):
    def test_mali_permission_is_separate_and_identical_in_project_notices(self):
        name = 'LICENSES/Pb-Mali-Linking-Exception-1.0.txt'
        permission = (ROOT/name).read_bytes()
        prefix, agpl = (ROOT/'LICENSE').read_bytes().split(MARKER)
        self.assertEqual(prefix.count(permission), 1)
        self.assertIn(name.encode(), prefix)
        self.assertEqual(agpl, (ROOT/'LICENSES/AGPL-3.0-only.txt').read_bytes())
        self.assertIn(b'You may remove this additional permission', permission)
        self.assertIn(b'confers no rights in the Designated Driver', permission)
        self.assertNotIn(b'LicenseRef-Pb-Alternative', permission)
        cla = (ROOT/'CLA.md').read_text()
        self.assertIn('Version 1.2', cla)
        self.assertIn('保留贡献者指定的署名或笔名', cla)
        self.assertIn('不自动产生商业收入分成', cla)
        self.assertIn('不包括过去的提交', cla)
        self.assertIn(hashlib.sha256(permission).hexdigest(), cla)
        for doc in ('LICENSING.md','LICENSING.zh-CN.md','CLA.md','CONTRIBUTING.md','COPYRIGHT'):
            self.assertIn(name, (ROOT/doc).read_text(), doc)
        for source in ('gpu/mali-api-wrapper.c','gpu/mali-gbm-compat.c','platform/pen-backend.c',
                       'platform/pen-output-fence.h','runtime/pen-gpu-probe.c','runtime/pen-gpu-owner.cc',
                       'runtime/gpu-launcher.sh','runtime/pen-supervisor.cc','runtime/pen-firmware-mali.h'):
            self.assertIn(name, (ROOT/'chromium'/source).read_text()[:512], source)

    def test_complete_agpl_and_explicit_alternative_not_a_mit_grant(self):
        notice=(ROOT/'LICENSE').read_bytes()
        self.assertEqual(notice.count(MARKER),1)
        prefix,body=notice.split(MARKER)
        self.assertEqual(hashlib.sha256(body).hexdigest(),AGPL_SHA)
        self.assertIn(EXPRESSION.encode(),prefix)
        self.assertIn(b'This alternative grants no rights automatically.',prefix)
        self.assertIn(b'Third-party code',prefix)
        self.assertNotIn(b'MIT License',notice)

    def test_reviewed_original_code_has_no_mit_header(self):
        pattern=re.compile(r'^\s*(?://|/\*|#)\s*(?:Copyright[^\n]*?\s+)?'
            r'SPDX-License-Identifier: MIT\b',re.M)
        remaining=[];updated=0
        for name in SCOPES:
            for path in (ROOT/name).rglob('*'):
                if not path.is_file() or path.is_symlink() or 'vendor' in path.parts or path.suffix not in SUFFIXES:continue
                head='\n'.join(path.read_text().splitlines()[:30])
                if pattern.search(head):remaining.append(path.relative_to(ROOT).as_posix())
                updated+=int('SPDX-License-Identifier: '+EXPRESSION in head)
        self.assertFalse(remaining,remaining)
        self.assertGreaterEqual(updated,458)
        for name in ('0240-pen-alsa-single-output.patch','0460-preserve-pen-touch-clock.patch'):
            added='\n'.join(line[1:] for line in (ROOT/'chromium/patches'/name).read_text().splitlines()
                if line.startswith('+') and not line.startswith('+++'))
            self.assertNotRegex(added,pattern)
            self.assertIn(EXPRESSION,added)

    def test_standalone_addons_are_not_pb_build_inputs(self):
        for name in ('pb-bilibili','pb-douyin','build_zip.py'):
            path=ROOT/'extensions'/name
            self.assertFalse(path.exists() or path.is_symlink(),name)
        for path in ('package.json','scripts/check_repo.sh','chromium/build_miniapp.py',
                     'chromium/package_inputs.py','chromium/embedder/BUILD.gn'):
            self.assertNotRegex((ROOT/path).read_text(),r'Pb-Extensions|extensions/(?:pb-bilibili|pb-douyin|build_zip)')
        self.assertTrue((ROOT/'chromium/embedder/pen_extensions.cc').is_file())

    def test_project_metadata_and_neutral_notice_names(self):
        package=json.loads((ROOT/'package.json').read_text())
        locked=json.loads((ROOT/'package-lock.json').read_text())['packages']['']
        self.assertEqual(package['license'],'SEE LICENSE IN LICENSE')
        self.assertEqual(locked['license'],package['license'])
        for name in ('scripts/stage_gpu_runtime.sh','scripts/verify_mali_runtime.mjs',
                'chromium/mali_inputs.py','chromium/mali_experiment.py'):
            code=(ROOT/name).read_text()
            self.assertIn('WRAPPERS-LICENSE.txt',code)
            self.assertNotIn('WRAPPERS-'+'MIT.txt',code)
        code=(ROOT/'chromium/weston_supervised.py').read_text()
        self.assertIn('project-LICENSE.txt',code)
        self.assertNotIn('project-'+'MIT.txt',code)

    def test_third_party_grants_and_original_provenance_remain(self):
        for name in ('chromium/input-method/licenses/libpinyinime-LICENSE',
                'chromium/licenses/mpp-MIT.txt','chromium/licenses/meta-rockchip-MIT.txt'):
            self.assertIn('Permission is hereby granted',(ROOT/name).read_text())
        self.assertIn('Apache License',(ROOT/'chromium/input-method/licenses/PenChat-LICENSE').read_text())
        self.assertIn('END USER LICENCE AGREEMENT',(ROOT/'licenses/mali/END_USER_LICENCE_AGREEMENT.txt').read_text())
        self.assertIn('Redistribution and use',(ROOT/'chromium/embedder/LICENSE').read_text())
        origin=json.loads((ROOT/'chromium/shared/source-origins.json').read_text())
        self.assertEqual(origin['original_license'],'MIT')
        self.assertNotIn('license',origin)

if __name__=='__main__':unittest.main()
