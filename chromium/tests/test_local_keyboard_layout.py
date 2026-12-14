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
"""Run the pure local keyboard geometry/action matrix with ASan and UBSan."""
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile


def check_exporter(project, directory, compiler):
    binary = Path(directory) / "geometry-dump"
    source = project / "chromium/tests/local_keyboard_geometry_dump.cc"
    include = "-I" + str(project / "chromium/embedder")
    for reference in (False, True):
        subprocess.run([*compiler, "-std=c++17", "-O1", "-Wall", "-Wextra", "-Werror",
                        *(["-DPEN_REFERENCE_LAYOUT"] if reference else []), include,
                        str(source), "-o", str(binary)], check=True, timeout=60)
        basic = json.loads(subprocess.check_output([str(binary), "936", "280"], text=True))
        assert not {"edit", "expand", "auxiliary"}.intersection(basic)
        assert basic["candidates"][3] == 44 and basic["preview"][3] == 168
        if not reference:
            continue
        for w,h in ((936,280),(960,266)):
            args=[w,h,1,0,0,1,0,0,0,10,0,1]
            g=json.loads(subprocess.check_output([str(binary),*map(str,args)],text=True))
            assert [row['action'] for row in g['popup_keys']]==['layout:0','layout:1','layout:2','emoji-open']
            assert all(x>=0 and y>=0 and cw>=44 and ch>=44 and x+cw<=g['preview'][0] and y+ch<=h
                       for x,y,cw,ch in g['selected_menu_items'])
            x,y,cw,ch=g['clipboard_first_row']
            assert 0<=x<x+cw<=w and cw>=44 and ch==44 and 0<=y<y+ch<=g['clipboard'][1]
        for portrait in (False, True):
            for layout in range(3):
                for page in range(3):
                    for password in (False, True):
                        for composing, count in ((False, 10), (True, 0), (True, 10)):
                            outputs = []
                            for expanded in (False, True):
                                arguments = [280, 936, layout, page, int(composing), 0,
                                             int(password), int(portrait), int(expanded), count, 0, 0, 'rotate90']
                                g = json.loads(subprocess.check_output(
                                    [str(binary), *map(str, arguments)], text=True, timeout=10))
                                eligible = layout != 1 and page == 0 and not password and composing and count > 0
                                assert g["can_expand"] == eligible
                                assert g["candidates_expanded"] == (eligible and expanded)
                                assert len(g["candidate_cells"]) == (count if eligible else 0)
                                assert g["preedit"] == g["status"]
                                assert g["preedit"][3] == (32 if portrait else 24)
                                if not portrait:
                                    assert g["preedit"][1] == g["candidate_expand"][1] + 44
                                    assert g["preedit"][1] + 24 == g["keyboard"][1] - 8
                                assert all(cell[3] == 44 for cell in g["candidate_cells"])
                                if not expanded:
                                    assert all(cell[1] == 0 and cell[3] <= g["candidates"][3]
                                               for cell in g["candidate_cells"])
                                assert g["candidate_expand"][2:] == [(44 if portrait else 64) if eligible else 0, 44]
                                assert g["preview"][3] >= 48 or (portrait and eligible and expanded and g["preview"][3]==0)
                                assert not {"edit", "expand", "auxiliary"}.intersection(g)
                                assert g["logical_size"] == ([936, 280] if portrait else [280, 936])
                                assert g['affine'] == ([0,-1,1,0,0,936] if portrait else [1,0,0,1,0,0])
                                outputs.append(g)
                            compact, full = outputs
                            for field in ("keys", "keyboard", "exact", "finish", "official", "clipboard"):
                                assert compact[field] == full[field], field
                            if eligible:
                                assert full["preview"][3] == (0 if portrait else compact["preview"][3])
                                assert full["candidates"][3] > compact["candidates"][3]
                            else:
                                assert compact == full
    print("Geometry exporter schema, empty/full eligibility and portrait matrix passed")


def main():
    project = Path(__file__).resolve().parents[2]
    with tempfile.TemporaryDirectory(prefix="pen-local-keyboard-") as directory:
        binary = Path(directory) / "layout-test"
        command = shlex.split(os.environ.get("CXX", "c++"))
        subprocess.run([
            *command, "-std=c++17", "-O1", "-g", "-Wall", "-Wextra", "-Werror", "-UNDEBUG",
            "-fsanitize=address,undefined", "-fno-omit-frame-pointer",
            "-fno-pie", "-no-pie", "-I" + str(project / "chromium/embedder"),
            str(project / "chromium/tests/pen_local_keyboard_layout_test.cc"),
            "-o", str(binary),
        ], check=True, timeout=60)
        environment = dict(os.environ, ASAN_OPTIONS="abort_on_error=1:detect_leaks=1",
                           UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1")
        subprocess.run([str(binary)], check=True, env=environment, timeout=30)
        check_exporter(project, directory, command)


if __name__ == "__main__":
    main()
