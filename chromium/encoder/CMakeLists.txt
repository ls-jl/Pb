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
cmake_minimum_required(VERSION 3.18)
project(pen_mpp_encoder LANGUAGES CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
find_path(MPP_HEADERS rk_mpi.h PATHS "${MPP_PREFIX}/include/rockchip" NO_DEFAULT_PATH NO_CMAKE_FIND_ROOT_PATH REQUIRED)
find_library(MPP_LIBRARY rockchip_mpp PATHS "${MPP_PREFIX}/lib" NO_DEFAULT_PATH NO_CMAKE_FIND_ROOT_PATH REQUIRED)
add_library(pen_mpp_encoder SHARED pen_mpp_encoder.cc)
target_include_directories(pen_mpp_encoder PRIVATE "${MPP_HEADERS}")
target_link_libraries(pen_mpp_encoder PRIVATE "${MPP_LIBRARY}")
target_compile_options(pen_mpp_encoder PRIVATE -Wall -Wextra -Werror)
target_link_options(pen_mpp_encoder PRIVATE "LINKER:--version-script=${CMAKE_CURRENT_SOURCE_DIR}/exports.map" "LINKER:-z,defs")
set_target_properties(pen_mpp_encoder PROPERTIES VERSION 2.0.0 SOVERSION 2 INSTALL_RPATH "$ORIGIN")
install(TARGETS pen_mpp_encoder LIBRARY DESTINATION lib)
