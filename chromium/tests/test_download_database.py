"""Exercise the actual private download database with SQLite and sanitizers."""
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix="download-database-test-") as folder:
    binary = Path(folder) / "test"
    subprocess.run([
        "c++", "-std=c++20", "-O1", "-g", "-Wall", "-Wextra", "-Werror",
        "-fsanitize=address,undefined", "-fno-pie", "-no-pie",
        "-I" + str(ROOT / "chromium/embedder"),
        str(ROOT / "chromium/embedder/pen_download_files.cc"),
        str(ROOT / "chromium/embedder/pen_download_database.cc"),
        str(ROOT / "chromium/tests/download_database_test.cc"),
        "-lsqlite3", "-o", str(binary),
    ], check=True, timeout=60)
    subprocess.run([str(binary)], check=True, timeout=15, env=dict(os.environ,
        ASAN_OPTIONS="halt_on_error=1:detect_leaks=1", UBSAN_OPTIONS="halt_on_error=1"))
print("Download SQLite persistence, guest isolation, locking and invalid stores passed")
