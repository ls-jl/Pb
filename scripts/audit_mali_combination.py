#!/usr/bin/env python3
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
"""Replay pinned Mali evidence by AMR digest. No build, device or approval.

For the 3c1a49d7 package, keep delivery.json at the build root and
package-receipt.json beside the AMR under packages/normal/.
"""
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
CURRENT_REPORT = REPORT.with_name("mali-combination-3c1a49d7.json")
APP_ID = "8001237796221269"

# Multiple packages have the same filename and version. Pin the reviewed records
# too: a reduced list of sources or SONAMEs must not become a passing audit.
REPORTS = {
    "3e75a9279b2f9be755ef9782a174eacc7baebe905d985883d52d55a0f55fd748": (
        REPORT.with_name("mali-combination-3e75a927.json"),
        "12bb4e15ad2ba93b3a15dfe2eb2a3d03e2bbf8609bca33ed4d777f11eebd8939"),
    "87d057a5e485bab97bf9451a7979d40b1c5803c4c3d6c9c77ce7f700961ccc25": (
        REPORT, "98c1c90a89f324d7eb604b271d6afb72a2b85c6af8581a282d96ffb40d34f281"),
    "3c1a49d7712557e803c3f8166bfd371db79dbeedf0eb84c6a9c2e8f6561fa051": (
        CURRENT_REPORT, "499cfeba674a6269ff672561d51ff34cfd3c68f270bf02ccaece51ee432f1f76"),
}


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


def pinned_json(path, expected):
    raw = path.read_bytes()
    check(digest(raw) == expected, path.name)
    return json.loads(raw)


def select_evidence(stream):
    sha = stream_digest(stream)
    check(sha in REPORTS, "unknown AMR " + Path(stream.name).name)
    evidence = pinned_json(*REPORTS[sha])
    check(evidence["artifact"]["sha256"] == sha, "report identity")
    return evidence


def verify_package(amr, package, evidence):
    artifact = evidence["artifact"]
    check(len(package.namelist()) == len(set(package.namelist())), "duplicate ZIP member")
    app = json.loads(package.read("manifest.json"))
    check(app["appid"] == artifact.get("appid", APP_ID) == APP_ID and
          app["version"] == artifact["version"], "package identity")
    raw = package.read("assets/browser-launch-contract.json")
    contract = json.loads(raw)
    launch_sha = digest(raw)
    check(contract["runtime_manifest_sha256"] == artifact["runtime_manifest_sha256"],
          "launch manifest")
    inputs = contract["source_inputs"]
    for name, sha in evidence["source_sha256"].items():
        check(inputs.get(name) == sha, "launch input " + name)

    if evidence["schema"] == "pb-mali-combination-v2":
        pins = evidence["packaging_sha256"]
        delivery = pinned_json(amr.absolute().parents[2] / "delivery.json", pins["delivery.json"])
        receipt = pinned_json(amr.with_name("package-receipt.json"), pins["package-receipt.json"])
        normal = delivery["normal"]
        check(delivery["revision"] == artifact["revision"] and
              normal["sha256"] == receipt["archive_sha256"] == artifact["sha256"] and
              normal["bytes"] == amr.stat().st_size == artifact["bytes"], "normal delivery")
        check(receipt["appid"] == app["appid"] and receipt["diagnostics"] is False and
              receipt["diagnostic_capture"] is False and receipt["sandbox_accepted"] is False and
              receipt["distribution_variant"] == artifact["distribution_variant"] and
              receipt["runtime_manifest_sha256"] == artifact["runtime_manifest_sha256"] and
              receipt["license_index_sha256"] == artifact["license_index_sha256"] ==
              digest(package.read("assets/pb-legal/index.json")), "package receipt")
        check(launch_sha == receipt["launch_contract_sha256"] == artifact["launch_contract_sha256"]
              and receipt["source_inputs"] == inputs and
              len(inputs) == evidence["source_binding"]["launch_inputs"], "package source inputs")
    return inputs, launch_sha


def git(*args):
    return subprocess.check_output(
        ["git", "--no-optional-locks", "--no-replace-objects", *args], cwd=ROOT,
        env={k: v for k, v in os.environ.items() if not k.startswith("GIT_")})


def git_tree(revision):
    tree = {}
    for item in git("ls-tree", "-rz", revision).split(b"\0"):
        if item:
            header, name = item.split(b"\t", 1)
            mode, kind, blob = header.split()
            if kind == b"blob":
                tree[name.decode()] = (int(mode, 8), blob.decode())
    return tree


def verify_archive(archive, inputs, packaging, companion, third):
    found = set()
    differences = []
    for entry in archive:
        name = entry.name
        check(entry.isfile() and name not in found, "source member " + name)
        found.add(name)
        data = archive.extractfile(entry).read()
        # The Pb Git repository uses SHA-1 object IDs. Launch hashes are SHA-256.
        blob = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
        identity = (0o100000 | entry.mode, blob)
        check(companion.get(name) == identity, "companion Git " + name)
        if name in inputs:
            check(digest(data) == inputs[name], "archive launch input " + name)
            check(packaging.get(name) == identity, "packaging Git " + name)
        elif packaging.get(name) != identity:
            differences.append(name)
        if name == "docs/licensing/third-party-components.json":
            check(json.loads(data) == third["review"], "archived third-party review")
    check(inputs.keys() <= found, "missing launch inputs")
    check("docs/licensing/third-party-components.json" in found, "missing third-party review")
    return len(found), sorted(differences)


def verify_indexes(directory, evidence, launch_sha):
    artifact = evidence["artifact"]
    pins = evidence["companion_sha256"]
    index = pinned_json(directory / "source-index.json", pins["source-index.json"])
    third_name = "third-party-source-index.json"
    third = pinned_json(directory / third_name, pins[third_name])
    for record in index, third:
        check(record["amr_sha256"] == artifact["sha256"] and
              record["appid"] == APP_ID and
              record["version"] == artifact["version"], "companion identity")
    check(index["runtime_manifest_sha256"] == artifact["runtime_manifest_sha256"] and
          index["launch_contract_sha256"] == launch_sha, "companion manifest or launch contract")
    source = directory / "pb-source.tar.zst"
    check(index["app_source"] == dict(file=source.name, bytes=source.stat().st_size,
                                      sha256=pins[source.name]), "indexed Pb source")
    check([r for r in index["third_party_sources"] if r["file"] == third_name] ==
          [dict(file=third_name, bytes=(directory / third_name).stat().st_size,
                sha256=pins[third_name])], "indexed third-party source")
    companion_revision = (artifact["revision"] if evidence["schema"] == "pb-mali-combination-v1"
                          else artifact["companion_revision"])
    check(third["revision"] == companion_revision and third["public_release_approved"] is False,
          "third-party review")
    return third


def verify_sources(directory, evidence, inputs, launch_sha):
    third = verify_indexes(directory, evidence, launch_sha)
    revision = evidence["artifact"]["revision"]
    companion_revision = third["revision"]
    packaging = git_tree(revision)
    companion = packaging if revision == companion_revision else git_tree(companion_revision)
    source = directory / "pb-source.tar.zst"
    with source.open("rb") as stream:
        check(stream_digest(stream) == evidence["companion_sha256"][source.name], source.name)
        stream.seek(0)
        with subprocess.Popen(["zstd", "-dc"], stdin=stream, stdout=subprocess.PIPE) as proc:
            with tarfile.open(fileobj=proc.stdout, mode="r|") as archive:
                count, differences = verify_archive(archive, inputs, packaging, companion, third)
            proc.stdout.read()
            check(proc.wait() == 0, "companion decompression")
    if evidence["schema"] == "pb-mali-combination-v2":
        binding = evidence["source_binding"]
        check(count == binding["archive_files"] and binding["public_release_approved"] is False and
              differences == binding["archive_differences_outside_launch"], "source binding")

    for path, expected in evidence["source_sha256"].items():
        data = git("show", revision + ":" + path)
        check(digest(data) == expected, path)
        for ref in evidence["noload_sources"].values():
            name, line = ref.rsplit(":", 1)
            if path == name:
                call = data.splitlines()[int(line) - 1]
                check(b'dlopen("libmali.so.1"' in call and b"RTLD_NOLOAD" in call, ref)
    return third["runtime_licenses"]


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


def verify_runtime(package, evidence, launch_inputs, runtime_licenses):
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
    if evidence["decision"].get("pb_mali_linking_exception"):
        path = "LICENSES/Pb-Mali-Linking-Exception-1.0.txt"
        permission = package.read("assets/pb-legal/" + path)
        check(digest(permission) == sources[path] == launch_inputs[path]
              and permission.strip() in package.read("assets/pb-legal/LICENSE"),
              "Pb Mali linking exception")
    check(receipt["source"] == pin and receipt["files"] == bound, "Mali receipt")
    driver = prefix + "gpu/mali/lib/libmali.so.1"
    check(package.getinfo(driver).file_size == pin["bytes"] and
          bound[driver.removeprefix(prefix)] == pin["sha256"], "driver")
    check(package.read(prefix + "mali-driver-profile") == (pin["profile"] + "\n").encode(),
          "driver profile")
    declared = {item["path"]: item["sha256"] for item in manifest["files"]}
    check(len(declared) == len(manifest["files"]), "duplicate runtime file")
    for path, expected in {**bound, **evidence["other_runtime_sha256"]}.items():
        check(declared[path] == expected, "manifest " + path)
        with package.open(prefix + path) as stream:
            check(stream_digest(stream) == expected, path)

    # These literal markers corroborate the source; they cannot prove execution.
    for path, ref in evidence["noload_sources"].items():
        data = package.read(prefix + path)
        check(ref.rsplit(":", 1)[0] in sources and all(marker in data for marker in
              (b"libmali.so.1\0", b"dlopen\0", b"dlsym\0")), path)

    notices = json.loads(package.read("assets/pb-legal/index.json"))["entries"]
    for name, sha in {**pin["notices"], "WRAPPERS-LICENSE.txt": sources["LICENSE"]}.items():
        check([r["sha256"] for r in notices if r["name"] == "mali/" + name and
               r["section"] == "vendor"] == [sha] and
              digest(package.read("assets/pb-legal/texts/" + sha + ".txt")) == sha, name)
    for name, sha in pin["notices"].items():
        check(bound["share/licenses/mali/" + name] == sources["licenses/mali/" + name] == sha,
              name)
    check(bound["share/licenses/mali/WRAPPERS-LICENSE.txt"] == sources["LICENSE"] ==
          digest(package.read("assets/pb-legal/LICENSE")), "Pb notice")
    agpl = sources["LICENSES/AGPL-3.0-only.txt"]
    check(digest(package.read("assets/pb-legal/texts/" + agpl + ".txt")) == agpl and
          digest(package.read("assets/pb-legal/LICENSING.md")) == sources["LICENSING.md"],
          "Pb license terms")
    check(bound["share/licenses/mali/source.json"] == sources["licenses/mali/source.json"]
          and json.loads(package.read(prefix + "share/licenses/mali/source.json")) == pin,
          "driver pin")
    mali_licenses = {k: v for k, v in bound.items() if k.startswith("share/licenses/mali/")}
    readme = "share/licenses/mali/README.md"
    mali_licenses[readme] = launch_inputs["licenses/mali/README.md"]
    check(declared[readme] == digest(package.read(prefix + readme)) == mali_licenses[readme] and
          {k: v for k, v in runtime_licenses.items() if k.startswith("share/licenses/mali/")} ==
          mali_licenses, "indexed Mali licenses")
    helper = json.loads(package.read(prefix + "gpu/mali/helper-build.json"))
    check(helper == receipt["helper_build"] and helper["vendor"]["binary_sha256"] == pin["sha256"],
          "helper receipt")
    for path, sha in helper["outputs"].items():
        link = helper["commands"][Path(path).name]["link"]
        direct = path in evidence["elf_scan"]["needed_by_soname"]["libmali.so.1"]
        check(bound[path] == sha and ("-Wl,--no-as-needed" in link) == direct and
              any(arg.endswith("/libmali.so.1") for arg in link) == direct, path)
    inputs = {}
    for group in (manifest["helper_inputs"], manifest["platform"]["build"]["inputs"],
                  helper["sources"], {"chromium/runtime/gpu-launcher.sh":
                                      manifest["launcher_inputs"]["gpu-launcher.sh"]}):
        for path, sha in group.items():
            if path in launch_inputs:
                check(launch_inputs[path] == sha, "build inputs " + path)
                inputs[path] = sha
    check(helper["sources"].items() <= launch_inputs.items(), "Mali helper sources")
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
    with args.amr.open("rb") as stream:
        evidence = select_evidence(stream)
        with zipfile.ZipFile(stream) as package:
            inputs, launch_sha = verify_package(args.amr, package, evidence)
            licenses = verify_sources(args.companion, evidence, inputs, launch_sha)
            result = verify_runtime(package, evidence, inputs, licenses)
    label = "Historical" if evidence["schema"] == "pb-mali-combination-v1" else "Current"
    print(f"{label} evidence matched: {result['elf_members']} ELFs, "
          f"{len(evidence['source_sha256'])} sources. No distribution approval.")


if __name__ == "__main__":
    main()
