# FFmpeg ARM64 CRC backport

Apply the named patch in `series` with `git apply` in the separate
`third_party/ffmpeg` checkout pinned by Chromium at
`ad41607c61898cf7150e0fb20fe4bbabd44922a3`. Do not stage changes in that checkout.
The Pb patch brings in the **entire** upstream file, not just a different
license header. The earlier bytes and earlier AMRs are not relabeled.

- [Original file](https://raw.githubusercontent.com/FFmpeg/FFmpeg/5085432f8b8ad73b77f137cffe67566d95293fba/libavutil/aarch64/crc.S)
  SHA256 `a1f6efb6ce184a9bf2717e6c8dddd2ed87a98fdb7b2b15b705f4b7235bfe3742`.
- [Upstream correction](https://github.com/FFmpeg/FFmpeg/commit/2f2d6f21eb194ff127344c3b0d038f5069182cfa),
  [full selected file](https://raw.githubusercontent.com/FFmpeg/FFmpeg/2f2d6f21eb194ff127344c3b0d038f5069182cfa/libavutil/aarch64/crc.S)
  SHA256 `a6a495ffc05bce2b20a0998a34fc46a25c656518be082730940a6acd18716460`,
  LGPL-2.1-or-later. Preserve both contributor notices. Includes intervening
  implementation changes; no other FFmpeg files are updated.

The production pen_browser build runs `scripts/audit_ffmpeg_inputs.py`
after GN generation and before Ninja compilation. It compares selected
sources and flags with `licenses/ffmpeg-inputs.json`, preprocesses with
the actual target compiler, and checks the exact FFmpeg dependency set.
The engine receipt and package admission bind the expected report and
audit inputs. The source exporter replays the same patches in a temporary
Git index; unreviewed changes are rejected.

Review upstream terms and code manually before changing any pin. Novel
configurations, extra dependencies and changed files require new evidence;
a build result alone does not establish distribution permission. Keep
FFmpeg CREDITS and COPYING files with the corresponding source.
