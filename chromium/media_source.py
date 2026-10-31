"""Read-only checks for independently pinned media source checkouts."""
import json
from pathlib import Path
import subprocess


def verify_checkout(name, repository):
    expected = json.loads((Path(__file__).resolve().parent / 'sources.json').read_text())[name]['revision']
    actual = subprocess.check_output(['git', '-C', str(repository), 'rev-parse', 'HEAD'], text=True).strip()
    assert actual == expected, (name, actual, expected)
    assert not subprocess.check_output(['git', '-C', str(repository), 'status', '--porcelain',
        '--untracked-files=no']), 'Dirty media source: ' + str(repository)
    return actual
