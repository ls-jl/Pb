# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Exact public keyboard controls, excluding the display's alpha-rounded edge.

These measured regions are Y07/native-direction only. Never use this to infer
composition, natural confirmation or another firmware's keyboard geometry.
"""
import hashlib

KEYBOARD_REGIONS = ((0, 738, 568, 1096), (30, 1128, 100, 1185))
LITERAL_Q_REGION = (10, 682, 47, 719)
# Measured primary snapshots in current-be-y07-four-ime-gpu-20261020-b.
LITERAL_Q_SHA256 = '0a24b53f8dc35a34e95637dd7ffeeda3fa2ad29c73b2994e24111dd1b0bb77a1'


def keyboard_layout_matches(actual, expected):
    assert actual.size == expected.size == (568, 1210), 'Unverified keyboard geometry'
    assert actual.mode == expected.mode == 'RGB', 'Convert captures explicitly to RGB'
    return all(actual.crop(box).tobytes() == expected.crop(box).tobytes() for box in KEYBOARD_REGIONS)


def literal_q_candidate_matches(image, expected_sha256=LITERAL_Q_SHA256):
    assert image.size == (568, 1210) and image.mode == 'RGB', 'Unverified keyboard geometry'
    return hashlib.sha256(image.crop(LITERAL_Q_REGION).tobytes()).hexdigest() == expected_sha256
