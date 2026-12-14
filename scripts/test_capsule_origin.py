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
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import capsule_origin as origin

ROOT=Path(__file__).resolve().parents[1]


class CapsuleOrigin(unittest.TestCase):
    def test_actual_reviewed_header_only_changes(self):
        self.assertEqual(set(origin.approved(ROOT)),origin.PATHS)

    def test_later_code_cannot_inherit_this_exact_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            record=json.loads((ROOT/origin.RECORD).read_bytes())
            for name in origin.PATHS:
                target=root/name;target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes((ROOT/name).read_bytes())
            note=root/origin.RECORD;note.parent.mkdir(parents=True);note.write_text(json.dumps(record))
            originals={n:__import__('subprocess').check_output(['git','show',record['base_revision']+':'+n],cwd=ROOT)
                       for n in origin.PATHS}
            def git(args,**kw):return originals[args[-1].split(':',1)[1]]
            with patch('subprocess.check_output',side_effect=git):
                self.assertEqual(set(origin.approved(root)),origin.PATHS)
                target=root/'chromium/embedder/pen_capsule.h'
                target.write_bytes(target.read_bytes()+b'// unreviewed change\n')
                with self.assertRaises(ValueError):origin.approved(root)


if __name__=='__main__':unittest.main()
