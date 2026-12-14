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
import ast
import copy
from pathlib import Path
from types import SimpleNamespace
import unittest
from native_input_resync import validate_fault


class InputResync(unittest.TestCase):
    def test_only_proven_short_resumed_real_overrun_is_accepted(self):
        good=dict(complete=True,resumed=True,idle_after=True,axes_restored=True,
            frames=4096,observer_dropped=1,elapsed_us=50000,up_age_us=100000)
        validate_fault(good)
        for key in good:
            bad=copy.deepcopy(good);bad[key]=False if type(bad[key]) is bool else -1
            with self.assertRaises(AssertionError):validate_fault(bad)
        for patch in (dict(observer_dropped=True),dict(elapsed_us=150001),dict(up_age_us=300001),
            dict(frames=4095),dict(observer_dropped=0),dict(elapsed_us=150000,up_age_us=300000)):
            with self.assertRaises(AssertionError):validate_fault({**good,**patch})

    def test_actual_cli_guard_keeps_other_workloads_out(self):
        main=next(node for node in ast.parse(Path(__file__).with_name('miniapp_rotation_trial.py').read_text()).body
            if isinstance(node,ast.FunctionDef) and node.name=='main')
        guard=next(node for node in main.body if isinstance(node,ast.Assert) and ast.unparse(node.test).startswith('not args.input_resync_actions'))
        fields={node.attr for node in ast.walk(guard) if isinstance(node,ast.Attribute) and isinstance(node.value,ast.Name) and node.value.id=='args'}
        good={key:False for key in fields};good.update(input_resync_actions=True,device_profile='y07',gpu_actions=True,fixture_directory='/owned')
        code=compile(ast.Module(body=[guard],type_ignores=[]),'<actual-input-resync-guard>','exec')
        exec(code,{'args':SimpleNamespace(**good)})
        for key in fields-{'input_resync_actions'}:
            bad={**good,key:False if good[key] else True}
            if key=='device_profile':bad[key]='x7-landscape'
            with self.assertRaises(AssertionError):exec(code,{'args':SimpleNamespace(**bad)})


if __name__=='__main__':unittest.main()
