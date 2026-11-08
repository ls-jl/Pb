// Native installer capability bridge. No C++ standard-library ABI crosses it.
#ifndef PEN_UPDATE_NATIVE_ADAPTER_H_
#define PEN_UPDATE_NATIVE_ADAPTER_H_

#include <stddef.h>
#include <stdint.h>

enum PenUpdateMissingContract {
  PEN_UPDATE_MISSING_EVIDENCE = 1u << 0,
  PEN_UPDATE_MISSING_FRAMEWORK = 1u << 1,
  PEN_UPDATE_MISSING_CLI = 1u << 2,
  PEN_UPDATE_MISSING_HARDWARE = 1u << 3,
  PEN_UPDATE_MISSING_PACKAGE_ROOT = 1u << 4,
  PEN_UPDATE_MISSING_INSTALLER_LOADER_CLOSURE = 1u << 5,
  PEN_UPDATE_MISSING_INACTIVE_SLOT = 1u << 6,
  PEN_UPDATE_MISSING_UNLINK_CONTRACT = 1u << 7,
  PEN_UPDATE_MISSING_DISTINCT_SONAMES = 1u << 8,
  PEN_UPDATE_MISSING_SYNCHRONOUS_READER = 1u << 9
};

typedef struct PenUpdateInstallCapabilityV1 {
  uint32_t abi_version;
  uint32_t struct_size;
  uint32_t available;
  uint32_t missing_contracts;
  char reason[96];  // Stable, NUL-terminated identifier for UI localization.
} PenUpdateInstallCapabilityV1;

#ifdef __cplusplus
extern "C" {
#endif
// Returns 0 after inspection, including an unavailable cohort; check available.
// Returns -1 for an invalid output buffer or an inspection error. Never throws,
// writes files, spawns a process or interprets environment/job data as approval.
// Native libc++ callers must use this POD bridge, not the libstdc++ Job API.
int PenUpdateGetInstallCapabilityV1(PenUpdateInstallCapabilityV1* output,
                                    size_t output_size);
#ifdef __cplusplus
}
#endif

#endif
