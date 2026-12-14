# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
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
