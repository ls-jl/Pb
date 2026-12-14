#!/usr/bin/env python3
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
"""Offline source-v1 validation; no network or extension execution.

CRX3 signature verification and image decoding remain Chromium's responsibility.
This tool verifies archive structure and ZIP stable-key identity before publishing.
"""
import argparse
import base64
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import struct
import zipfile

JSON_LIMIT = IMAGE_LIMIT = 2 * 1024 * 1024
PACKAGE_LIMIT = 64 * 1024 * 1024
ID = re.compile(r"[a-p]{32}\Z")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique_pairs(pairs):
    value = {}
    for key, item in pairs:
        require(key not in value, "Duplicate JSON key: " + key)
        value[key] = item
    return value


def read_json(path):
    require(path.stat().st_size <= JSON_LIMIT, "JSON exceeds 2 MiB")
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_pairs)


def shape(value, fields):
    require(isinstance(value, dict) and set(value) == set(fields), "Unexpected or missing fields")


def text(value, limit, multiline=False):
    require(isinstance(value, str) and 0 < len(value.encode("utf-8")) <= limit, "Text length")
    require(all(ord(c) >= 32 and ord(c) != 127 or multiline and c in "\n\r\t" for c in value), "Control character")


def version(value):
    require(isinstance(value, str) and re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){0,3}", value), "Invalid version")
    values = [int(part) for part in value.split(".")]
    require(any(values) and max(values) <= 65535, "Version component range")


def resource(root, relative):
    require(isinstance(relative, str) and 0 < len(relative) <= 2048, "Invalid resource path")
    require(re.fullmatch(r"[a-zA-Z0-9._/-]+", relative), "Invalid path characters")
    parts = relative.split("/")
    require(all(part not in ("", ".", "..") for part in parts), "Path traversal")
    item = root
    for part in parts:
        item = item / part
        require(not item.is_symlink(), "Symlink: " + relative)
    require(item.is_file() and item.stat().st_nlink == 1, "Missing or linked resource: " + relative)
    return item


def artwork(path):
    require(0 < path.stat().st_size <= IMAGE_LIMIT, "Image exceeds 2 MiB")
    with path.open("rb") as stream:
        head = stream.read(12)
    require(head.startswith(b"\x89PNG\r\n\x1a\n") or head.startswith(b"\xff\xd8\xff") or
            head[:4] == b"RIFF" and head[8:] == b"WEBP", "Use PNG/JPEG/WebP artwork")


def archive(path, info, entry):
    require(path.stat().st_size == info["size"], "Package size mismatch")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    require(digest == info["sha256"], "Package SHA256 mismatch")
    if info["format"] == "crx3":
        with path.open("rb") as stream:
            header = stream.read(12)
        require(len(header) == 12 and header[:4] == b"Cr24" and struct.unpack_from("<I", header, 4)[0] == 3,
                "Not a CRX3 package")
        require(struct.unpack_from("<I", header, 8)[0] <= info["size"] - 12, "Invalid CRX3 header size")
    with zipfile.ZipFile(path) as package:
        members = package.infolist()
        require(len(members) <= 4096 and sum(row.file_size for row in members) <= PACKAGE_LIMIT, "Expanded archive limit")
        seen = set()
        for row in members:
            name = row.filename.rstrip("/")
            require(name and not name.startswith("/") and "\\" not in name and "\0" not in name and
                    all(part not in ("", ".", "..") for part in name.split("/")), "Unsafe ZIP path")
            require(name not in seen, "Duplicate ZIP path")
            seen.add(name)
            mode = row.external_attr >> 16
            require(not stat.S_ISLNK(mode) and not row.flag_bits & 1, "Linked or encrypted ZIP entry")
        require(package.testzip() is None, "ZIP integrity check failed")
        manifest_bytes = package.read("manifest.json")
        require(len(manifest_bytes) <= JSON_LIMIT, "Manifest exceeds limit")
        manifest = json.loads(manifest_bytes, object_pairs_hook=unique_pairs)
        require(manifest.get("manifest_version") == 3 and manifest.get("version") == entry["version"], "Manifest version mismatch")
        if info["format"] == "zip":
            key = base64.b64decode(manifest.get("key", ""), validate=True)
            require(bool(key), "Store ZIP requires manifest key")
            identity = hashlib.sha256(key).hexdigest()[:32].translate(str.maketrans("0123456789abcdef", "abcdefghijklmnop"))
            require(identity == entry["id"], "ZIP ID differs from manifest key")


def validate(root):
    require(root.is_absolute() and root.is_dir() and not root.is_symlink(), "Use a real absolute source directory")
    index = read_json(resource(root, "index.json"))
    shape(index, ("schema_version", "name", "extensions"))
    require(index["schema_version"] == 1, "Unsupported schema")
    text(index["name"], 128)
    require(isinstance(index["extensions"], list) and len(index["extensions"]) <= 1000, "Catalog entry limit")
    ids = set()
    for entry in index["extensions"]:
        shape(entry, ("id", "name", "summary", "version", "icon", "detail"))
        require(isinstance(entry["id"], str) and ID.fullmatch(entry["id"]) and entry["id"] not in ids, "Invalid or repeated ID")
        ids.add(entry["id"])
        text(entry["name"], 256); text(entry["summary"], 512); version(entry["version"])
        artwork(resource(root, entry["icon"]))
        detail = read_json(resource(root, entry["detail"]))
        shape(detail, ("schema_version", "id", "version", "description", "screenshots", "package"))
        require(detail["schema_version"] == 1 and detail["id"] == entry["id"] and detail["version"] == entry["version"], "Detail identity mismatch")
        text(detail["description"], 32768, True)
        require(isinstance(detail["screenshots"], list) and 1 <= len(detail["screenshots"]) <= 6, "Screenshot count")
        for image in detail["screenshots"]:
            shape(image, ("path", "description")); text(image["description"], 512); artwork(resource(root, image["path"]))
        info = detail["package"]
        shape(info, ("path", "format", "size", "sha256"))
        require(info["format"] in ("zip", "crx3") and type(info["size"]) is int and 0 < info["size"] <= PACKAGE_LIMIT, "Package size/format")
        require(isinstance(info["sha256"], str) and re.fullmatch("[0-9a-f]{64}", info["sha256"]), "Package digest")
        file = resource(root, info["path"])
        require(file.suffix == (".zip" if info["format"] == "zip" else ".crx"), "Package suffix")
        archive(file, info, entry)
    return len(ids)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    try:
        print(f"Source structure, files and packages verified: {validate(args.root)} entries")
        print("Chromium must still verify CRX3 signatures, decoded artwork, permissions and runtime compatibility.")
    except (ValueError, OSError, KeyError, zipfile.BadZipFile) as error:
        parser.exit(1, f"Invalid source: {error}\n")
