# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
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
