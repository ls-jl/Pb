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
