"""Build a deterministic source-bound ZIP from an extension's explicit inputs."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import zipfile


def build(root, name, scripts, vendor, date, *, report_count=False):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    output = parser.parse_args().output
    manifest = json.loads((root / 'manifest.json').read_text())
    assert manifest['manifest_version'] == 3
    key = base64.b64decode(manifest['key'], validate=True)
    extension_id = ''.join(chr(97 + int(n, 16)) for n in hashlib.sha256(key).hexdigest()[:32])
    files = [root / name for name in ('manifest.json', 'app.html', 'core.js', 'background.js',
             'content.js', 'native.css', 'ui.css', 'LICENSE', 'README.md', *scripts)]
    files.extend((root / 'icons').glob('*.svg'))
    files.extend(root / 'vendor' / name for name in ('LUCIDE-LICENSE.txt', 'NOTICE.md', *vendor))
    assert all(p.is_file() and p.resolve() == p and p.stat().st_size < 1024 * 1024 for p in files)
    payload = {p.relative_to(root).as_posix(): p.read_bytes() for p in files}
    receipt = dict(schema=1, extension_id=extension_id, version=manifest['version'],
                   source_files={n: hashlib.sha256(b).hexdigest() for n, b in sorted(payload.items())})
    receipt_text = json.dumps(receipt, ensure_ascii=False, indent=2) + '\n'
    payload['source.sha256.json'] = receipt_text.encode()
    output.mkdir(parents=True, exist_ok=True)
    archive = output / f"{name}-{manifest['version']}.zip"
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as writer:
        for name, data in sorted(payload.items()):
            info = zipfile.ZipInfo(name, date_time=(*date, 0, 0, 0))
            info.external_attr = 0o100644 << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            writer.writestr(info, data)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix('.zip.sha256').write_text(digest + '  ' + archive.name + '\n')
    archive.with_suffix('.receipt.json').write_text(receipt_text)
    result = dict(archive=str(archive), sha256=digest, extension_id=extension_id, bytes=archive.stat().st_size)
    if report_count:
        result['files'] = len(payload)
    print(json.dumps(result, ensure_ascii=False))
