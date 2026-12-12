#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
"""Offline consistency checks. Real AMR replay is a separate, explicit command."""
import io
import json
import sys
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


if __name__ == "__main__":
    unittest.main()
