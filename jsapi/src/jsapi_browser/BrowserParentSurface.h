// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
#pragma once
#include <string>
namespace browser { namespace parent_surface {
// Private experimental transport. No public JSAPI or cross-application surface.
bool start(const std::string& workdir,const std::string& runtime,const std::string& session,const std::string& drmDevice,
           int nativeWidth,int nativeHeight,int nativeRotation,std::string& socket,std::string& error);
void stop(const std::string& session);
} }
