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
"""Offline Linux PinyinEngine benchmark. Single runs report only.
Alternating A/B pairs: exit 1 for >5% higher pooled query p95 or maximum
worker peak RSS, or any lost full-input target in the first 48 results."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
import os
from pathlib import Path
import random
import shlex
import subprocess
import sys
import tempfile
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[2]
ENGINE = ROOT / "chromium/input-method"
RESOURCES = ENGINE / "resources"
DRIVER = Path(__file__).with_name("pinyin_benchmark.cc")
T9 = str.maketrans("abcdefghijklmnopqrstuvwxyz", "22233344455566677778889999")
RIME = {
    "dictionary.data": "aa967b2260542af48ecaf0fadaf9921203d42726d185177a3223bd75340c9aee",
    "pinyin.txt": "10a27b6fca76b619008a0dc8ff197e21152db6cf8e9a29dd0faf4c47b555baa3",
}


def build(directory, revision=None):
    local = directory / "pen_browser/input_method"
    local.parent.mkdir(parents=True)
    sources = ["pen_pinyin_engine.cc"]
    includes = [directory, local]
    if revision:
        vendor = "vendor/libpinyinime/"
        includes.append(local / vendor / "include")
        sources += [vendor + "src/pinyin_ime.cpp", vendor + "src/utf8.cpp"]
        for name in sources + ["pen_pinyin_engine.h", vendor + "include/pinyin_ime.h",
                               vendor + "src/utf8.h"]:
            path = local / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(subprocess.check_output(
                ["git", "show", f"{revision}:chromium/input-method/{name}"], cwd=ROOT))
    else:
        local.symlink_to(ENGINE, target_is_directory=True)
        sources.append("pen_pinyin_decoder.cc")
    binary = directory / "benchmark"
    cmd = shlex.split(os.environ.get("CXX", "c++")) + ["-std=c++17", "-O2"]
    cmd += ["-I" + str(path) for path in includes]
    subprocess.run([*cmd, DRIVER, *(local / s for s in sources), "-o", binary],
                   check=True, stdout=sys.stderr, timeout=240,
                   env=dict(os.environ, TMPDIR=str(directory)))
    return binary


class Stroke(NamedTuple):
    mode: str
    raw: str
    word: str = "-"
    fixed: str = "-"

    def encode(self):
        nine = self.mode in ("9", "fixed")
        return f"{int(nine)} {int(not nine)} {self.raw} {self.fixed} {self.word}\n"


def typing_sessions():
    # Rank outside the measured process, independent of either decoder's output.
    for name, digest in RIME.items():
        if sha256((RESOURCES / name).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected Rime resource: {name}")
    entries = []
    for line in (RESOURCES / "dictionary.data").read_text(encoding="utf-8").splitlines():
        spelling, _, *pairs = line.split()
        entries.extend((int(weight), spelling, word)
                       for word, weight in zip(pairs[::2], pairs[1::2]))
    entries.sort(reverse=True)
    frequent = entries[:512] + [e for e in entries if len(e[2]) >= 3][:64]
    words = [(py, word) for _, py, word in frequent] + [
        ("ni'hao", "你好"), ("xie'xie", "谢谢"), ("zhong'wen", "中文"),
        ("shu'ru'fa", "输入法"), ("ni'hao'shi'jie", "你好世界"),
        ("wo'men'xue'xi'zhong'wen", "我们学习中文"),
    ]

    def type_word(mode, raw, word):
        return [Stroke(mode, raw[:i]) for i in range(1, len(raw))] + [Stroke(mode, raw, word)]

    for py, word in dict.fromkeys(words):
        raw = py.replace("'", "")
        yield type_word("26", raw, word)
        digits = raw.translate(T9)
        session = type_word("9", digits, word)
        if "'" in py:
            session.append(Stroke("fixed", digits, word, py.split("'")[0]))
        if py == "ni'hao":
            session.append(Stroke("fixed", digits, word, py))
        yield session
    for raw, word in [("ni'hao", "你好"), ("nh", "你好"), ("zgw", "中国网")]:
        yield type_word("26", raw, word)
    for raw, word in [("nihoa", "你好"), ("nihxao", "你好"), ("nihqo", "你好"),
                      ("niao", "你好"), ("zhongugo", "中国"), ("xueix", "学习"),
                      ("beijign", "北京"), ("shurfa", "输入法"), ("xiexei", "谢谢")]:
        yield type_word("typo", raw, word)


def p95(values):
    return sorted(values)[(95 * len(values) - 1) // 100]


class Measurements:
    def __init__(self, binary):
        self.binary = binary.resolve()
        self.times = defaultdict(list)
        self.trials = []

    def run(self, trace, data):
        # Fresh exec, empty profile, no warm cache of previous query results.
        lines = subprocess.check_output([self.binary, RESOURCES], input=data, timeout=180).splitlines()
        if len(lines) != len(trace) + 1 or int(lines[0]) <= 0:
            raise ValueError("Incomplete worker output")
        hits = set()
        times = []
        for stroke, line in zip(trace, lines[1:]):
            ns, rank = map(int, line.split())
            if ns < 0 or not 0 <= rank <= 48 or (rank and stroke.word == "-"):
                raise ValueError("Invalid worker sample")
            self.times[stroke.mode].append(ns)
            times.append(ns)
            if rank:
                hits.add(stroke)
        self.trials.append(dict(query_p95_ns=p95(times), peak_rss_kib=int(lines[0]),
                                top48_hits=len(hits)))
        return hits

    def summary(self):
        return dict(binary_sha256=sha256(self.binary.read_bytes()).hexdigest(),
                    query_p95_ns=p95([ns for group in self.times.values() for ns in group]),
                    peak_rss_kib=max(t["peak_rss_kib"] for t in self.trials),
                    min_top48_hits=min(t["top48_hits"] for t in self.trials),
                    modes={k: dict(queries=len(v), query_p95_ns=p95(v))
                           for k, v in self.times.items()}, trials=self.trials)


def benchmark(args, temp):
    sessions = list(typing_sessions())
    engines = {"candidate": Measurements(args.candidate_binary or build(temp / "candidate"))}
    if args.baseline_ref:
        args.baseline_ref = subprocess.check_output(
            ["git", "rev-parse", "--verify", "--end-of-options", args.baseline_ref + "^{commit}"],
            cwd=ROOT, text=True).strip()
        args.baseline_binary = build(temp / "baseline", args.baseline_ref)
    if args.baseline_binary:
        engines["baseline"] = Measurements(args.baseline_binary)

    # Pin only after compilation. Alternate AB/BA to balance startup and drift.
    os.sched_setaffinity(0, {args.cpu})
    missing = set()
    for i in range(args.rounds):
        random.Random(i).shuffle(sessions)
        trace = [stroke for session in sessions for stroke in session]
        data = (f"{len(trace)}\n" + "".join(s.encode() for s in trace)).encode()
        order = list(engines) if i % 2 else reversed(engines)
        hits = {name: engines[name].run(trace, data) for name in order}
        if "baseline" in hits:
            missing.update(hits["baseline"] - hits["candidate"])

    report = dict(cpu=args.cpu, rounds=args.rounds, rime_sha256=RIME,
                  queries_per_round=len(trace), targets=len({s for s in trace if s.word != "-"}),
                  **{k: v.summary() for k, v in engines.items()})
    if "baseline" in engines:
        old, new = report["baseline"], report["candidate"]
        if not old["min_top48_hits"] or not old["query_p95_ns"]:
            raise ValueError("Empty baseline")
        metrics = ("query_p95_ns", "peak_rss_kib")
        gates = {k: new[k] * 100 <= old[k] * 105 for k in metrics}
        gates["top48"] = not missing
        report.update(baseline_ref=args.baseline_ref, gates=gates, passed=all(gates.values()),
                      change_pct={k: round(100 * (new[k] / old[k] - 1), 4) for k in metrics},
                      missing_top48=[s._asdict() for s in sorted(missing)])
    return report


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter,
        epilog="Examples:\n  python3 %(prog)s\n  python3 %(prog)s --baseline-ref 4df1424a\n"
               "  python3 %(prog)s --baseline-binary /tmp/baseline")
    baseline = parser.add_mutually_exclusive_group()
    baseline.add_argument("--baseline-ref", help="build the old comparator via local git show")
    baseline.add_argument("--baseline-binary", type=Path, help="use a saved comparator worker")
    parser.add_argument("--candidate-binary", type=Path, help="use a saved worker instead of compiling")
    parser.add_argument("--cpu", type=int, default=max(os.sched_getaffinity(0)),
                        help="pin both workers to one allowed CPU (default %(default)s)")
    parser.add_argument("--rounds", type=int, default=16, help="fresh trials per engine (default 16)")
    args = parser.parse_args()
    if args.rounds < 1 or args.cpu not in os.sched_getaffinity(0):
        parser.error("need positive rounds and an allowed CPU")
    try:
        with tempfile.TemporaryDirectory(prefix="pinyin-bench-") as temp:
            report = benchmark(args, Path(temp))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(json.dumps(dict(error=str(exc), passed=False)))
        return 2
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report.get("passed", True) else 1


if __name__ == "__main__":
    sys.exit(main())
