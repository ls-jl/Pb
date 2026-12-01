"""Compile the native DOM patch against pinned ARM64 Blink flags; no Ninja."""
from pathlib import Path
import shlex
import subprocess
import tempfile
from check_application_chromium_syntax import flags

project = Path(__file__).resolve().parents[2]
source = Path('/srv/chromium-build/research/chromium/chromium-150')
output = source / 'out/dictpen-arm64'
name = Path('third_party/blink/renderer/core/exported/web_element.cc')
patch = project / 'chromium/patches/0820-native-internal-page-presentation.patch'
with tempfile.TemporaryDirectory(prefix='pen-native-internal-') as temporary:
    root = Path(temporary)
    path = root / name
    path.parent.mkdir(parents=True)
    path.write_bytes((source / name).read_bytes())
    subprocess.run(['git', 'apply', str(patch)], cwd=root, check=True)
    values = flags(output / 'obj/third_party/blink/renderer/core/core.ninja')
    arguments = ['-I' + temporary]
    for key in ('defines', 'include_dirs', 'cflags', 'cflags_cc', 'module_deps'):
        arguments.extend(shlex.split(values.get(key, '')))
    arguments = [value for value in arguments if not value.startswith('-fcrash-diagnostics-dir=')]
    arguments += ['-fcrash-diagnostics-dir=' + temporary, '-c',
                  '-fmodule-name=' + values['cc_module_name'] + '_Private',
                  str(path), '-o', str(root / 'web_element.o')]
    subprocess.run([str(source / 'third_party/llvm-build/Release+Asserts/bin/clang++'), *arguments],
                   cwd=output, check=True, timeout=120)
print('Native internal-page DOM patch: ARM64 Blink object compilation passed')
