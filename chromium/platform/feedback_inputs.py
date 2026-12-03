"""Reuse the pinned Weston's private feedback discard code without an ABI mirror."""
import argparse
from pathlib import Path
import json
import subprocess

from protocol_inputs import digest

COMPOSITOR_SHA256 = '75794eaf03362bc06d723fd94eb36ffd944929a29443eff513a5932ce7d365d0'
HEADER = 'pen-weston-feedback.h'
PROTOCOL_HEADER = 'presentation-time-server-protocol.h'


def fragment(source):
    assert digest(source) == COMPOSITOR_SHA256, 'Unverified Weston private feedback ABI'
    text = source.read_text()
    start = text.index('struct weston_presentation_feedback {')
    end = text.index('static void\nweston_presentation_feedback_present(', start)
    return (text[:text.index('#include')] +
            '/* Generated from the verified Weston compositor; do not edit. */\n' +
            '#include "presentation-time-server-protocol.h"\n' + text[start:end])


def verify(output):
    output = Path(output).resolve(strict=True)
    record = json.loads((output / 'feedback-inputs.json').read_text())
    assert record['kind'] == 'weston_feedback_discard_v1'
    source = Path(record['source'])
    assert source.is_absolute() and digest(source) == record['source_sha256'] == COMPOSITOR_SHA256
    for name in ('source', 'scanner', 'xml'):
        assert digest(Path(record[name])) == record[name + '_sha256']
    assert record['command'] == [record['scanner'], 'server-header', record['xml'], str(output / PROTOCOL_HEADER)]
    assert digest(output / PROTOCOL_HEADER) == record['protocol_sha256']
    assert (output / HEADER).read_text() == fragment(source)
    return record


def prepare(output, source, scanner, xml):
    output, source = Path(output).resolve(), Path(source).resolve(strict=True)
    scanner, xml = Path(scanner).resolve(strict=True), Path(xml).resolve(strict=True)
    content = fragment(source)
    output.mkdir(parents=True, exist_ok=True)
    for name in (HEADER, PROTOCOL_HEADER, 'feedback-inputs.json.tmp'):
        assert not (output / name).is_symlink(), 'Symlinked private feedback output'
    before = {name: digest(path) for name, path in (('scanner', scanner), ('xml', xml))}
    command = [str(scanner), 'server-header', str(xml), str(output / PROTOCOL_HEADER)]
    subprocess.run(command, check=True, timeout=20)
    assert before == {name: digest(path) for name, path in (('scanner', scanner), ('xml', xml))}
    (output / HEADER).write_text(content)
    record = dict(kind='weston_feedback_discard_v1', source=str(source),
                  source_sha256=COMPOSITOR_SHA256, scanner=str(scanner), xml=str(xml), command=command,
                  scanner_sha256=before['scanner'], xml_sha256=before['xml'],
                  protocol_sha256=digest(output / PROTOCOL_HEADER))
    temporary = output / 'feedback-inputs.json.tmp'
    temporary.write_text(json.dumps(record, indent=2) + '\n')
    temporary.replace(output / 'feedback-inputs.json')
    return verify(output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('output', 'source', 'scanner', 'xml'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.output, args.source, args.scanner, args.xml), indent=2))
