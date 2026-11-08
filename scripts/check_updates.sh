#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
python3 chromium/tests/test_update_model.py
python3 chromium/tests/test_update_resume.py
python3 chromium/tests/test_update_body_window.py
python3 chromium/tests/test_update_sources.py
python3 chromium/tests/test_update_parallel_headers.py
python3 chromium/tests/test_update_download_sources.py
python3 chromium/tests/test_extension_frame_identity.py
python3 chromium/tests/test_update_download_io.py
python3 chromium/tests/test_update_archive.py
python3 chromium/tests/test_window_update.py
python3 chromium/tests/test_update_controller.py
python3 chromium/tests/run_pen_update_catalog_parser_tests.py
