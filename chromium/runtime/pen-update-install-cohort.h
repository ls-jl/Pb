#ifndef PEN_UPDATE_INSTALL_COHORT_H_
#define PEN_UPDATE_INSTALL_COHORT_H_
#include "pen-update-install.h"

namespace pen_update {
// Intentionally no accepted hardware cohort yet. Replace ONLY with reviewed,
// source-qualified acceptance binding framework/CLI/hardware SHA-256, exact
// package root, owned module names and the four proven A/B/reader properties.
// Never obtain these fields from job JSON, JS, environment or a device marker.
inline Cohort CompiledCohort() { return {}; }
// Deliberately independent from the retained-framework A/B contract. This can
// qualify only after its reader, data-preservation and serialization evidence
// is reviewed. Every /proc reference, including MiniApp and self, still blocks.
inline NoReferencesCohort CompiledNoReferencesCohort() { return {}; }
}
#endif
