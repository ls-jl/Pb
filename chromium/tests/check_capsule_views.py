"""Syntax-check authoritative Views sources with an existing ARM64 GN command.

Does not stage into, rebuild, or modify the shared engine worktree or outputs.
The temporary overlay is generated from this checkout's declared input mapping.
"""
import argparse
from pathlib import Path
import shlex
import subprocess
import tempfile
import sys


def run(build):
    project = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(project / 'chromium'))
    from stage_embedder import stage
    build = build.resolve(strict=True)
    target = 'obj/pen_browser/pen_browser/pen_chrome_controls.o'
    command = subprocess.check_output(
        ['ninja', '-C', str(build), '-t', 'commands', '-s', target],
        text=True, timeout=120).strip().splitlines()
    if len(command) != 1:
        raise RuntimeError('Expected exactly one native compile command')
    args = shlex.split(command[0])
    filtered = []
    index = 0
    while index < len(args):
        arg = args[index]
        if arg in ('-o', '-MF', '-MT', '-MQ'):
            index += 2
            continue
        if arg not in ('-c', '-MD', '-MMD', '-MP') and not arg.endswith('pen_chrome_controls.cc'):
            filtered.append(arg)
        index += 1
    with tempfile.TemporaryDirectory(prefix='pen-capsule-syntax-') as temporary:
        overlay = Path(temporary)
        stage(overlay)
        for name in ('pen_chrome_controls.cc', 'pen_window.cc', 'pen_window_menus.cc'):
            print('ARM64 syntax:', name, flush=True)
            result = subprocess.run([filtered[0], '-I' + str(overlay), '-I'+str(overlay/'pen_browser'), *filtered[1:],
                '-fsyntax-only', str(overlay / 'pen_browser' / name)],
                cwd=build, timeout=180)
            if result.returncode:
                raise SystemExit(result.returncode)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--build-dir', required=True, type=Path)
    run(parser.parse_args().build_dir)
