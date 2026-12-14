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
"""Execute the production final-rotation block with explicit live-owner IO."""
import ast
import copy
from pathlib import Path
from types import SimpleNamespace
import unittest

import miniapp_rotation_trial as trial


class RestoredOwnerTests(unittest.TestCase):
    def execute(self,owned=True,departure=False):
        tree=ast.parse(Path(trial.__file__).read_text())
        candidates=[node for node in ast.walk(tree) if isinstance(node,ast.For) and
            isinstance(node.iter,ast.Tuple) and all(isinstance(value,ast.Constant) for value in node.iter.elts)
            and ast.literal_eval(node.iter)==('rotate90','rotate180','rotate270')]
        self.assertEqual(len(candidates),1)
        loop=candidates[0]
        parent=next(node for node in ast.walk(tree) if isinstance(node,ast.If) and loop in node.body)
        body=copy.deepcopy(parent.body)
        code=compile(ast.fix_missing_locations(ast.Module(body=body,type_ignores=[])),str(trial.__file__),'exec')
        current=dict(session='native-0');events=[]
        def rotate(mode):
            current.update(session=mode+'-new',mode=mode)
            events.append(('rotate',mode));return 1.
        def check(mode,ready):events.append(('checked',mode,current['session']))
        def observe(session,mode):
            self.assertEqual((session,mode),(current['session'],current['mode']))
            events.append(('live-owner',mode,session))
        guard=SimpleNamespace(verify_active=observe)
        exec(code,dict(args=SimpleNamespace(tab_departure_actions=departure),rotate=rotate,
            check=check,current=current,module_guard=guard,native_owned=owned))
        return events

    def test_final_native_ready_owner_is_observed_before_cleanup(self):
        events=self.execute()
        self.assertEqual(events[-2:],[('rotate','native'),('live-owner','native','native-new')])
        self.assertEqual(sum(row[0]=='checked' for row in events),3)

    def test_foreign_or_cpu_scope_does_not_acquire_native_ownership(self):
        events=self.execute(owned=False)
        self.assertEqual(events[-1],('rotate','native'))
        self.assertFalse(any(row[0]=='live-owner' for row in events))

    def test_departure_case_does_not_start_or_observe_an_unrequested_native_session(self):
        events=self.execute(departure=True)
        self.assertEqual(events[-1],('checked','rotate270','rotate270-new'))
        self.assertFalse(any(row[0]=='live-owner' or row==('rotate','native') for row in events))


if __name__=='__main__':unittest.main()
