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
"""Measured Y07 Profile geometry and stopped, suite-owned display setup only."""
import hashlib
from pathlib import Path
import shlex

from native_profile_geometry import ProfileGeometry

PROFILE_TEST_PACKAGE = '/userdisk/secondary/miniapp/data/mini_app/pkg/8001237796221269'
MODES = ('native', 'rotate90', 'rotate180', 'rotate270')


def profile_geometry(mode):
    assert type(mode) is str and mode in MODES, 'Unknown measured Profile direction'
    width, height, rotation = {
        'native': (568, 1210, 180), 'rotate90': (1210, 568, 270),
        'rotate180': (568, 1210, 0), 'rotate270': (1210, 568, 90),
    }[mode]
    return ProfileGeometry(width, height, rotation, (0, 568, 0, 1210))


def seed_stopped_display(shell, adb, output, work, mode, label, previous=None):
    """Exercise persisted-mode startup, not native-menu selection or a live edit."""
    profile_geometry(mode)
    assert label in ('start', 'reentry')
    assert previous is None or (type(previous) is str and previous in MODES)
    assert work == PROFILE_TEST_PACKAGE + '/data/browser/chromium', 'Not the owned application directory'
    q = shlex.quote
    shell('test -z "$(pidof pen_browser weston browser-supervisor || true)"')
    shell('test -d ' + q(PROFILE_TEST_PACKAGE + '/a/assets/browser-runtime'))
    for directory in (PROFILE_TEST_PACKAGE, PROFILE_TEST_PACKAGE + '/data',
                      PROFILE_TEST_PACKAGE + '/data/browser', work):
        shell('test ! -L ' + q(directory))
    path = work + '/display-mode'
    shell('test ! -L ' + q(path))
    if previous is None:
        shell('test ! -e ' + q(path))
    else:
        shell('test -f ' + q(path))
        assert shell('cat ' + q(path)).strip() == previous, 'Unexpected previous display mode'
        assert shell('stat -c %a ' + q(path)).strip() == '600'
    source = Path(output) / ('profile-display-' + label + '.txt')
    data = (mode + '\n').encode()
    with source.open('xb') as stream:
        stream.write(data)
    source.chmod(0o600)
    shell('umask 077; mkdir -p ' + q(work))
    temporary = path + '.fixture-' + label
    shell('test ! -e ' + q(temporary) + ' && test ! -L ' + q(temporary))
    adb('push', source, temporary)
    shell('chmod 600 ' + q(temporary) + ' && mv -f ' + q(temporary) + ' ' + q(path))
    assert shell('cat ' + q(path)).strip() == mode
    assert shell('stat -c %a ' + q(path)).strip() == '600'
    digest = hashlib.sha256(data).hexdigest()
    assert shell('sha256sum ' + q(path)).split()[0] == digest
    return dict(mode=mode, previous=previous, via='owned-stopped-display-mode',
                file_sha256=digest, permissions='600', native_menu_selection=False)
