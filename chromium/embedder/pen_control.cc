// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#include "pen_control.h"
namespace pen {
ControlDecoder::ControlDecoder(std::string_view session,uint32_t generation)
    :expected_(StopMessage(session,generation)),valid_(ControlSession(session)&&generation) {}
ControlDecoder::~ControlDecoder() = default;
}  // namespace pen
