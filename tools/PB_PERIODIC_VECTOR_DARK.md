# Periodic Table Vector Masters And Dark Mode

## Implementation

- The theme command sits 12 logical pixels to the right of the 112-pixel zoom
  group. Both belong to the same visible/selected lifecycle condition. Toggling
  keeps the viewport, zoom and hit geometry, and remembers the choice for the
  current application process without altering browser theme settings.
- `src/assets/periodic-chart/periodic-table-{light,dark}.svg` are the vector
  masters, authored from the existing 118 records and shared cell geometry.
  Glyphs are outlines from the pinned Noto CJK font, with reused definitions.
  No image, script, remote resource or installed font is embedded or required.
- Old Falcon decoders do not have an SVG decoder on the inspected CHERRY
  firmware. The native page therefore retains pre-generated PNG display
  caches. This is not a claim that Falcon now decodes SVG directly. Both
  themes use the same one-overview plus visible-detail layout, dimensions,
  12 MiB detail budget and 16 ms input coalescing. Theme changes replace the
  image sources, not add an overlapping second table. No runtime SVG parsing,
  font outline generation or per-frame 118-cell layout is introduced.
- The full precision values, intervals and absent-standard-weight semantics
  remain unchanged. Dark details use light-colored cached name glyphs.

## Data Audit (2026-12-08)

All fields of all 118 records were compared with a fresh extraction from the
[CIAAW standard table](https://ciaaw.org/atomic-weights.htm) and
[abridged table](https://ciaaw.org/abridged-atomic-weights.htm). No differences
were found. These are the 2024 tables, including the revised Zr, Gd and Lu
values, not the older numerical values in the Chinese Chemical Society's
2019 reference table. Chinese names and positions keep the existing mapping;
the official [Chinese table reference](https://www.chemsoc.org.cn/a2613.html)
and the pinned font were checked, including the newer supplementary-plane
names. The offline vector tests check every name/codepoint, label, position
and glyph reference in both themes, not just Cr and Pb.

Recheck online without changing data:

```sh
python3 scripts/generate_periodic_data.py --check src/data/periodic-elements.json
```

Regenerate assets in a host-only environment with
`scripts/periodic-assets.requirements.txt`, then run:

```sh
python3 scripts/generate_periodic_chart.py --font /path/to/pinned/NotoSansCJKsc-Regular.otf
node scripts/test_periodic_table.mjs
```

Source tests cover six device orientations/sizes, bounded detail pixels,
same-range widget reuse, pinch/pan cancellation, hidden lifecycle, theme
changes, Cr/Pb entry and the actual Falcon template/asset bundle. Light and
dark master renders were visually inspected. These checks do not establish
native frame-time parity; no AMR or device installation was made for this UI
change. The existing launcher icon and name glyph assets are unchanged.
