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
"""Offline consistency checks. Real AMR replay is a separate, explicit command."""
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

if __package__:
    from . import audit_mali_combination as audit
else:
    import audit_mali_combination as audit


class MaliEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(audit.REPORT.read_bytes())
        self.current = json.loads(audit.CURRENT_REPORT.read_bytes())
        self.scan = self.data["elf_scan"]

    def test_historical_scope_only(self):
        self.assertEqual(self.data["artifact"]["revision"],
                         "07dbb437d54f304f1d8e59c30565064835eb4411")
        for key in ("kernel_modules_covered", "whole_runtime_release_accepted",
                    "release_accepted", "sandbox_accepted"):
            self.assertIs(self.data["artifact"][key], False)
        decision = self.data["decision"]
        self.assertIs(decision["platform_exception"], False)
        self.assertEqual(decision["agpl_binary_distribution"], "blocked_pending_review")
        self.assertEqual(decision["system_library"], "not_established")
        self.assertEqual(decision["cpu_clean_artifact"], "not_examined")

    def test_pinned_notices_and_driver(self):
        files = self.data["mali_redistribution_files_sha256"]
        pin = self.data["driver"]
        self.assertEqual(len(files), 12)
        self.assertEqual(files["gpu/mali/lib/libmali.so.1"], pin["sha256"])
        for name, sha in pin["notices"].items():
            self.assertEqual(files["share/licenses/mali/" + name], sha)
            self.assertEqual(self.data["source_sha256"]["licenses/mali/" + name], sha)

    def test_exception_only_changes_pb_scope(self):
        report, pin = audit.REPORTS["3e75a9279b2f9be755ef9782a174eacc7baebe905d985883d52d55a0f55fd748"]
        latest = audit.pinned_json(report, pin)
        self.assertEqual(latest["driver"], self.current["driver"])
        self.assertFalse(latest["decision"]["platform_exception"])
        self.assertFalse(latest["source_binding"]["public_release_approved"])
        self.assertEqual(latest["decision"]["pb_mali_linking_exception"],
                         "included_limited_to_covered_pb_code")
        self.assertIn("LICENSES/Pb-Mali-Linking-Exception-1.0.txt", latest["source_sha256"])

    def test_probe_facades_and_indirect_users(self):
        actual = self.scan["needed_by_soname"]["libmali.so.1"]
        self.assertEqual(actual, ["gpu/mali/lib/libEGL.so.1", "gpu/mali/lib/libGLESv2.so.2",
                                  "gpu/mali/lib/libgbm.so.1", "libexec/pen-gpu-probe"])
        self.assertEqual(set(self.data["noload_sources"]),
                         {"gpu/mali/lib/libpen-mali-gbm-compat.so", "modules/pen-backend.so"})
        self.assertEqual(self.scan["providers_by_soname"]["libgbm.so.1"],
                         ["gpu/mali/lib/libgbm.so.1", "lib/libgbm.so.1"])

    @unittest.skipUnless(sys.platform.startswith("linux"), "Linux memfd")
    def test_dynamic_tags_not_filenames_or_plain_strings(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("rt/lib/facade", b"\x7fELF")
            z.writestr("rt/libmali.so.1", b"plain text")
            z.writestr("outside", b"\x7fELF")
        expected = {"zip_members": 3, "elf_members": 2, "kernel_modules": 0,
                    "needed_by_soname": {"libmali.so.1": ["lib/facade"]},
                    "providers_by_soname": {"libgbm.so.1": ["lib/facade"]}}
        table = ("0x1 (NEEDED) Shared library: [libmali.so.1]\n"
                 "0xe (SONAME) Library soname: [libgbm.so.1]\n")
        with zipfile.ZipFile(buf) as z, patch.object(audit.subprocess, "check_output") as read:
            read.side_effect = [table, "libmali.so.1", table, table]
            audit.scan_elf(z, "rt/", expected)
            with self.assertRaisesRegex(ValueError, "DT_NEEDED"):
                audit.scan_elf(z, "rt/", expected)

    def test_wrong_artifact_stops_before_inspection(self):
        with patch.object(sys, "argv", ["audit", str(audit.REPORT), "unused"]), \
                patch.object(audit, "verify_sources") as verify:
            with self.assertRaisesRegex(ValueError, "mali-combination.json"):
                audit.main()
            verify.assert_not_called()

    def test_full_digest_selects_distinct_records(self):
        current = self.current["artifact"]
        legacy = self.data["artifact"]
        self.assertEqual(current["filename"], legacy["filename"])
        self.assertEqual(current["version"], legacy["version"])
        self.assertEqual(current["revision"], "4dcf1138895c09bafcc5d94a2b0d22a557de9779")
        self.assertEqual(current["companion_revision"], "b7c09e4f6cc5386630eee36f084435546bbf8438")
        self.assertNotEqual(current["runtime_manifest_sha256"], legacy["runtime_manifest_sha256"])
        with audit.REPORT.open("rb") as stream:
            for record in self.data, self.current:
                sha = record["artifact"]["sha256"]
                with patch.object(audit, "stream_digest", return_value=sha):
                    self.assertEqual(audit.select_evidence(stream), record)
                with patch.object(audit, "stream_digest", return_value=sha[:8] + "0" * 56):
                    with self.assertRaisesRegex(ValueError, "unknown AMR"):
                        audit.select_evidence(stream)

    def test_current_scope_and_measured_differences(self):
        self.assertEqual(self.current["decision"], self.data["decision"])
        self.assertIs(self.current["source_binding"]["public_release_approved"], False)
        for key in ("kernel_modules_covered", "whole_runtime_release_accepted",
                    "release_accepted", "sandbox_accepted"):
            self.assertIs(self.current["artifact"][key], False)
        for key in ("driver", "mali_redistribution_files_sha256", "noload_sources"):
            self.assertEqual(self.current[key], self.data[key])
        self.assertEqual(self.current["elf_scan"], dict(self.scan, zip_members=1720))
        for key, changed in (("other_runtime_sha256", {"pen_browser", "weston"}),
                             ("source_sha256", {"chromium/assemble_runtime.py"})):
            self.assertEqual(self.current[key].keys(), self.data[key].keys())
            self.assertEqual({p for p, sha in self.current[key].items()
                              if sha != self.data[key][p]}, changed)

    def test_reduced_report_rejected(self):
        self.current["source_sha256"].pop("chromium/runtime/pen-supervisor.cc")
        with audit.REPORT.open("rb") as stream, \
                patch.object(audit, "stream_digest", return_value=self.current["artifact"]["sha256"]), \
                patch.object(Path, "read_bytes", return_value=json.dumps(self.current).encode()):
            with self.assertRaisesRegex(ValueError, "mali-combination-3c1a49d7.json"):
                audit.select_evidence(stream)

    def test_launch_contract_and_packaging_revision(self):
        artifact = self.current["artifact"]
        app = {k: artifact[k] for k in ("appid", "version")}
        for stale in False, True:
            sources = (self.data if stale else self.current)["source_sha256"]
            contract = dict(runtime_manifest_sha256=artifact["runtime_manifest_sha256"],
                            source_inputs=sources)
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                z.writestr("manifest.json", json.dumps(app))
                z.writestr("assets/browser-launch-contract.json", json.dumps(contract))
            delivery = dict(revision=artifact["companion_revision"], normal={})
            with zipfile.ZipFile(buf) as z, patch.object(audit, "pinned_json",
                                                        side_effect=[delivery, {}]) as read:
                with self.assertRaisesRegex(ValueError, "launch input" if stale else "normal delivery"):
                    audit.verify_package(audit.CURRENT_REPORT, z, self.current)
                if stale:
                    read.assert_not_called()

    def test_mismatched_source_indexes(self):
        artifact = self.current["artifact"]
        identity = dict(amr_sha256=artifact["sha256"], appid=artifact["appid"],
                        version=artifact["version"])
        third = dict(identity, revision=artifact["companion_revision"], public_release_approved=False)
        launch = artifact["launch_contract_sha256"]
        pins = self.current["companion_sha256"]
        with tempfile.TemporaryDirectory(dir="/tmp") as tmp:
            root = Path(tmp)

            def put(name, data):
                (root / name).write_bytes(data)
                pins[name] = audit.digest(data)
                return dict(file=name, bytes=len(data), sha256=pins[name])

            source = put("pb-source.tar.zst", b"source fixture")

            # Re-hash each fixture to exercise cross-checks beyond the outer hashes.
            def verify(index_changes=None, **third_changes):
                row = put("third-party-source-index.json", json.dumps(dict(third, **third_changes)).encode())
                index = dict(identity, app_source=source, third_party_sources=[row],
                             runtime_manifest_sha256=artifact["runtime_manifest_sha256"],
                             launch_contract_sha256=launch)
                index.update(index_changes or {})
                put("source-index.json", json.dumps(index).encode())
                return audit.verify_indexes(root, self.current, launch)

            self.assertEqual(verify(), third)
            with self.assertRaisesRegex(ValueError, "third-party review"):
                verify(revision=artifact["revision"])
            with self.assertRaisesRegex(ValueError, "third-party review"):
                verify(public_release_approved=True)
            with self.assertRaisesRegex(ValueError, "companion identity"):
                verify(amr_sha256=self.data["artifact"]["sha256"])
            with self.assertRaisesRegex(ValueError, "launch contract"):
                verify(dict(launch_contract_sha256="0" * 64))
            with self.assertRaisesRegex(ValueError, "indexed Pb source"):
                verify(dict(app_source=dict(source, sha256="0" * 64)))
            with self.assertRaisesRegex(ValueError, "indexed third-party source"):
                verify(dict(third_party_sources=[]))

    def test_archive_requires_both_git_trees_for_all_launch_inputs(self):
        review = "docs/licensing/third-party-components.json"
        name = "package.json"
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as tar:
            for path in (name, review):
                entry = tarfile.TarInfo(path)
                entry.size = 2
                tar.addfile(entry, io.BytesIO(b"{}"))
        blob = hashlib.sha1(b"blob 2\0{}").hexdigest()
        packaging = {name: (0o100644, blob)}
        companion = {**packaging, review: (0o100644, blob)}
        inputs = {name: audit.digest(b"{}")}

        def verify(launch, package_tree, companion_tree):
            buf.seek(0)
            with tarfile.open(fileobj=buf) as archive:
                return audit.verify_archive(archive, launch, package_tree, companion_tree, {"review": {}})

        self.assertEqual(verify(inputs, packaging, companion), (2, [review]))
        with self.assertRaisesRegex(ValueError, "packaging Git"):
            verify(inputs, {}, companion)
        with self.assertRaisesRegex(ValueError, "companion Git"):
            verify(inputs, packaging, packaging)
        with self.assertRaisesRegex(ValueError, "archive launch input"):
            verify({name: "0" * 64}, packaging, companion)
        with self.assertRaisesRegex(ValueError, "missing launch inputs"):
            verify(dict(inputs, missing="0" * 64), packaging, companion)


if __name__ == "__main__":
    unittest.main()
