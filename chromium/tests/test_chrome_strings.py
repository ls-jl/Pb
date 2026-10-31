"""Compile the real settings/message tables and check both menu languages."""
from pathlib import Path
import subprocess
import tempfile

project=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as temporary:
    binary=Path(temporary)/'chrome-strings'
    libraries=subprocess.check_output(['pkg-config','--cflags','--libs','glib-2.0'],text=True).split()
    subprocess.run(['c++','-std=c++17','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
        '-fno-pie','-no-pie','-I'+str(project/'chromium/embedder'),
        str(project/'chromium/tests/chrome_strings_test.cc'),str(project/'chromium/embedder/pen_strings.cc'),
        *libraries,'-o',str(binary)],check=True)
    subprocess.run([str(binary)],check=True,timeout=5)
print('Native preference/menu labels: all production keys have Chinese and English text')
