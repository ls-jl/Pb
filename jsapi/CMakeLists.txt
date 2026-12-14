# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
cmake_minimum_required(VERSION 3.10)
project(jsapi_browser C CXX)

set(CMAKE_CXX_STANDARD 11)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

set(IOT_UI_SDK_PATH "${CMAKE_CURRENT_SOURCE_DIR}/iot-miniapp-sdk")
include_directories("${CMAKE_CURRENT_SOURCE_DIR}")
include_directories("${IOT_UI_SDK_PATH}/include")

if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE "Release")
endif()

if(CMAKE_BUILD_TYPE STREQUAL "Debug")
    set(BUILD_FLAGS "-Wall -Werror=return-type -g -O0")
else()
    set(BUILD_FLAGS "-Wall -Werror=return-type -Os -g")
endif()

set(CMAKE_C_FLAGS "${CMAKE_C_FLAGS} ${BUILD_FLAGS}")
set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} ${BUILD_FLAGS}")
set(CMAKE_SKIP_BUILD_RPATH true)

add_definitions(-D__DEBUG -DHAASUI_LOG_TO_SYSLOG)

file(GLOB_RECURSE SDK_SOURCES "${IOT_UI_SDK_PATH}/src/*.cpp")
file(GLOB_RECURSE BROWSER_SOURCES "${CMAKE_CURRENT_SOURCE_DIR}/src/*.cpp")

set(PARENT_DRM_SOURCE "${CMAKE_CURRENT_SOURCE_DIR}/src/jsapi_browser/BrowserParentDrm.c")
add_library(jsapi_browser SHARED ${SDK_SOURCES} ${BROWSER_SOURCES} ${PARENT_DRM_SOURCE})
set_source_files_properties(${PARENT_DRM_SOURCE} PROPERTIES COMPILE_FLAGS "-std=c11 -fvisibility=hidden")
# Old MiniApp-loaded copies can remain mapped after uninstall. Isolate the
# browser's C++ helpers/statics without changing the vendor SDK's export or
# unload policy. JQUICK_EXPORT keeps the explicit module entry visible.
set_source_files_properties(${BROWSER_SOURCES} PROPERTIES COMPILE_FLAGS "-fvisibility=hidden -fvisibility-inlines-hidden")
set_property(SOURCE "${CMAKE_CURRENT_SOURCE_DIR}/src/jsapi_browser/BrowserParentSurface.cpp"
    APPEND_STRING PROPERTY COMPILE_FLAGS " -std=c++17")
add_executable(browser-spawn tools/browser-spawn.c)
target_include_directories(jsapi_browser PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/src/jsapi_browser")

if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
    target_link_libraries(jsapi_browser dl pthread -Wl,-unresolved-symbols=ignore-all)
elseif(CMAKE_SYSTEM_NAME STREQUAL "Darwin")
    target_link_libraries(jsapi_browser dl pthread -Wl,-undefined,dynamic_lookup)
else()
    target_link_libraries(jsapi_browser dl pthread)
endif()

set(CMAKE_VERBOSE_MAKEFILE ON)
