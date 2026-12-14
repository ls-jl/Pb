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
"""Physical Y07 Profile-name entry with exact public keyboard-layout guards."""
import json
import shlex

from native_y07_chinese_keyboard import type_zhong, validate_reference


def enter_profile_name(request, session, work, shell, wait, tap, capture, output, reference, evidence):
    q = shlex.quote
    assert request.get('kind') == 'new_profile' and request.get('session') == session
    assert request.get('text') == '' and request.get('inputType') == 'ZhCNPreferred'
    wait(lambda: 'keyboard textarea panel observed id=' + request['id'] in shell(
        'grep -F ' + q(request['id']) + ' /userdata/applog/YD_PEN_APP.log | tail -n 40'),
        'Profile request did not display its own textarea keyboard')

    def guarded_tap(point):
        assert shell('cat ' + q(work + '/input-enabled')).strip() == '0', 'Keyboard must own input'
        current = json.loads(shell('cat ' + q(work + '/keyboard/requests/current.json')))
        assert current.get('id') == request['id'] and current.get('session') == session, 'Stale Profile editor'
        tap(*point)

    evidence['profile_keyboard'] = dict(request_id=request['id'], backend='textarea',
        language_restored=False,
        physical_input=True, owned_done=False, natural_terminal_accepted=False)
    type_zhong(guarded_tap,capture,output,reference,'profile-keyboard',evidence['profile_keyboard'])
    guarded_tap((426, 24))
    bridge = shell('grep -F ' + q(request['id']) + ' /userdata/applog/YD_PEN_APP.log | tail -n 80')
    assert 'keyboard global request id=' + request['id'] not in bridge, 'Two keyboard backends started'
    evidence['profile_keyboard']['owned_done'] = True
    # The caller must verify the actual newly created database name, not merely
    # trust these pinyin key positions or a label in a keyboard screenshot.
    return '中'
