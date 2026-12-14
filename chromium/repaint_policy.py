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
"""Admission of source-bound, bounded GPU repaint-window experiments."""


def command_window(command):
    assert type(command) is list and all(type(arg) is str for arg in command)
    windows=[]
    for index,arg in enumerate(command):
        define=command[index+1] if arg=='-D' and index+1<len(command) else arg[2:] if arg.startswith('-D') else ''
        if define.split('=',1)[0]!='PEN_REPAINT_WINDOW_TRIAL':continue
        assert arg!='-D','Trial compiler define must use canonical combined form'
        value=define.split('=',1)
        assert len(value)==2 and value[1] in ('7','11','13'),'Unknown repaint trial define'
        windows.append(int(value[1]))
    assert len(windows)<=1,'Repeated repaint trial define'
    return windows[0] if windows else None


def platform_window(build):
    if build is None:return None
    assert type(build) is dict
    value=build.get('repaint_window_trial_ms')
    assert value is None or type(value) is int and value in (7,11,13),'Invalid repaint trial declaration'
    assert command_window(build.get('compile_command',[]))==value,'Repaint trial is not bound to its actual compiler arguments'
    return value


def verify_repaint_manifest(manifest):
    value=manifest.get('repaint_window_trial_ms')
    assert value is None or type(value) is int and value in (7,11,13),'Invalid repaint trial'
    assert platform_window(manifest.get('platform',{}).get('build'))==value,'Repaint trial platform/manifest mismatch'
    if value is not None:
        assert manifest.get('engine')=='pen_browser' and manifest.get('platform',{}).get('available')=='cooperative'
        assert manifest.get('distribution_variant')=='gpu-private','Repaint experiment requires the isolated GPU diagnostic variant'
        assert not manifest.get('wayland_sync_file') and not manifest.get('wayland_frame_clock'),'Keep repaint and synchronization/clock experiments separate'
    return value


def verify_repaint_launch(manifest,gpu_mode,diagnostics,timeout,startup_override=''):
    value=verify_repaint_manifest(manifest)
    if value is not None:
        assert gpu_mode=='auto' and diagnostics and type(timeout) is int and 15<=timeout<=3600 and startup_override!='off', \
            'Repaint trial requires explicitly bounded GPU diagnostics'
    return value
