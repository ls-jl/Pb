# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Offline checks of every scientific label and glyph in both SVG masters."""
import json
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
data = json.loads((ROOT/'src/data/periodic-elements.json').read_text())
layout = json.loads((ROOT/'src/data/periodic-layout.json').read_text())
themes = json.loads((ROOT/'src/data/periodic-theme.json').read_text())
ns = {'s': 'http://www.w3.org/2000/svg'}
original = None
for theme in ('light', 'dark'):
    source = (ROOT/f'src/assets/periodic-chart/periodic-table-{theme}.svg').read_bytes()
    root = ET.fromstring(source)
    assert root.attrib['viewBox'] == '0 0 1216 810'
    assert not any(root.iterfind('.//s:image', ns))
    assert not any(root.iterfind('.//s:text', ns)), 'all lettering must be font-independent outlines'
    assert root.find('s:rect', ns).attrib['fill'] == themes[theme]['background']
    paths = {node.attrib['id']: node.attrib['d'] for node in root.findall('s:defs/s:path', ns)}
    assert paths and all(paths.values())
    for use in root.findall('.//s:use', ns):
        ref = use.attrib['{http://www.w3.org/1999/xlink}href']
        assert ref.startswith('#') and ref[1:] in paths, 'no unresolved or external glyph'
    entries = {int(node.attrib['id'].split('-')[1]): node for node in root.findall('s:g', ns)
               if node.attrib.get('id', '').startswith('element-')}
    assert sorted(entries) == list(range(1, 119))
    positions = []
    for element in data['elements']:
        node = entries[element['number']]
        assert node.attrib['data-symbol'] == element['symbol']
        labels = [part.attrib['aria-label'] for part in node.findall('s:g', ns)]
        assert labels == [str(element['number']), element['symbol'], element['nameZh'], element['displayWeight']]
        box = node.find('s:rect', ns).attrib
        expected = (layout['left']+(element['column']-1)*layout['cellWidth'],
                    layout['top']+(element['row']-1)*layout['cellHeight'])
        assert (int(box['x']), int(box['y'])) == expected
        assert box['fill'] == themes[theme][element['region']]
        positions.append(expected)
        for char in ''.join(labels):
            assert f'g{ord(char):x}' in paths
    assert len(set(positions)) == 118
    if original is None:
        original = positions
    else:
        assert positions == original, 'theme must never move cells or hit targets'
print('118 vector cells x 2 themes: numbers, symbols, Chinese names, weights, placements and all outlined glyph references passed')
