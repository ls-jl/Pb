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
"""Run the on-device role fixture. No browser install, network traffic or real data."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import statistics
import subprocess

SERIAL = "MEA2300009007113"
HERE = Path(__file__).resolve().parent
FILES = (HERE / "role_isolation_probe.cc", HERE.parent / "platform/isolation/role-launch.h",
         HERE.parent / "shared/pen-process-identity.h")


def adb(*args):
    return subprocess.check_output(["adb", "-s", SERIAL, *args], timeout=40, text=True).strip()


def shell(script):
    result = adb("shell", "sh -ec " + shlex.quote(script + "\nprintf '\\nPB_DONE\\n'"))
    if not result.endswith("\nPB_DONE") and result != "PB_DONE":
        raise RuntimeError("device command failed: " + result[:160])
    return result.removesuffix("PB_DONE").strip()


def summarize(raw):
    seen = set()
    data = []
    for line in raw.splitlines():
        run, split, slot, uid, mask, launch, work, sock = map(int, line.split())
        if (run not in range(6) or split not in (0, 1) or slot not in range(4)
                or (run, split, slot) in seen or uid != 58720 + (0,1,2,17)[slot] * split
                or mask != (1 << slot if split else 15) or min(launch, work) <= 0
                or sock not in (0, 1)):
            raise ValueError("unexpected sample")
        seen.add((run, split, slot))
        data.append(dict(round=run, split=split, slot=slot, uid=uid, readable_mask=mask,
                         launch_ns=launch, read_ns=work, socket_created=bool(sock)))
    if len(seen) != 48:
        raise ValueError("incomplete trial")
    metrics = {}
    for split, label in enumerate(("shared", "separate")):
        group = [x for x in data if x["split"] == split]
        metrics[label] = dict(launch_median_us=statistics.median(x["launch_ns"] for x in group)/1000,
                              pread_median_ns=statistics.median(x["read_ns"] for x in group)/50000,
                              socket_created=sum(x["socket_created"] for x in group))
    return dict(samples=data, metrics=metrics, chromium_tested=False, network_denial_tested=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--source", type=Path, default=Path("/srv/Pb-build/research/chromium/chromium-150"))
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(mode=0o700)
    binary = out / "role-probe"
    clang = args.source / "third_party/llvm-build/Release+Asserts/bin/clang++"
    sdk = args.source / "build/linux/debian_bullseye_arm64-sysroot"
    cmd = [str(clang), "--target=aarch64-linux-gnu", "--sysroot="+str(sdk),
           "--gcc-install-dir="+str(sdk/"usr/lib/gcc/aarch64-linux-gnu/10"),
           "-fuse-ld=lld", "-std=c++20", "-O2", "-Wall", "-Wextra", "-Werror",
           str(FILES[0]), "-o", str(binary)]
    inputs = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in FILES}
    subprocess.run(cmd, check=True, timeout=60)
    if inputs != {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in FILES}:
        raise ValueError("build inputs changed")
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    model = shell("cat /proc/device-tree/model").strip("\0")
    if model != "Rockchip RK3562 Y02 LP4 V10 Board" or shell("uname -m") != "aarch64":
        raise ValueError("not the registered Y02")
    check = """test "$(id -u)" = 0
if pidof pen_browser >/dev/null; then exit 1; fi
awk -F: '$3>=58720 && $3<=58752 {exit 1}' /etc/passwd /etc/group
awk '/^(Uid|Gid|Groups):/ {n++;for(i=2;i<=NF;i++)if($i>=58720 && $i<=58752)bad=1}
END {exit (!n || bad)}' /proc/[0-9]*/status"""
    shell(check)
    work = shell("umask 077; mktemp -d /tmp/pb-role-trial.XXXXXXXX")
    if not re.fullmatch(r"/tmp/pb-role-trial\.[A-Za-z0-9]{8}", work):
        raise ValueError("unexpected temporary path")
    remote = work + "/probe"
    try:
        adb("push", str(binary), remote)
        raw = shell(check + f"""
test "$(sha256sum {remote} | cut -d' ' -f1)" = {digest}
chmod 700 {remote}
ulimit -c 0
{remote}""")
        result = summarize(raw)
    finally:
        shell(f"rm -f {remote}\nrmdir {work}")
    result.update(model=model, sha256=digest, sources=inputs, command=cmd, cleanup=True)
    (out/"results.json").write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(result["metrics"]))


if __name__ == "__main__":
    main()
