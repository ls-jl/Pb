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
"""Run the real host generator and enforce its browser fixture identity."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from native_hevc_checks import verify_fixture


class HevcFixtureTests(unittest.TestCase):
    def test_generated_main8_source_and_payload_cannot_drift(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'fixture'
            subprocess.run([sys.executable,str(Path(__file__).with_name('generate_hevc_browser_fixture.py')),
                '--output',str(root)],check=True,timeout=30,stdout=subprocess.DEVNULL)
            record=verify_fixture(root)
            self.assertEqual(record['frames'],60)
            packets=json.loads((root/'hevc-packets.json').read_text())
            self.assertEqual(len(packets['frames']),12)
            self.assertEqual([row['timestamp'] for row in packets['frames']],list(range(0,1200000,100000)))
            for frame in packets['frames']:
                self.assertEqual([(p['x'],p['y']) for p in frame['colors']],[(72,72),(136,72),(200,72)])
                self.assertEqual(len({tuple(p['rgb']) for p in frame['colors']}),3)
                self.assertTrue(all(p['yuv'][1]!=p['yuv'][2] for p in frame['colors']))
            payload=root/'hevc-main8.mp4';original=payload.read_bytes();payload.write_bytes(original+b'changed')
            with self.assertRaises(AssertionError):verify_fixture(root)
            payload.write_bytes(original)
            metadata=root/'fixture-manifest.json'
            record['metadata']['streams'][0]['profile']='Main 10';metadata.write_text(json.dumps(record))
            with self.assertRaises(AssertionError):verify_fixture(root)


if __name__=='__main__':unittest.main()
