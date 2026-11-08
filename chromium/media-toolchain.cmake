# Media-specific overrides take precedence over the shared standalone SDK.
set(_chromium_media_toolchain TRUE)
include("${CMAKE_CURRENT_LIST_DIR}/toolchain.cmake")
unset(_chromium_media_toolchain)
