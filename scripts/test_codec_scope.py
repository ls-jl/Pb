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
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import audit_codec_scope as audit


class CodecScope(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.config = self.root/audit.CONFIG
        (self.config/'libavcodec').mkdir(parents=True)
        self.table = self.config/'libavcodec/codec_list.c'
        self.table.write_text('&ff_aac_decoder,\n')
        (self.config/'config_components.h').write_text('#define CONFIG_AAC_DECODER 1\n')
        self.report = {'dependencies': {p.relative_to(self.root).as_posix():
                       hashlib.sha256(p.read_bytes()).hexdigest() for p in (self.table, self.config/'config_components.h')}}

    def test_wrong_hash(self):
        self.table.write_text('&ff_hevc_decoder,\n')
        with self.assertRaisesRegex(ValueError, 'Wrong FFmpeg'):
            audit.registry(self.root, self.report)

    def test_wrong_registration(self):
        self.table.write_text('&ff_hevc_decoder,\n')
        self.report['dependencies'][audit.CONFIG+'libavcodec/codec_list.c'] = hashlib.sha256(self.table.read_bytes()).hexdigest()
        with self.assertRaisesRegex(ValueError, 'Unconfirmed'):
            audit.registry(self.root, self.report)

    def test_binary_binding(self):
        proof = json.dumps(self.report).encode()
        mpp = {'inputs': {'mpp_revision': 'test'}}
        paths = ['pen_browser', 'lib/libpen_mpp.so.1', 'lib/libpen_mpp_encoder.so.2']
        manifest = dict(mpp_hevc=False, source=dict(revision='test'), mpp_backend='direct',
                        direct_mpp_inputs=mpp, mpp_encoder_inputs=mpp, unstripped_content_sha256='test',
                        engine_build=dict(outputs=dict(pen_browser='test'),
                                          inputs=dict(ffmpeg_inputs=hashlib.sha256(proof).hexdigest())),
                        files=[dict(path=p, sha256=hashlib.sha256(p.encode()).hexdigest()) for p in paths])
        amr = self.root/'test.amr'
        for changed in [None, *paths]:
            with zipfile.ZipFile(amr, 'w') as z:
                z.writestr(audit.PREFIX+'runtime-manifest.json', json.dumps(manifest))
                for p in paths:
                    z.writestr(audit.PREFIX+p, 'changed' if p == changed else p)
            with patch.object(audit, 'expected_report', return_value=proof):
                if changed:
                    with self.assertRaisesRegex(ValueError, 'Binary differs'):
                        audit.inspect(amr, self.root)
                else:
                    self.assertEqual(audit.inspect(amr, self.root)['ffmpeg'], dict(decoder=['aac'], encoder=[]))


if __name__ == '__main__':
    unittest.main()
