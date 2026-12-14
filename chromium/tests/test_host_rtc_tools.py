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
"""Identity and loader isolation checks; no APT, GI, network or device access."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from host_rtc_tools import verify_host_tools,environment
from prepare_host_rtc import digest,PACKAGES,PLUGINS


class HostToolsTest(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory();self.root=Path(self.directory.name)
        for name in ('downloads','prefix','plugins','sources'):(self.root/name).mkdir()
        records=[]
        for name in PACKAGES:
            path=self.root/'downloads'/(name+'.deb');path.write_text(name)
            records.append(dict(package=name,sha256=digest(path)))
        plugins=[]
        for name in PLUGINS:
            filename='libgst'+name+'.so';source=self.root/'sources'/filename;source.write_text(name)
            (self.root/'plugins'/filename).write_bytes(source.read_bytes())
            plugins.append(dict(file=filename,source=str(source),sha256=digest(source)))
        library=self.root/'prefix'/'lib.so.1';library.write_text('sealed library')
        (self.root/'prefix'/'lib.so').symlink_to('lib.so.1')
        files=[dict(path=name,sha256=digest(self.root/'prefix'/name),link='lib.so.1' if name=='lib.so' else None)
            for name in ('lib.so','lib.so.1')]
        self.record=dict(kind='private-host-rtc-tools',system_installed=False,browser_runtime_payload=False,
            generator_sha256=digest(Path(__file__).with_name('prepare_host_rtc.py')),
            packages=records,plugins=plugins,files=files,links=[dict(path='lib.so',target='lib.so.1')])
        (self.root/'host-tools.json').write_text(json.dumps(self.record))

    def tearDown(self):self.directory.cleanup()

    def test_matching_inventory_passes_but_changed_payload_does_not(self):
        self.assertEqual(verify_host_tools(self.root),self.record)
        (self.root/'prefix'/'lib.so.1').write_text('modified')
        with self.assertRaises(AssertionError):verify_host_tools(self.root)

    def test_extra_package_or_plugin_is_rejected(self):
        (self.root/'downloads'/'extra.deb').write_text(PACKAGES[0])
        with self.assertRaises(AssertionError):verify_host_tools(self.root)
        (self.root/'downloads'/'extra.deb').unlink()
        (self.root/'plugins'/'unexpected.so').write_text('plugin')
        with self.assertRaises(AssertionError):verify_host_tools(self.root)

    def test_links_cannot_escape_or_change_even_to_the_same_bytes(self):
        link=self.root/'prefix'/'lib.so';link.unlink();link.symlink_to('../sources/libgstapp.so')
        with self.assertRaises(AssertionError):verify_host_tools(self.root)
        (self.root/'prefix'/'alias').mkdir()
        link.unlink();link.symlink_to('alias/../lib.so.1')
        with self.assertRaises(AssertionError):verify_host_tools(self.root)

    def test_environment_does_not_inherit_mali_or_python_or_gst_overrides(self):
        with patch.dict(os.environ,dict(LD_PRELOAD='/mali.so',LD_LIBRARY_PATH='/mali',PYTHONPATH='/foreign',
                PYTHONHOME='/foreign',GST_PLUGIN_PATH_1_0='/foreign',GST_REGISTRY_1_0='/foreign')):
            env=environment(self.root)
        for name in ('LD_PRELOAD','PYTHONPATH','PYTHONHOME','GST_PLUGIN_PATH_1_0','GST_REGISTRY_1_0'):
            self.assertNotIn(name,env)
        self.assertEqual(env['GST_PLUGIN_SYSTEM_PATH'],'')
        self.assertEqual(env['GST_PLUGIN_PATH'],str(self.root/'plugins'))
        self.assertNotIn('/mali',env['LD_LIBRARY_PATH'])


if __name__=='__main__':unittest.main()
