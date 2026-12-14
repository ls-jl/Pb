# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute the actual local-frame preflight, before any ADB boundary."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest
from urllib.parse import urlparse,parse_qs


class LoopbackImePreflight(unittest.TestCase):
    def test_actual_loopback_gate_requires_its_exact_local_endpoint_and_files(self):
        path=Path(__file__).with_name('miniapp_session_trial.py');tree=ast.parse(path.read_text())
        assign=next(node for node in tree.body if isinstance(node,ast.Assign) and any(
            isinstance(target,ast.Name) and target.id=='iframe_loopback' for target in node.targets))
        guard=next(node for node in tree.body if isinstance(node,ast.Assert) and ast.unparse(node.test).startswith('not iframe_loopback'))
        code=compile(ast.Module(body=[assign,guard],type_ignores=[]),str(path),'exec')
        good=dict(iframe_actions=True,media_fixture_directory='/owned',gpu_actions=False)
        def run(url,**change):
            scope=dict(args=SimpleNamespace(**{**good,**change}),fixture_url=url,urlparse=urlparse,parse_qs=parse_qs)
            exec(code,scope);return scope['iframe_loopback']
        self.assertTrue(run('http://127.0.0.1:49153/input-seat.html?iframe=1'))
        self.assertTrue(run('http://127.0.0.1:49153/input-seat.html?iframe=1&gpu=1',gpu_actions=True))
        for url in ('https://127.0.0.1:49153/input-seat.html?iframe=1',
            'http://127.0.0.1:49154/input-seat.html?iframe=1',
            'http://user:password@127.0.0.1:49153/input-seat.html?iframe=1',
            'http://127.0.0.1:49153/other.html?iframe=1',
            'http://127.0.0.1:49153/input-seat.html?iframe=1&extra=1',
            'http://127.0.0.1:49153/input-seat.html?iframe=1#other'):
            with self.subTest(url=url),self.assertRaises(AssertionError):run(url)
        with self.assertRaises(AssertionError):run('http://127.0.0.1:49153/input-seat.html?iframe=1',media_fixture_directory=None)
        self.assertFalse(run('http://192.168.100.110:49153/input-seat.html?iframe=1'))


if __name__=='__main__':unittest.main()
