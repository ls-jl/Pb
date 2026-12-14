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
"""Install only the pinned font and Debian's unmodified license notice."""
import hashlib
import io
from pathlib import Path
import subprocess
import tarfile

PACKAGE = "fonts-noto-color-emoji_2.042-1_all.deb"
PACKAGE_SHA256 = "a44240474017fd61016e28af81f3135d633a703cabe87949e07488046c5246d7"
FONT_SHA256 = "133d154996bfeabba951f4bf304bfd0f1432a51b96d8b59666e561bb6f57912f"
NOTICE_SHA256 = "3720722d2046accb40e1696f096b57c658b0b47d74031b3d114cf7545b840b3c"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read_package(path: Path):
    if not path.is_file() or path.stat().st_size > 20 * 1024**2:
        raise ValueError(f"Missing or invalid pinned emoji font package: {path}")
    # Feed verified bytes to dpkg instead of reopening a mutable input path.
    package = path.read_bytes()
    if digest(package) != PACKAGE_SHA256:
        raise ValueError("Noto Color Emoji package SHA256 mismatch")
    unpacked = subprocess.run(["dpkg-deb", "--fsys-tarfile", "-"], input=package,
                              capture_output=True, check=True, timeout=30).stdout
    with tarfile.open(fileobj=io.BytesIO(unpacked)) as tar:
        def read(name, expected):
            member = tar.getmember("./usr/share/" + name)
            if not member.isfile() or member.size > 16 * 1024**2:
                raise ValueError("Invalid emoji package member")
            with tar.extractfile(member) as stream:
                data = stream.read()
            if digest(data) != expected:
                raise ValueError("Emoji package member SHA256 mismatch")
            return data
        return (read("fonts/truetype/noto/NotoColorEmoji.ttf", FONT_SHA256),
                read("doc/fonts-noto-color-emoji/copyright", NOTICE_SHA256))


def install(runtime, payload):
    font, notice = payload
    (runtime / "fonts/NotoColorEmoji.ttf").write_bytes(font)
    (runtime / "licenses/NotoColorEmoji.copyright").write_bytes(notice)
