"""Filesystem boundary shared by build inputs and shipped loader metadata."""

from pathlib import Path
import re


_RETIRED = re.compile(
    r'/(?:srv/' + 'wpe-build' + r'|home/pve|Users/me)(?=/|[\s:\x22\x27;,]|$)|'
    r'(?:^|/)(?:miniapp-projects|projects)/web_' + r'browser(?:_v2)?(?=/|[\s:\x22\x27;,]|$)|'
    r'(?:^|/)(?:WPE4YDPv2|wpe-' + r'drm|assets/wpe-' + r'runtime)(?=/|[\s:\x22\x27;,]|$)')


def retired_reference(value):
    return bool(_RETIRED.search(value))


def isolated_path(value):
    path = Path(value)
    if retired_reference(str(path)):
        raise ValueError(f'Retired build input: {path}')
    resolved = path.resolve()
    if retired_reference(str(resolved)):
        raise ValueError(f'Build input resolves into a retired root: {path}')
    return resolved


def verify_provenance(value, field='manifest'):
    if isinstance(value, str):
        if retired_reference(value):
            raise ValueError(f'{field}: retired host path in build provenance')
    elif isinstance(value, dict):
        for key, item in value.items():
            if retired_reference(key):
                raise ValueError(f'{field}: retired host path in build provenance key')
            verify_provenance(item, f'{field}.{key}')
    elif isinstance(value, list):
        for item in value:
            verify_provenance(item, field)


def verify_loader_path(name, tag, value):
    if retired_reference(value):
        raise ValueError(f'{name}: retired path in {tag}: {value}')
    if tag == 'PT_INTERP':
        allowed = value == '/lib/ld-linux-aarch64.so.1'
    elif tag == 'DT_NEEDED':
        allowed = bool(value) and '/' not in value
    else:
        # Weston is supplied by the pinned baseline. Its bundled module/search
        # paths take precedence; this is a device path, not a build-root path.
        allowed = (name == 'weston' and value == '/usr/lib/aarch64-linux-gnu/weston') or all(
            re.fullmatch(r'\$ORIGIN(?:/[\w.+-]+)*', part) and
            not {'..', '.'}.intersection(part.split('/')) for part in value.split(':'))
    if not allowed:
        raise ValueError(f'{name}: nonportable {tag}: {value}')
