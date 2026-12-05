#!/usr/bin/env python3
"""Build a deterministic, source-bound MV3 ZIP; no AMR, install or publication."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import zipfile

root = Path(__file__).resolve().parent
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--output', type=Path, required=True)
args = parser.parse_args()
manifest = json.loads((root / 'manifest.json').read_text())
assert manifest['manifest_version'] == 3
public = base64.b64decode(manifest['key'], validate=True)
extension_id = ''.join(chr(97 + int(n, 16)) for n in hashlib.sha256(public).hexdigest()[:32])
files = [root / name for name in ('manifest.json', 'app.html', 'state.mjs', 'core.js', 'identity.js', 'background.js', 'content.js', 'native.css', 'ui.css', 'LICENSE', 'README.md')]
files += sorted((root / 'icons').glob('*.svg'))
files += [root / 'vendor' / name for name in ('md5.min.js', 'md5.min.js.map', 'acorn.mjs', 'ACORN-LICENSE.txt', 'MD5-LICENSE.txt', 'LUCIDE-LICENSE.txt', 'NOTICE.md')]
assert all(p.is_file() and not p.is_symlink() and p.stat().st_size < 1024 * 1024 for p in files)
payload = {p.relative_to(root).as_posix(): p.read_bytes() for p in files}
receipt = dict(schema=1, extension_id=extension_id, version=manifest['version'],
               source_files={name: hashlib.sha256(data).hexdigest() for name, data in sorted(payload.items())})
payload['source.sha256.json'] = (json.dumps(receipt, ensure_ascii=False, indent=2) + '\n').encode()
args.output.mkdir(parents=True, exist_ok=True)
archive = args.output / ('pb-bilibili-' + manifest['version'] + '.zip')
with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as writer:
    for name, data in sorted(payload.items()):
        info = zipfile.ZipInfo(name, date_time=(2026, 12, 4, 0, 0, 0))
        info.external_attr = 0o100644 << 16
        info.compress_type = zipfile.ZIP_DEFLATED
        writer.writestr(info, data)
digest = hashlib.sha256(archive.read_bytes()).hexdigest()
archive.with_suffix('.zip.sha256').write_text(digest + '  ' + archive.name + '\n')
archive.with_suffix('.receipt.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + '\n')
print(json.dumps(dict(archive=str(archive), sha256=digest, extension_id=extension_id,
                     bytes=archive.stat().st_size, files=len(payload)), ensure_ascii=False))
