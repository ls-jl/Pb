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
"""Measured public Y07 keys; callers must guard the active request before taps."""
import hashlib
import json

from native_y07_keyboard_layout import KEYBOARD_REGIONS, keyboard_layout_matches


def validate_reference(directory):
    receipt=json.loads((directory/'receipt.json').read_text())
    assert receipt.get('restored') is True
    assert receipt.get('language_toggle_probe',{}).get('original_key_pixels_restored') is True
    return {name:hashlib.sha256((directory/name).read_bytes()).hexdigest()
            for name in ('receipt.json','owned-keyboard.png','language-toggle.png')}


def same_keys(actual, expected):
    from PIL import Image
    with Image.open(actual) as a, Image.open(expected) as b:
        return keyboard_layout_matches(a.convert('RGB'),b.convert('RGB'))


def type_zhong(tap,capture,output,reference,prefix,progress):
    progress.update(reference=validate_reference(reference),layout_regions=KEYBOARD_REGIONS,language_restored=False)
    def image(phase):
        name=prefix+'-'+phase+'.png'
        capture(name)
        return output/name
    assert same_keys(image('initial'),reference/'owned-keyboard.png'),'Unknown initial keyboard layout'
    try:
        tap((67,1150))
        assert same_keys(image('chinese'),reference/'language-toggle.png'),'Unknown Chinese keyboard layout'
        for point in ((109,962),(312,868),(485,778),(397,962),(256,868),(280,1050)):
            tap(point)
    finally:
        before=image('before-restore')
        if not same_keys(before,reference/'owned-keyboard.png'):
            assert same_keys(before,reference/'language-toggle.png'),'Do not toggle an unknown layout'
            tap((67,1150))
        progress['language_restored']=same_keys(image('restored'),reference/'owned-keyboard.png')
        assert progress['language_restored'],'Original public keyboard layout was not restored'
