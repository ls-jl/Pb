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
"""Shape every production picker sequence in the pinned, packaged font."""
import argparse
import ctypes as c
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import emoji_font


def verify(package):
    payload = emoji_font.read_package(package)
    header = Path(__file__).resolve().parents[1] / "embedder/pen_keyboard_emoji.h"
    sequences = re.findall(r'u"([^"]+)"', header.read_text(encoding="utf-8"))
    assert len(sequences) == 48
    hb = c.CDLL("libharfbuzz.so.0")
    ptr = c.c_void_p

    class Glyph(c.Structure):
        _fields_ = [(key, c.c_uint32) for key in
                    ("codepoint", "mask", "cluster", "private1", "private2")]

    def bind(name, result, *args):
        func = getattr(hb, "hb_" + name)
        func.restype, func.argtypes = result, args
        return func

    with tempfile.TemporaryDirectory(prefix="pen-emoji-font-") as temp:
        root = Path(temp)
        (root / "fonts").mkdir()
        (root / "licenses").mkdir()
        emoji_font.install(root, payload)
        font_path = root / "fonts/NotoColorEmoji.ttf"
        blob = bind("blob_create_from_file_or_fail", ptr, c.c_char_p)(bytes(font_path))
        assert blob
        face = bind("face_create", ptr, ptr, c.c_uint)(blob, 0)
        font = bind("font_create", ptr, ptr)(face)
        bind("ot_font_set_funcs", None, ptr)(font)
        for value in sequences:
            utf8 = value.encode("ascii").decode("unicode_escape").encode("utf-8")
            buffer = bind("buffer_create", ptr)()
            try:
                bind("buffer_add_utf8", None, ptr, c.c_char_p, c.c_int, c.c_uint,
                     c.c_int)(buffer, utf8, len(utf8), 0, len(utf8))
                bind("buffer_guess_segment_properties", None, ptr)(buffer)
                bind("shape", None, ptr, ptr, ptr, c.c_uint)(font, buffer, None, 0)
                length = c.c_uint()
                glyphs = bind("buffer_get_glyph_infos", c.POINTER(Glyph), ptr,
                              c.POINTER(c.c_uint))(buffer, c.byref(length))
                assert length.value == 1 and glyphs[0].codepoint, value
            finally:
                bind("buffer_destroy", None, ptr)(buffer)
        bind("font_destroy", None, ptr)(font)
        bind("face_destroy", None, ptr)(face)
        bind("blob_destroy", None, ptr)(blob)
    print(f"{len(sequences)} pinned emoji sequences shape to one non-missing glyph each")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("package", type=Path)
    verify(parser.parse_args().package)
