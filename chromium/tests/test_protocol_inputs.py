import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'platform'))
from protocol_inputs import HEADER, prepare, verify

SCANNER = Path('/srv/chromium-build/sdk/host/packages/usr/bin/wayland-scanner')
XML = Path('/srv/chromium-build/sdk/debian12-arm64/usr/share/wayland-protocols/unstable/linux-dmabuf/linux-dmabuf-unstable-v1.xml')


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
