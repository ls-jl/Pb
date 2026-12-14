#!/bin/sh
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
set -eu
cd "$(dirname "$0")/.."
python3 chromium/tests/test_update_model.py
python3 chromium/tests/test_update_bridge.py
python3 chromium/tests/test_update_result.py
python3 chromium/tests/test_update_submit.py
python3 chromium/tests/test_update_elf.py
python3 chromium/tests/test_update_plane_release.py
node scripts/test_update_install.mjs
python3 chromium/tests/test_update_resume.py
python3 chromium/tests/test_update_body_window.py
python3 chromium/tests/test_update_sources.py
python3 chromium/tests/test_update_parallel_headers.py
python3 chromium/tests/test_update_download_sources.py
python3 chromium/tests/test_extension_frame_identity.py
python3 chromium/tests/test_update_download_io.py
python3 chromium/tests/test_update_archive.py
python3 chromium/tests/test_window_update.py
python3 chromium/tests/test_internal_page.py
python3 chromium/tests/test_update_controller.py
python3 chromium/tests/run_pen_update_catalog_parser_tests.py
