#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
"""Replay the historical Mali evidence only. No build, device or approval."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs/licensing/mali-combination.json"


def check(condition, label):
    if not condition:
        raise ValueError("Mali evidence mismatch: " + label)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def stream_digest(stream):
    h = hashlib.sha256()
    for block in iter(lambda: stream.read(1 << 20), b""):
        h.update(block)
    return h.hexdigest()


def verify_file(path, expected):
    with path.open("rb") as stream:
        check(stream_digest(stream) == expected, path.name)


def verify_sources(directory, evidence):
    artifact = evidence["artifact"]
    for name, expected in evidence["companion_sha256"].items():
        verify_file(directory / name, expected)
    index = json.loads((directory / "source-index.json").read_bytes())
    third = json.loads((directory / "third-party-source-index.json").read_bytes())
    for record in index, third:
        check(record["amr_sha256"] == artifact["sha256"] and
              record["version"] == artifact["version"], "companion identity")
    check(index["runtime_manifest_sha256"] == artifact["runtime_manifest_sha256"],
          "companion manifest")
    check(third["revision"] == artifact["revision"] and
          third["public_release_approved"] is False, "third-party review")

    # Read selected source files from the archive without extracting them to disk.
    sources = evidence["source_sha256"]
    found = {}
    with subprocess.Popen(["zstd", "-dc", directory / "pb-source.tar.zst"],
                          stdout=subprocess.PIPE) as proc:
        with tarfile.open(fileobj=proc.stdout, mode="r|") as archive:
            for entry in archive:
                if entry.name in sources:
                    check(entry.isfile() and entry.name not in found, entry.name)
                    found[entry.name] = digest(archive.extractfile(entry).read())
        proc.stdout.read()
        check(proc.wait() == 0 and found == sources, "companion source subset")
    for path, expected in sources.items():
        data = subprocess.check_output(["git", "show", artifact["revision"] + ":" + path],
                                       cwd=ROOT)
        check(digest(data) == expected, path)
        for ref in evidence["noload_sources"].values():
            name, line = ref.rsplit(":", 1)
            if path == name:
                call = data.splitlines()[int(line) - 1]
                check(b'dlopen("libmali.so.1"' in call and b"RTLD_NOLOAD" in call, ref)


def scan_elf(package, prefix, expected):
    # readelf needs seekable input. Keep just one ELF in anonymous memory.
    result = {"zip_members": len(package.infolist()), "elf_members": 0, "kernel_modules": 0,
              "needed_by_soname": {k: [] for k in expected["needed_by_soname"]},
              "providers_by_soname": {k: [] for k in expected["providers_by_soname"]}}
    for member in package.infolist():
        path = member.filename.removeprefix(prefix)
        with package.open(member) as src:
            if src.read(4) != b"\x7fELF":
                continue
            result["elf_members"] += 1
            result["kernel_modules"] += int(path.endswith(".ko"))
            with os.fdopen(os.memfd_create("mali-audit"), "wb") as elf:
                elf.write(b"\x7fELF")
                shutil.copyfileobj(src, elf, 1 << 20)
                elf.flush()
                fd = elf.fileno()
                table = subprocess.check_output(
                    ["readelf", "-dW", f"/proc/self/fd/{fd}"], pass_fds=(fd,),
                    text=True, env={**os.environ, "LC_ALL": "C"})
        for tag, name in re.findall(r"\((NEEDED|SONAME)\)[^\n]*?\[([^\]]+)\]", table):
            targets = result["needed_by_soname" if tag == "NEEDED" else "providers_by_soname"]
            if name in targets:
                targets[name].append(path)
    for key in "needed_by_soname", "providers_by_soname":
        for paths in result[key].values():
            paths.sort()
    check(result == expected, "ELF counts, DT_NEEDED or DT_SONAME")
    return result


def verify_runtime(package, evidence):
    artifact = evidence["artifact"]
    prefix = artifact["runtime_root"]
    raw = package.read(prefix + "runtime-manifest.json")
    check(digest(raw) == artifact["runtime_manifest_sha256"], "runtime manifest")
    manifest = json.loads(raw)
    for key in "distribution_variant", "launcher", "release_accepted", "sandbox_accepted":
        check(manifest[key] == artifact[key], key)
    check(manifest["runtime_features"]["packaged_mali"] is artifact["packaged_mali"],
          "packaged_mali")
    receipt = manifest["mali_redistribution"]
    for key in "grant", "kernel_modules_covered", "whole_runtime_release_accepted":
        check(receipt[key] == artifact[key], key)
    bound = evidence["mali_redistribution_files_sha256"]
    pin = evidence["driver"]
    sources = evidence["source_sha256"]
    check(receipt["source"] == pin and receipt["files"] == bound, "Mali receipt")
    driver = prefix + "gpu/mali/lib/libmali.so.1"
    check(package.getinfo(driver).file_size == pin["bytes"] and
          bound[driver.removeprefix(prefix)] == pin["sha256"], "driver")
    check(package.read(prefix + "mali-driver-profile") == (pin["profile"] + "\n").encode(),
          "driver profile")
    declared = {item["path"]: item["sha256"] for item in manifest["files"]}
    for path, expected in {**bound, **evidence["other_runtime_sha256"]}.items():
        check(declared[path] == expected, "manifest " + path)
        with package.open(prefix + path) as stream:
            check(stream_digest(stream) == expected, path)

    # These literal markers corroborate the source; they cannot prove execution.
    for path, ref in evidence["noload_sources"].items():
        data = package.read(prefix + path)
        check(ref.rsplit(":", 1)[0] in sources and all(marker in data for marker in
              (b"libmali.so.1\0", b"dlopen\0", b"dlsym\0")), path)

    for name, sha in pin["notices"].items():
        check(bound["share/licenses/mali/" + name] == sources["licenses/mali/" + name] == sha
              and digest(package.read("assets/pb-legal/texts/" + sha + ".txt")) == sha, name)
    check(bound["share/licenses/mali/WRAPPERS-LICENSE.txt"] == sources["LICENSE"] ==
          digest(package.read("assets/pb-legal/LICENSE")), "Pb notice")
    check(bound["share/licenses/mali/source.json"] == sources["licenses/mali/source.json"]
          and json.loads(package.read(prefix + "share/licenses/mali/source.json")) == pin,
          "driver pin")
    helper = json.loads(package.read(prefix + "gpu/mali/helper-build.json"))
    check(helper == receipt["helper_build"] and helper["vendor"]["binary_sha256"] == pin["sha256"],
          "helper receipt")
    for path, sha in helper["outputs"].items():
        link = helper["commands"][Path(path).name]["link"]
        direct = path in evidence["elf_scan"]["needed_by_soname"]["libmali.so.1"]
        check(bound[path] == sha and ("-Wl,--no-as-needed" in link) == direct and
              any(arg.endswith("/libmali.so.1") for arg in link) == direct, path)
    inputs = {**manifest["helper_inputs"], **manifest["platform"]["build"]["inputs"],
              **helper["sources"], "chromium/runtime/gpu-launcher.sh":
              manifest["launcher_inputs"]["gpu-launcher.sh"]}
    for path, sha in sources.items():
        if path.startswith(("chromium/runtime/", "chromium/gpu/", "chromium/platform/")):
            check(inputs[path] == sha, "build inputs " + path)
    check(inputs["chromium/runtime/gpu-launcher.sh"] ==
          declared["runtime/gpu-launcher.sh"], "launcher")
    return scan_elf(package, prefix, evidence["elf_scan"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("amr", type=Path)
    parser.add_argument("companion", type=Path)
    args = parser.parse_args()
    evidence = json.loads(REPORT.read_bytes())
    verify_file(args.amr, evidence["artifact"]["sha256"])
    verify_sources(args.companion, evidence)
    with zipfile.ZipFile(args.amr) as package:
        result = verify_runtime(package, evidence)
    print(f"Historical evidence matched: {result['elf_members']} ELFs, "
          f"{len(evidence['source_sha256'])} sources. No distribution approval.")


if __name__ == "__main__":
    main()
