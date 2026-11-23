"""Root Debian's absolute development symlinks inside an owned sysroot."""

import os
import sys
from pathlib import Path

from build_paths import isolated_path


def relocate(root):
    marker = root / '.chromium-glibc231-sdk'
    if root == Path('/') or marker.is_symlink() or marker.read_text().strip() != 'arm64-debian-bullseye':
        raise ValueError('Refusing to rewrite links outside the dedicated Bullseye SDK')
    for directory, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            link = Path(directory) / name
            if not link.is_symlink():
                continue
            value = Path(os.readlink(link))
            if not value.is_absolute():
                continue
            target = root / value.relative_to('/')
            if not Path(os.path.normpath(target)).is_relative_to(root):
                raise ValueError(f'Escaping target symlink: {link}')
            replacement = link.with_name(f'.{link.name}.{os.getpid()}.relocate')
            replacement.symlink_to(os.path.relpath(target, link.parent))
            replacement.replace(link)


if __name__ == '__main__':
    relocate(isolated_path(sys.argv[1]))
