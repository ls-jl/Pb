"""Real update downloader/network headers and pinned flags; never Ninja or staging."""
import argparse
from pathlib import Path
import shlex
import subprocess
import tempfile
from check_application_chromium_syntax import flags

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--source', type=Path, default=Path('/srv/chromium-build/research/chromium/chromium-150'))
parser.add_argument('--out', default='out/dictpen-arm64')
args = parser.parse_args()
source = args.source.resolve()
output = source / args.out
values = flags(output / 'obj/pen_browser/pen_browser.ninja')
with tempfile.TemporaryDirectory(prefix='pen-update-network-syntax-') as temporary:
    include = Path(temporary)
    (include / 'pen_browser').symlink_to(ROOT / 'chromium/embedder', target_is_directory=True)
    arguments = ['-I' + temporary, '-I' + str(include / 'pen_browser')]
    for key in ('defines', 'include_dirs', 'cflags', 'cflags_cc', 'module_deps'):
        arguments.extend(shlex.split(values.get(key, '')))
    arguments = [arg for arg in arguments if not arg.startswith('-fcrash-diagnostics-dir=')]
    arguments += ['-fcrash-diagnostics-dir=' + temporary, '-fsyntax-only',
                  '-fmodule-name=' + values['cc_module_name'] + '_Private']
    for name in ('pen_service_network.cc', 'pen_update_download.cc', 'pen_update_sources.cc'):
        subprocess.run([str(source / 'third_party/llvm-build/Release+Asserts/bin/clang++'),
            *arguments, str(ROOT / 'chromium/embedder' / name)], cwd=output, check=True, timeout=120)
        print('Real Chromium syntax OK:', name, flush=True)
