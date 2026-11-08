#!/usr/bin/env python3
"""Verify pinned imports and compile/run the real independent host decoder."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / "chromium/input-method"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify():
    manifest = json.loads((ENGINE / "provenance/import-lock.json").read_text())
    assert manifest["version"] == 1
    for name, item in manifest["files"].items():
        file = ENGINE / name
        assert file.is_file() and not file.is_symlink(), name
        assert sha(file) == item["sha256"], f"import checksum: {name}"
        assert file.stat().st_size == item["bytes"], name
    source = json.loads((ENGINE / "provenance/source-lock.json").read_text())
    assert sha(ENGINE / "provenance/penchat.patch") == source["patch_sha256"]
    for name, item in source["files"].items():
        if name.startswith(("src/", "include/")):
            assert sha(ENGINE / "vendor/libpinyinime" / name) == item["adapted_sha256"]
    dictionary = json.loads((ENGINE / "provenance/dictionary-lock.json").read_text())
    for name, item in dictionary["resources"].items():
        file = ENGINE / "resources" / name
        assert sha(file) == item["sha256"] and file.stat().st_size == item["bytes"]
        file.read_text(encoding="utf-8")  # Resources must remain plain UTF-8.
    assert sum(e["bytes"] for e in dictionary["resources"].values()) == 1253849
    overlay = json.loads((ENGINE / "overlay.json").read_text())
    for name, destination in overlay.items():
        assert not Path(name).is_absolute() and ".." not in Path(name).parts
        assert (ENGINE / name).is_file()
        assert destination == "pen_browser/input_method/" + name
    for name in ("pen_pinyin_engine.cc", "pen_pinyin_engine.h", "BUILD.gn",
                 "licenses/PenChat-NOTICE", "licenses/PenChat-LICENSE",
                 "licenses/libpinyinime-LICENSE", "licenses/rime-pinyin-simp-LICENSE"):
        assert name in overlay
    build = (ENGINE / "BUILD.gn").read_text()
    assert 'source_set("pen_pinyin")' in build
    assert 'configs -= [ "//build/config/compiler:no_exceptions" ]' in build
    assert 'configs += [ "//build/config/compiler:exceptions" ]' in build
    # Demonstrate that staging only the explicit local overlay is sufficient.
    print("Pinned source, patch, notices, text resources and local overlay verified", flush=True)


def run(sanitize):
    compiler = shlex.split(os.environ.get("CXX", "c++"))
    flags = ["-std=c++17", "-Wall", "-Wextra", "-Wno-misleading-indentation",
             "-pedantic", "-g", "-O1" if sanitize else "-O2"]
    if sanitize:
        flags += ["-fsanitize=address,undefined", "-fno-omit-frame-pointer",
                  "-fno-pie", "-no-pie"]
    # /tmp is deliberate: the home filesystem has little free space.
    with tempfile.TemporaryDirectory(prefix="pen-pinyin-test-", dir="/tmp") as temp:
        temp = Path(temp)
        staged = temp / "overlay"
        overlay = json.loads((ENGINE / "overlay.json").read_text())
        for name, destination in overlay.items():
            target = staged / destination
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ENGINE / name, target)
        local = staged / "pen_browser/input_method"
        binary = temp / "pen_pinyin_engine_test"
        cmd = compiler + flags + [
            "-I" + str(staged),
            "-I" + str(local),
            "-I" + str(local / "vendor/libpinyinime/include"),
            str(ROOT / "chromium/tests/pen_pinyin_engine_test.cc"),
            str(local / "pen_pinyin_engine.cc"),
            str(local / "vendor/libpinyinime/src/pinyin_ime.cpp"),
            str(local / "vendor/libpinyinime/src/utf8.cpp"),
            "-o", str(binary),
        ]
        label = "ASan+UBSan" if sanitize else "host"
        print(f"Building {label} decoder from isolated staged overlay", flush=True)
        subprocess.run(cmd, check=True, timeout=240)
        profile = temp / "profiles"
        profile.mkdir(mode=0o700)
        env = os.environ.copy()
        if sanitize:
            env["ASAN_OPTIONS"] = "detect_leaks=1:halt_on_error=1"
            env["UBSAN_OPTIONS"] = "halt_on_error=1:print_stacktrace=1"
        subprocess.run([str(binary), str(local / "resources"), str(profile)],
                       check=True, env=env, timeout=180)
        for name, destination in overlay.items():
            assert sha(staged / destination) == sha(ENGINE / name), name
        print(f"{label} acceptance passed", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sanitizers", action="store_true",
                        help="also build/run ASan+UBSan with leak detection")
    args = parser.parse_args()
    verify()
    run(False)
    if args.sanitizers:
        run(True)
