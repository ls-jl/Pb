# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Launcher preflight inputs for host script children, never loadable libraries."""
import struct


def stage_runtime_boundary(root, *, gpu=False):
    modules = root/'modules'
    modules.mkdir()
    for name in ('pen-shell.so', 'pen-backend.so', 'gl-renderer.so'):
        (modules/name).touch()
    if gpu:
        mali = root/'gpu/mali/lib'
        mali.mkdir(parents=True)
        elf = struct.pack('<16sHHIQQQIHHHHHH', b'\x7fELF\x02\x01\x01', 3, 183, 1, 0, 64, 0,
                          0, 64, 56, 1, 0, 0, 0)
        elf += struct.pack('<IIQQQQQQ', 1, 4, 0, 0, 0, 120, 120, 65536)
        for name in ('libmali.so.1', 'libpen-mali-gbm-compat.so', 'libEGL.so.1', 'libGLESv2.so.2', 'libgbm.so.1'):
            (mali/name).write_bytes(elf)
