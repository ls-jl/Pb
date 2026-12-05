#!/usr/bin/env python3
from pathlib import Path
import sys

if __name__ == '__main__':
    root = Path(__file__).resolve().parent
    sys.path.insert(0, str(root.parent))
    from build_zip import build
    build(root, 'pb-douyin', ('app-links.js', 'app-blocker.js', 'bridge.js'), (), (2026, 12, 5))
