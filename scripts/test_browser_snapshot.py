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
import collect_browser_snapshot as src


class SnapshotTests(unittest.TestCase):
    def test_files_and_broken_in_tree_aliases_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);source=root/'src';source.mkdir()
            (source/'code.cc').write_text('source')
            (source/'alias').symlink_to('code.cc')
            (source/'other-platform').symlink_to('missing/sdk')
            (source/'.git').mkdir();(source/'.git/private').write_text('excluded')
            (source/'out').mkdir();(source/'out/engine').write_text('excluded')
            archive=root/'source.tar.zst';manifest=root/'source.json'
            with patch('subprocess.check_output', return_value='a'*40+'\n'):
                result=src.collect(source,archive,manifest)
            self.assertEqual(set(result['files']),{'alias','other-platform','code.cc'})
            self.assertEqual(src.verify(archive,manifest),3)
            data=json.loads(manifest.read_bytes())
            data['files']['code.cc']['sha256']='0'*64
            manifest.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                src.verify(archive,manifest)

    def test_alias_escape_and_private_input_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'source';root.mkdir()
            (root/'link').symlink_to('../outside')
            with self.assertRaises(ValueError):
                list(src.regular_files(root))
            (root/'link').unlink()
            (root/'.env').write_text('private')
            with self.assertRaises(ValueError):
                list(src.regular_files(root))


if __name__=='__main__':unittest.main()
