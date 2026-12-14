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
"""RGA runtime contracts, source delivery and bounded diagnostic admission."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import rga_output_policy as policy
from rga_source import archive_source


class OutputPolicy(unittest.TestCase):
    def test_launch_is_explicit_and_bounded(self):
        policy.verify_launch({},'off',False,0)
        manifest={'rga_output':policy.VERSION}
        for gpu in ('auto','required'):
            for timeout in (15,600):policy.verify_launch(manifest,gpu,True,timeout)
        for gpu,diagnostic,timeout in (('off',True,60),('auto',False,60),('auto',True,0),('auto',True,601)):
            with self.assertRaises(ValueError):policy.verify_launch(manifest,gpu,diagnostic,timeout)
        for version in (False,0,'unknown'):
            with self.assertRaises(ValueError):policy.verify_launch({'rga_output':version},'auto',True,60)
        for diagnostic,timeout in (('yes',60),(1,60),(True,True),(True,'60')):
            with self.assertRaises(ValueError):policy.verify_launch(manifest,'auto',diagnostic,timeout)

    def test_payload_and_source_binding(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);runtime=root/'runtime';runtime.mkdir()
            source=root/'source';source.mkdir();(source/'COPYING').write_text('fixture notice\n')
            files={'COPYING':policy.digest(source/'COPYING')}
            spec=root/'spec.json';spec.write_text(json.dumps({'notices':files}))
            lock=root/'lock.json';lock.write_text(json.dumps({'files':files}))
            library=runtime/policy.LIBRARY;library.parent.mkdir(parents=True);library.write_bytes(b'fixture library')
            archive=runtime/'share/sources/rga/librga-source.tar.gz';archive.parent.mkdir(parents=True)
            archive_source(source,files,archive)
            notice=runtime/'share/licenses/rga/COPYING';notice.parent.mkdir(parents=True);notice.write_text('fixture notice\n')
            (runtime/'rga-output').write_text(policy.VERSION+'\n')
            for path in (library,archive,notice,runtime/'rga-output'):path.chmod(0o644)
            selected={'lib/librga.so.2':policy.digest(library),
                'share/sources/librga-source.tar.gz':policy.digest(archive),'licenses/rga/COPYING':policy.digest(notice)}
            inputs={'kind':'rga_source_candidate_v1','source_spec_sha256':policy.digest(spec),
                'source_lock_sha256':policy.digest(lock),'input_fingerprint':'f'*64,'files':selected,'source':{'notices':files}}
            info={'version':policy.VERSION,'input_fingerprint':'f'*64,'library_sha256':policy.digest(library)}
            manifest={'rga_output':policy.VERSION,'engine':'pen_browser','distribution_variant':'gpu-private',
                'wayland_sync_file':True,'platform':{'available':'cooperative','build':{'rga_output':info,
                    'compile_command':['clang','-DPEN_RGA_OUTPUT_TRIAL']}},'rga_output_inputs':inputs}
            with patch.object(policy,'SPEC',spec),patch.object(policy,'LOCK',lock):
                policy.verify_runtime(runtime,manifest)
                for key,value in (('engine','content_shell'),('distribution_variant','cpu-clean'),('wayland_sync_file',False)):
                    changed=copy.deepcopy(manifest);changed[key]=value
                    with self.assertRaises(ValueError):policy.verify_runtime(runtime,changed)
                changed=copy.deepcopy(manifest);changed['platform']['build']['rga_output']['version']='unknown'
                with self.assertRaises(ValueError):policy.verify_runtime(runtime,changed)
                library.chmod(0o666)
                with self.assertRaises(ValueError):policy.verify_runtime(runtime,manifest)
                library.chmod(0o644);notice.write_text('changed notice\n')
                with self.assertRaises(ValueError):policy.verify_runtime(runtime,manifest)
                with self.assertRaisesRegex(ValueError,'Unmarked'):
                    (runtime/'rga-output').unlink();policy.verify_runtime(runtime,{})


if __name__=='__main__':unittest.main()
