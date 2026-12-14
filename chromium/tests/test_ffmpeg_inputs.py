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
"""Source-only fixtures; no Git, Ninja or compiler subprocesses."""
import hashlib
import json
from pathlib import Path
import shlex
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import audit_ffmpeg_inputs as gate


class Inputs(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir='/tmp')
        self.addCleanup(tmp.cleanup)
        self.src = Path(tmp.name)
        self.out = self.src/'out/dictpen-arm64'
        self.ff = self.src/'third_party/ffmpeg'
        self.report = self.src/'report.json'
        self.config = '#define CONFIG_GPL 0\n#define CONFIG_NONFREE 0\n#define CONFIG_VERSION3 0\n'
        self.files = {}
        for name, data in [(gate.CONFIG, self.config), (gate.CRC, 'corrected'),
                           ('util.c', 'util'), ('util.h', 'header')]:
            path = self.ff/name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(data)
            self.files[name] = gate.digest(path)
        self.review = dict(ffmpeg='rev', upstream_correction='fix', dependencies=self.files,
                           objects={'crc.o': gate.CRC, 'util.o': 'util.c'},
                           flags={'cc': ['-std=c11'], 'asm': ['-DPIC']})
        self.link = self.out/'obj/pen_browser/pen_browser.ninja'
        self.link.parent.mkdir(parents=True)
        self.link.write_text('build ./pen_browser: link '+gate.LIBRARY)
        self.archive = self.out/gate.FF_NINJA
        self.archive.parent.mkdir(parents=True)
        self.commands = []
        members = []
        for name, source in self.review['objects'].items():
            obj = gate.OBJECT_DIR+name
            members.append(obj)
            flag = '-DPIC' if name == 'crc.o' else '-std=c11'
            self.commands.append(shlex.join(['../../'+gate.BIN+'/clang', '-MMD', '-MF',
                                             obj+'.d', flag, '-c', gate.PREFIX+source, '-o', obj]))
        self.archive.write_text('build '+gate.LIBRARY+': alink '+' '.join(members))
        self.headers = [gate.CONFIG, 'util.h']
        self.enterContext(patch.object(gate, 'run', side_effect=self.run_tool))

    def run_tool(self, cwd, *args):
        if args == ('git', 'rev-parse', 'HEAD'):
            return 'rev'
        self.assertEqual(cwd, self.out)
        if args[:4] == ('ninja', '-t', 'commands', '-s'):
            return '\n'.join(self.commands)
        self.assertEqual(args[:5], ('../../'+gate.BIN+'/clang', '-M', '-MT', 'target',
                                   '-Qunused-arguments'))
        self.assertEqual(len(args), 7)
        return 'target: '+args[-1]+''.join(' \\\n  '+gate.PREFIX+h for h in self.headers)

    def audit(self):
        with patch.object(gate, 'load_review', return_value=self.review):
            return gate.audit(self.src)

    def test_real_review(self):
        review = gate.load_review()
        self.assertEqual(review['dependencies'][gate.CRC],
                         'a6a495ffc05bce2b20a0998a34fc46a25c656518be082730940a6acd18716460')
        self.assertEqual(review['objects']['crc.o'], gate.CRC)
        self.assertEqual(len(review['dependencies']), 655)
        self.assertEqual(len(review['objects']), 283)

    def test_cli_exclusive_report(self):
        with patch.object(gate, 'load_review', return_value=self.review), patch.object(
                sys, 'argv', ['audit', '--source', str(self.src), '--output', str(self.report)]):
            gate.main()
            report = json.loads(self.report.read_text())
            self.assertEqual(report['dependencies'], self.files)
            self.assertEqual(report['config'], dict(GPL=0, NONFREE=0, VERSION3=0))
            self.assertRaises(ValueError, gate.main)
            self.report.unlink()
            (self.ff/gate.CRC).write_text('old')
            self.assertRaisesRegex(ValueError, 'crc.S', gate.main)
            self.assertFalse(self.report.exists())

    def test_config(self):
        for key in ('GPL', 'NONFREE', 'VERSION3'):
            with self.subTest(key=key):
                data = self.config.replace(key+' 0', key+' 1')
                (self.ff/gate.CONFIG).write_text(data)
                self.files[gate.CONFIG] = hashlib.sha256(data.encode()).hexdigest()
                self.assertRaisesRegex(ValueError, 'CONFIG_'+key, self.audit)

    def test_compile_drift(self):
        crc, util = self.commands
        for lines in [[util], [util, util], [crc.replace(gate.CRC, 'util.c'), util],
                      [crc, util.replace('-std=c11', '-DCONFIG_GPL=1')]]:
            with self.subTest(lines=lines):
                self.commands = lines
                self.assertRaises(ValueError, self.audit)

    def test_graph(self):
        self.archive.write_text('build '+gate.LIBRARY+': alink '+gate.OBJECT_DIR+'util.o')
        self.assertRaisesRegex(ValueError, 'archive members', self.audit)
        self.link.write_text('build ./pen_browser: link obj/other.a')
        self.assertRaisesRegex(ValueError, 'pen_browser', self.audit)

    def test_dependencies(self):
        (self.ff/'extra.h').write_text('new')
        for headers in [[gate.CONFIG], [gate.CONFIG, 'util.h', 'extra.h']]:
            self.headers = headers
            self.assertRaisesRegex(ValueError, 'dependency mismatch', self.audit)

    def test_missing_and_linked(self):
        header = self.ff/'util.h'
        header.rename(self.src/'other.h')
        self.assertRaisesRegex(ValueError, 'util.h', self.audit)
        header.symlink_to(self.src/'other.h')
        self.assertRaisesRegex(ValueError, 'util.h', self.audit)


if __name__ == '__main__':
    unittest.main()
