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
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from runtime_call_audit import audit,inspect

class CallAuditTest(unittest.TestCase):
    def test_real_symbol_reference_not_strings_or_module_entry(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            source=root/'module.c';binary=root/'module.ko'
            source.write_text('const char* words="mount ptrace reboot system init_module";\n'
                'int init_module(void){return 0;}\nvoid cleanup_module(void){}\n')
            subprocess.run(['cc','-c',str(source),'-o',str(binary)],check=True)
            value=inspect(binary)
            self.assertEqual(value['imported_apis'],[])
            self.assertEqual(value['module_entrypoints'],['cleanup_module','init_module'])
            source.write_text('extern long ptrace(int,...);\nint init_module(void){return ptrace(0);}\n')
            subprocess.run(['cc','-c',str(source),'-o',str(binary)],check=True)
            self.assertEqual(inspect(binary)['imported_apis'],['ptrace'])
            self.assertIsNone(inspect(source))
            (root/'duplicate.ko').symlink_to(binary.name)
            self.assertEqual(len(audit(root)['objects']),1)

if __name__=='__main__':unittest.main()
