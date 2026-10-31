"""Pinned diagnostic-only ARM64 gate proof; never loading/hardware approval."""
import hashlib
from verify_g17_retirement import inspect, STATUS_SPECS, RESET_SPECS, LIFECYCLE_SPECS, mutex_and_module_regions

FAULT_SPECS = (
    ('fault-consume-once', 'kbase_reset_gpu_test_fault',
     (0xb9661c01,0x71000c3f,0x54000181,0xa9bf7bfd,0xd285ab83,0x52800042,
      0x910003fd,0x8b030000,0xd2800021,None,0x7100041f,0x1a9f17e0,
      0xa8c17bfd,0xd65f03c0,0x52800000,0xd65f03c0),((9,'__ll_sc__cmpxchg_case_mb_32'),)),
    ('fault-request', 'kbase_reset_gpu_test_request',
     (0xa9bd7bfd,0x910003fd,0xa90153f3,0xa9025bf5,0xb96d5c01,0x350004a1,
      0xaa0003f4,None,0x2a0003f3,0x35000300,0xd2850b00,0x8b000296,
      0xaa1603e0,None,0xb96d5e93,0xaa0003f5,0x350002d3,0xaa1403e0,
      0x52800001,None,0x72001c1f,0x54000260,0x52800020,0xb92d5e80,
      0xaa1503e1,0xaa1603e0,None,0x350000d3,0xaa1403e0,None,
      0xaa1403e0,None,0x2a0003f3,0x2a1303e0,0xa94153f3,0xa9425bf5,
      0xa8c37bfd,0xd65f03c0,0x12800e33,0x17fffff1,0x128001f3,0x17ffffef,
      0x12800e33,0x17fffff6),
     ((7,'pen_mali_pm_error'),(13,'__raw_spin_lock_irqsave'),
      (19,'kbase_prepare_to_reset_gpu_locked'),(26,'__raw_spin_unlock_irqrestore'),
      (29,'kbase_reset_gpu'),(31,'kbase_reset_gpu_wait_result'))),
    ('fault-capability', 'kbase_device_debugfs_reset_fault_write',
     (0xf100043f,0x540001c1,0xa9be7bfd,0x910003fd,0xf9000bf3,0xaa0003f3,
      0x528002a0,None,0x72001c1f,0x54000100,0xaa1303e0,None,0xf9400bf3,
      0xa8c27bfd,0xd65f03c0,0x128002a0,0xd65f03c0,0x12800000,0x17fffffa),
     ((7,'capable'),(11,'kbase_reset_gpu_test_request'))),
    ('fault-failed-cancel', 'kbasep_reset_failed',
     (0xa9bd7bfd,0x52800062,0x910003fd,0xa90153f3,0xaa0003f3,0x2a0103f4,
      0xd285ab80,0xd2800021,0x8b000260,0xf90013f5,None,0x2a1403e1,
      0xaa1303e0,None),((10,'__ll_sc__cmpxchg_case_mb_32'),(13,'pen_mali_pm_abort'))),
    ('fault-idle-cancel-before-publication', 'kbasep_reset_timeout_worker',
     (0x52800062,0xd2800021,0x911b9280,None,0xb81a429f,0xaa1303e0,None),
     ((3,'__ll_sc__cmpxchg_case_mb_32'),(6,'kbase_disjoint_state_down'))),
    ('fault-init-before-hardware', 'kbase_pm_init_hw',
     (0xa9ba7bfd,0x910003fd,0xa90153f3,0xaa0003f3,0xa9025bf5,0xa90363f7,
      0x2a0103f7,0xa9046bf9,None,0x72001c1f,0x54000120,0x12800095,
      0x2a1503e0,0xa94153f3,0xa9425bf5,0xa94363f7,0xa9446bf9,
      0xa8c67bfd,0xd65f03c0),((8,'kbase_reset_gpu_test_fault'),)),
    ('fault-initialized-before-callback', 'kbase_reset_gpu_init',
     (0xb92d5e7f,0xf9134260,0xf9134660,0x90000000,0x91000000,0xf9134a60),()),
    ('fault-worker-return-only-after-retirement', 'kbasep_reset_timeout_worker',
     (0xaa1303e0,None,0x2a0003e2,0x350000a0,0xaa1303e0,0x94000000,0x2a0003e2,0x34002ae0),
     ((1,'kbasep_reset_quiesce'),(5,'kbase_pm_retire_failed_reset'))),
    ('fault-worker-this-module-last', 'kbasep_reset_timeout_worker',
     (0x90000000,0x91000000,0x94000000,0x17ffffd6),((2,'module_put'),)),
)


def verify(path, expected):
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError('Diagnostic aggregate hash mismatch')
    # This profile adds cancel instructions to the worker. Do not silently
    # weaken the older production profile's exact worker templates to accept it.
    inherited = tuple(s for s in (*LIFECYCLE_SPECS[:-1], *RESET_SPECS)
                      if s[1] != 'kbasep_reset_timeout_worker')
    regions = inspect(path, (*FAULT_SPECS, *STATUS_SPECS, *inherited))
    locks, _ = mutex_and_module_regions(path, regions['fault-worker-this-module-last'])
    regions.update(locks)
    return regions
