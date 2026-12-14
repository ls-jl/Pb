<!--
Copyright (c) 2026 ls-jl.
SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.

本文件是 Pb 项目的一部分。
可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。

This file is part of Pb.
Choose GNU AGPL version 3 only, or separate written authorization
from the applicable rightsholder(s), limited to the rights expressly granted.

第三方材料仍适用其原有许可。
Third-party materials remain under their respective licenses.
-->
# Keyboard And Page Tools Development Status

This is a source-only `dev` change. It does not qualify a rebuilt runtime,
AMR, public release, device screenshot or physical touch behavior.

## Keyboard

- The landscape editor starts below the existing candidate row. Raw pinyin
  or nine-key digits use a non-interactive overlay; portrait retains its
  existing layout. Selection grips and the edit menu are native sibling
  Views so they can extend beyond the editor without clipping or forwarding
  input to the page. The edit behavior uses PenChat `dev@fb2e8cd` as a reference,
  without importing its LVGL editor. Existing attribution is unchanged.
- Clipboard history belongs to the BrowserContext and is bounded by both
  entry count and UTF-16 bytes. The emoji picker builds one category at a time.
  The production IME carries numeric hints and a one-time-code flag without
  exposing form strings. Emoji insertion and deletion use the focused target;
  known HTML length constraints do not truncate inserted compounds.

## Page Tools

- The right-edge region and marker are computed in logical panel coordinates.
  Existing host admission and system-edge arbitration run first. Unclaimed
  contacts preserve their original relative timing. The browser no longer
  subscribes to, reads, or translates the physical scanning key.
- The virtual canvas sets a bounded native WebView size; its parent clips
  the rendered and hittable region. Pan moves the view origin while retaining
  its size. Zoom and canvas adjustments are current-document state only.

## Verification

Focused keyboard layout, controller, preview, raw contact, button repeat,
toolbar and canvas tests pass. The production seat suite exercises both edge
paths, cancellation, and timing. The pinned Chromium inputs compile affected
embedder object files and syntax-check patched Blink producers; the native
AArch64 JSAPI build also passes. Host HarfBuzz shapes all 48 picker entries to
single non-missing glyphs in the hash-verified packaged font.

Device validation remains pending. On a later qualified package, use
`chromium/tests/fixtures/page-canvas.html` to verify the actual WebView
resize, fixed QR visibility, native pan with no additional resize events, and
button/input/opaque-origin iframe hit testing. Check landscape keyboard
layer order, color emoji raster output, and both edge directions on device.
No package, install, release, push, or version change was performed.
