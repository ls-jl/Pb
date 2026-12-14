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
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from native_gpu_media_recovery import validate_snapshot,verify_fixture

class GpuMediaRecoveryTests(unittest.TestCase):
    def test_independent_frame_identity_and_colors_are_required(self):
        fixture=dict(width=640,height=360,oracle=[dict(timestamp_us=index*1000,rgb=[33,150,243]) for index in range(3)])
        frame=dict(width=640,height=360,format='BGRX',timestamp=1000,rgb=[34,150,242])
        self.assertEqual(validate_snapshot(frame,fixture)['frame_index'],1)
        for key,value in (('width',1280),('format','NV12'),('timestamp',1005),('timestamp',True),
                ('rgb',[243,150,33]),('rgb',[float('nan'),150,243])):
            with self.subTest(key=key),self.assertRaises(AssertionError):validate_snapshot({**frame,key:value},fixture)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'Host media tools unavailable')
    def test_actual_generator_has_bounded_codec_and_decoded_timestamp_oracle(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'fixture'
            source=Path(__file__).with_name('generate_gpu_media_fixture.py')
            subprocess.run(['python3',str(source),'--output',str(root)],check=True,timeout=30,capture_output=True)
            record=verify_fixture(root)
            self.assertEqual(record['frames'],len(record['oracle']));self.assertEqual(record['metadata']['codec_name'],'h264')
            self.assertLess((root/'gpu-recovery-h264.mp4').stat().st_size,65536)
            self.assertNotEqual(record['oracle'][0]['rgb'],record['oracle'][30]['rgb'])
            self.assertEqual(record['oracle'][0]['rgb'],record['oracle'][60]['rgb'])
            video=root/'gpu-recovery-h264.mp4';video.write_bytes(video.read_bytes()+b'changed')
            with self.assertRaises(AssertionError):verify_fixture(root)

if __name__=='__main__':unittest.main()
