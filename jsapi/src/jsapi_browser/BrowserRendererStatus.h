#pragma once
#include "BrowserProcessIdentity.h"
#include <string>
namespace browser {
namespace process {
// Last browser observation, not a new readiness or physical scanout authority.
std::string rendererEvidenceJson(const Identity&, const std::string& session,
    const std::string& lifecycleState);
} // namespace process
} // namespace browser
