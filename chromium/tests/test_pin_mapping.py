"""Real dlopen/dlclose coverage for diagnostic callback code residency."""
import ctypes
import subprocess
import tempfile
from pathlib import Path

project = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    code = root / 'callback.cc'
    code.write_text('''#include "pin-mapping.h"
extern "C" int value() { return 42; }
extern "C" bool retain() { return pin_mapping(reinterpret_cast<void*>(&value)); }
extern "C" bool invalid() { return pin_mapping(nullptr); }
''')
    library = root / 'callback.so'
    subprocess.run(['c++', '-std=c++11', '-shared', '-fPIC', '-Wall', '-Wextra', '-Werror',
        '-I' + str(project / 'chromium/tests/miniapp-hole'), str(code), '-ldl', '-o', str(library)], check=True)
    loaded = ctypes.CDLL(str(library))
    loaded.retain.restype = ctypes.c_bool
    loaded.invalid.restype = ctypes.c_bool
    assert not loaded.invalid()
    assert loaded.retain()
    callback = ctypes.CFUNCTYPE(ctypes.c_int)(ctypes.cast(loaded.value, ctypes.c_void_p).value)
    dl = ctypes.CDLL(None)
    dl.dlclose.argtypes = [ctypes.c_void_p]
    dl.dlclose.restype = ctypes.c_int
    assert dl.dlclose(loaded._handle) == 0
    assert callback() == 42
print('Production mapping pin: invalid symbol and callback after dlclose passed')
