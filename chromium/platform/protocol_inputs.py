# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Generate and verify the private-header protocol dependency, never runtime code."""
import hashlib
import json
from pathlib import Path
import subprocess

HEADER = 'linux-dmabuf-unstable-v1-server-protocol.h'


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def verify(output):
    output = Path(output).resolve(strict=True)
    record = json.loads((output / 'protocol-inputs.json').read_text())
    assert record['kind'] == 'weston_dmabuf_header_inputs_v1'
    assert record['command'] == [record['scanner'], 'server-header', record['xml'], str(output / HEADER)]
    for key in ('scanner', 'xml'):
        path = Path(record[key])
        assert path.is_absolute() and path.is_file() and digest(path) == record[key + '_sha256'], key
    header = output / HEADER
    assert header.is_file() and not header.is_symlink() and digest(header) == record['header_sha256']
    assert b'ZWP_LINUX_BUFFER_PARAMS_V1_FLAGS_Y_INVERT' in header.read_bytes()
    return record


def prepare(output, scanner, xml):
    output = Path(output).resolve()
    scanner, xml = Path(scanner).resolve(strict=True), Path(xml).resolve(strict=True)
    output.mkdir(parents=True, exist_ok=True)
    assert not (output / HEADER).is_symlink() and not (output / 'protocol-inputs.json.tmp').is_symlink()
    before = {'scanner': digest(scanner), 'xml': digest(xml)}
    command = [str(scanner), 'server-header', str(xml), str(output / HEADER)]
    subprocess.run(command, check=True, timeout=20)
    assert before == {'scanner': digest(scanner), 'xml': digest(xml)}, 'Protocol inputs changed during generation'
    record = dict(kind='weston_dmabuf_header_inputs_v1', command=command,
        scanner=str(scanner), scanner_sha256=before['scanner'], xml=str(xml), xml_sha256=before['xml'],
        header_sha256=digest(output / HEADER))
    temporary = output / 'protocol-inputs.json.tmp'
    temporary.write_text(json.dumps(record, indent=2) + '\n')
    temporary.replace(output / 'protocol-inputs.json')
    return verify(output)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--scanner', type=Path, required=True)
    parser.add_argument('--xml', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(prepare(args.output, args.scanner, args.xml), indent=2))
