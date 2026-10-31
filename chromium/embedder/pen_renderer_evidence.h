// Copyright 2026 The Chromium Authors
// Use of this source code is governed by a BSD-style license in LICENSE.
#ifndef PEN_BROWSER_RENDERER_EVIDENCE_H_
#define PEN_BROWSER_RENDERER_EVIDENCE_H_
#include "pen-renderer-state.h"
#include <string>
namespace pen {
// Called on the sequenced IO runner, never during GPU painting or on each frame.
bool WriteRendererEvidence(const std::string& directory, pen_renderer_state state);
}  // namespace pen
#endif
