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
set(CMAKE_SYSTEM_NAME Linux)
set(CMAKE_SYSTEM_PROCESSOR aarch64)
set(_work "$ENV{CHROMIUM_WORK_ROOT}")
if(NOT _work)
  set(_work /srv/Pb-build)
endif()
set(_sdk "$ENV{CHROMIUM_SDK_ROOT}")
if(NOT _sdk)
  set(_sdk "${_work}/sdk")
endif()
set(_sysroot "$ENV{DEB_SYSROOT}")
if(NOT _sysroot)
  set(_sysroot "${_sdk}/debian12-arm64")
endif()
set(_gcc "$ENV{JSAPI_TOOLCHAIN_ROOT}")
if(NOT _gcc)
  set(_gcc "$ENV{BR_TOOLCHAIN}")
endif()
if(NOT _gcc)
  set(_gcc "${_sdk}/toolchains/aarch64--glibc--stable-2018.11-1")
endif()
if(_chromium_media_toolchain)
  if(NOT "$ENV{CHROMIUM_MEDIA_SYSROOT}" STREQUAL "")
    set(_sysroot "$ENV{CHROMIUM_MEDIA_SYSROOT}")
  endif()
  if(NOT "$ENV{CHROMIUM_MEDIA_GCC}" STREQUAL "")
    set(_gcc "$ENV{CHROMIUM_MEDIA_GCC}")
  endif()
endif()
set(_retired_work "/srv/wpe-build")
get_filename_component(_retired_project "${CMAKE_CURRENT_LIST_DIR}/../../web_browser" ABSOLUTE)
foreach(_selected IN ITEMS _work _sdk _sysroot _gcc)
  get_filename_component(_resolved "${${_selected}}" REALPATH)
  cmake_path(IS_PREFIX _retired_work "${_resolved}" NORMALIZE _legacy_work)
  cmake_path(IS_PREFIX _retired_project "${_resolved}" NORMALIZE _legacy_project)
  if(_legacy_work OR _legacy_project)
    message(FATAL_ERROR "Legacy WPE build/source paths are not Chromium inputs: ${_selected}")
  endif()
endforeach()
set(CMAKE_SYSROOT "${_sysroot}")
set(CMAKE_C_COMPILER "$ENV{CHROMIUM_CLANG}")
if(NOT CMAKE_C_COMPILER)
  set(CMAKE_C_COMPILER clang-18)
endif()
set(CMAKE_CXX_COMPILER "$ENV{CHROMIUM_CLANGXX}")
if(NOT CMAKE_CXX_COMPILER)
  set(CMAKE_CXX_COMPILER clang++-18)
endif()
set(CMAKE_C_COMPILER_TARGET aarch64-buildroot-linux-gnu)
set(CMAKE_CXX_COMPILER_TARGET aarch64-buildroot-linux-gnu)
set(CMAKE_C_COMPILER_EXTERNAL_TOOLCHAIN "${_gcc}")
set(CMAKE_CXX_COMPILER_EXTERNAL_TOOLCHAIN "${_gcc}")
set(CMAKE_C_FLAGS_INIT "-mcpu=cortex-a53 -D_FILE_OFFSET_BITS=64 -D_LARGEFILE64_SOURCE")
set(CMAKE_CXX_FLAGS_INIT "-mcpu=cortex-a53 -D_FILE_OFFSET_BITS=64 -D_LARGEFILE64_SOURCE")
set(CMAKE_EXE_LINKER_FLAGS_INIT "-fuse-ld=lld-18")
set(CMAKE_SHARED_LINKER_FLAGS_INIT "-fuse-ld=lld-18")
set(CMAKE_FIND_ROOT_PATH_MODE_PROGRAM NEVER)
set(CMAKE_FIND_ROOT_PATH_MODE_LIBRARY ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_INCLUDE ONLY)
set(CMAKE_FIND_ROOT_PATH_MODE_PACKAGE ONLY)
