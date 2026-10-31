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
