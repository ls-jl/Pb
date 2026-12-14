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
"""Check the complete offline periodic inventory. Never retrieve source pages."""
import hashlib
import io
import json
from pathlib import Path
from unittest.mock import patch

import generate_periodic_data as generator

ROOT = Path(__file__).resolve().parents[1]


def require(ok, label):
    if not ok:
        raise ValueError('Frontend provenance: ' + str(label))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def checked(path, expected):
    require(path.resolve(strict=True) == path and digest(path.read_bytes()) == expected, path)


def periodic(pins, html=None, font=None):
    for name, expected in pins['periodic_sha256'].items():
        checked(ROOT / name, expected)
    data = json.loads((ROOT / 'src/data/periodic-elements.json').read_bytes())
    require((data['edition'], data['retrieved']) == ('CIAAW 2024', '2026-12-02'), 'CIAAW edition')
    require({k: v['url'] for k, v in data['sources'].items()} == generator.SOURCES, 'CIAAW URLs')
    elements = data['elements']
    require([e['number'] for e in elements] == list(range(1, 119)), 'atomic numbers')
    require(len({e['symbol'] for e in elements}) == 118, 'symbols')
    for e, chinese in zip(elements, generator.CHINESE, strict=True):
        position = tuple(e[k] for k in ('period', 'group', 'column', 'row', 'region'))
        require(position == generator.placement(e['number']) and e['nameZh'] == chinese, e['symbol'])
        weight = e['abridged']
        require((weight is None) == (e['standard'] is None), e['symbol'])
        require(e['displayWeight'] == (weight.split('\u00b1')[0].strip() if weight else '\u2014'), e['symbol'])
    require(sum(e['standard'] is None for e in elements) == 34 and
            sum((e['standard'] or '').startswith('[') for e in elements) == 14, 'weight coverage')
    if html is not None:
        # Replay only the exact recorded bytes through the unmodified parser.
        pages = {}
        for item in data['sources'].values():
            path = html / item['url'].rsplit('/', 1)[1]
            body = path.read_bytes()
            require(digest(body) == item['sha256'], path)
            pages[item['url']] = body
        with patch.object(generator, 'urlopen', lambda url, timeout: io.BytesIO(pages[url])):
            replay = generator.collect()
        replay['retrieved'] = data['retrieved']
        require(replay == data, 'CIAAW replay')

    glyph = json.loads((ROOT / 'src/assets/periodic/provenance.json').read_bytes())
    chart = json.loads((ROOT / 'src/assets/periodic-chart/provenance.json').read_bytes())
    for key in ('source', 'revision', 'font_sha256'):
        require(glyph[key] == chart[key], key)
    if font is not None:
        checked(font, glyph['font_sha256'])
    checked(ROOT / 'icon.png', glyph['icon_sha256'])
    checked(ROOT / glyph['generator'], glyph['generator_sha256'])
    for key, name in [('dataset', 'src/data/periodic-elements.json'), ('layout', 'src/data/periodic-layout.json'),
                      ('theme', 'src/data/periodic-theme.json'), ('generator', 'scripts/generate_periodic_chart.py'),
                      ('vector_generator', 'scripts/periodic_vector.py')]:
        checked(ROOT / name, chart[key + '_sha256'])

    names = {e['symbol'] + '.png' for e in elements}
    tiles = {f'tile-{x}-{y}{mode}.png' for x in range(7) for y in range(5) for mode in ('', '-dark')}
    chart_files = tiles | {'overview.png', 'overview-dark.png'} | {f"name-{e['symbol']}-dark.png" for e in elements}
    require(glyph['glyphs'].keys() == names and chart['files'].keys() == chart_files, 'PNG coverage')
    require(chart['vectors'].keys() == {'periodic-table-light.svg', 'periodic-table-dark.svg'}, 'SVG coverage')
    images = {}
    for area, entries in [('periodic', glyph['glyphs']), ('periodic-chart', chart['files'] | chart['vectors'])]:
        directory = ROOT / 'src/assets' / area
        require({p.name for p in directory.iterdir()} == set(entries) | {'provenance.json'}, directory)
        for name, expected in entries.items():
            path = directory / name
            checked(path, expected)
            if name.endswith('.png'):
                images[path.relative_to(ROOT).as_posix()] = expected
    return images
