# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'platform'))
from protocol_inputs import HEADER, prepare, verify

SCANNER = Path('/srv/Pb-build/sdk/host/packages/usr/bin/wayland-scanner')
XML = Path('/srv/Pb-build/sdk/debian12-arm64/usr/share/wayland-protocols/unstable/linux-dmabuf/linux-dmabuf-unstable-v1.xml')


class ProtocolInputs(unittest.TestCase):
    def test_actual_generation_binds_tool_xml_header_and_command(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            scanner, xml = root / 'scanner', root / 'source.xml'
            shutil.copy2(SCANNER, scanner); shutil.copy2(XML, xml)
            output = root / 'protocol'
            record = prepare(output, scanner, xml)
            self.assertEqual(record, verify(output))
            self.assertEqual(record['command'], [str(scanner), 'server-header', str(xml), str(output / HEADER)])
            header = output / HEADER
            original = header.read_bytes()
            header.write_bytes(original + b'\n')
            with self.assertRaises(AssertionError): verify(output)
            header.write_bytes(original)
            xml.write_bytes(xml.read_bytes() + b'\n')
            with self.assertRaises(AssertionError): verify(output)
            shutil.copy2(XML, xml)
            scanner.write_bytes(scanner.read_bytes() + b'\n')
            with self.assertRaises(AssertionError): verify(output)
            shutil.copy2(SCANNER, scanner)
            record['command'][-1] = str(root / 'foreign')
            (output / 'protocol-inputs.json').write_text(json.dumps(record))
            with self.assertRaises(AssertionError): verify(output)

    def test_output_symlink_is_refused_before_write(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); foreign = root / 'foreign'
            foreign.write_bytes(b'preserve')
            for name in (HEADER, 'protocol-inputs.json.tmp'):
                output = root / name.replace('.', '-'); output.mkdir()
                (output / name).symlink_to(foreign)
                with self.assertRaises(AssertionError): prepare(output, SCANNER, XML)
                self.assertEqual(foreign.read_bytes(), b'preserve')


if __name__ == '__main__': unittest.main()
