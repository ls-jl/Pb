#!/usr/bin/env python3
from pathlib import Path
import sys

if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    sys.path.insert(0, str(root.parent))
    from build_zip import build
    build(root, 'pb-bilibili', ('state.mjs', 'identity.js', 'shell.js', 'rules.json'),
          ('md5.min.js', 'md5.min.js.map', 'acorn.mjs', 'ACORN-LICENSE.txt', 'MD5-LICENSE.txt'),
          (2026, 12, 4), report_count=True)
