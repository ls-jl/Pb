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
import hashlib,io,json,subprocess,tarfile,tempfile
from pathlib import Path
import unittest
import verify_source_material_set as v
import verify_browser_source_closure as c


class Materials(unittest.TestCase):
    def test_path_and_inventory_are_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'source').write_bytes(b'code')
            self.assertEqual(set(v.inventory(root)),{'source'})
            for name in ('../outside','/etc/passwd'):
                with self.assertRaises(ValueError):v.member(root,name)
            (root/'alias').symlink_to('source')
            with self.assertRaises(ValueError):v.inventory(root)

    def test_project_contract_must_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'source.zst'
            with file.open('wb') as f:
                p=subprocess.Popen(['zstd','-q','-c'],stdin=subprocess.PIPE,stdout=f)
                with tarfile.open(fileobj=p.stdin,mode='w|') as t:
                    r=tarfile.TarInfo('project/code');r.size=4;t.addfile(r,io.BytesIO(b'code'))
                p.stdin.close();self.assertEqual(p.wait(),0)
            v.project_inputs(file,{'code':hashlib.sha256(b'code').hexdigest()})
            with self.assertRaises(ValueError):v.project_inputs(file,{'code':'0'*64})
            with self.assertRaises(ValueError):v.project_inputs(file,{'missing':'0'*64})

    def test_aliases_cannot_escape_or_loop(self):
        with self.assertRaises(ValueError):c.resolve({'a':dict(link='../outside')},'a')
        with self.assertRaises(ValueError):c.resolve({'a':dict(link='b'),'b':dict(link='a')},'a')
        self.assertEqual(c.resolve({'a':dict(link='b'),'b':dict(sha256='hash')},'a'),dict(sha256='hash'))


if __name__=='__main__':unittest.main()
