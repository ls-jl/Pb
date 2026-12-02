#!/usr/bin/env python3
"""Render the data-bound Falcon chart and bounded-detail tiles, not a WebView."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, PngImagePlugin
from generate_periodic_glyphs import FONT_SHA256, SOURCE, REVISION

ROOT = Path(__file__).resolve().parents[1]
COLORS = {'main': '#e0eee5', 'transition-region': '#dfebf5', 'halogens': '#f6e1e3',
          'noble': '#ece4f4', 'lanthanoids': '#dcefed', 'actinoids': '#f7e8d7'}


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--font', type=Path, required=True)
    args = parser.parse_args()
    assert sha(args.font) == FONT_SHA256, 'Pinned Noto font hash mismatch'
    geometry = ROOT/'src/data/periodic-layout.json'
    dataset = ROOT/'src/data/periodic-elements.json'
    layout = json.loads(geometry.read_text())
    data = json.loads(dataset.read_text())
    cw, ch = layout['cellWidth'], layout['cellHeight']
    width = layout['left'] + layout['columns'] * cw
    height = layout['top'] + layout['rows'] * ch + layout['bottom']
    scale = layout['detailScale']
    image = Image.new('RGB', (width * scale, height * scale), '#f7f9fb')
    draw = ImageDraw.Draw(image)
    fonts = {size: ImageFont.truetype(str(args.font), size * scale) for size in (11, 12, 16, 25)}
    def text(x, y, value, size, color='#16232a'):
        draw.text((int(x * scale), int(y * scale)), value, font=fonts[size], fill=color, anchor='lt')
    def cell(column, row, color):
        x = layout['left'] + (column - 1) * cw
        y = layout['top'] + (row - 1) * ch
        box = tuple(int(v * scale) for v in (x, y, x + cw - layout['gap'], y + ch - layout['gap']))
        draw.rounded_rectangle(box, radius=3 * scale, fill=color, outline='#b9c9cf', width=scale)
        return x, y
    for element in data['elements']:
        x, y = cell(element['column'], element['row'], COLORS[element['region']])
        text(x + 3, y + 2, str(element['number']), 11, '#3d515b')
        text(x + 3, y + 16, element['symbol'], 25)
        text(x + 3, y + 46, element['nameZh'], 16)
        text(x + 3, y + 63, element['displayWeight'], 11, '#344b56')
    for column in range(1, 19):
        text(layout['left'] + (column - 1) * cw + 3, 2, str(column), 12, '#536673')
    for row in range(1, 11):
        if row == 8:
            continue
        text(2, layout['top'] + (row - 1) * ch + 22, str(row) if row < 8 else '镧' if row == 9 else '锕', 12, '#536673')
    for row, label, span in ((6, '镧系', '57–71'), (7, '锕系', '89–103')):
        x, y = cell(3, row, '#edf1f3')
        text(x + 3, y + 20, span, 11, '#344b56')
        text(x + 3, y + 40, label, 11, '#344b56')
    output = ROOT/'src/assets/periodic-chart'
    output.mkdir(parents=True, exist_ok=True)
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text('Source', SOURCE)
    metadata.add_text('Generator', 'scripts/generate_periodic_chart.py')
    image.resize((width, height), Image.Resampling.LANCZOS).save(output/'overview.png', pnginfo=metadata, optimize=True)
    imports = ["import overview from '../assets/periodic-chart/overview.png'"]
    tiles = []
    size = layout['tileSize']
    for y in range(0, height, size):
        for x in range(0, width, size):
            column, row = x // size, y // size
            name = f'tile-{column}-{row}.png'
            image.crop((x * scale, y * scale, min(x + size, width) * scale,
                        min(y + size, height) * scale)).save(output/name, pnginfo=metadata, optimize=True)
            variable = f'tile{column}_{row}'
            imports.append(f"import {variable} from '../assets/periodic-chart/{name}'")
            tiles.append(f"  Object.freeze({{ key: '{column}-{row}', column: {column}, row: {row}, width: {min(size, width-x)}, height: {min(size, height-y)}, src: {variable} }})")
    (ROOT/'src/data/periodic-chart.js').write_text('\n'.join(imports) +
        '\n\nexport default Object.freeze({ overview, tiles: Object.freeze([\n' + ',\n'.join(tiles) + '\n]) })\n')
    record = dict(source=SOURCE, revision=REVISION, font_sha256=FONT_SHA256,
        dataset_sha256=sha(dataset), layout_sha256=sha(geometry),
        generator_sha256=sha(Path(__file__)), width=width, height=height,
        detail_scale=scale, tiles=len(tiles),
        files={p.name: sha(p) for p in sorted(output.glob('*.png'))})
    (output/'provenance.json').write_text(json.dumps(record, indent=2)+'\n')
    print(f'Rendered {width}x{height} chart and {len(tiles)} bounded detail tiles from all 118 elements')


if __name__ == '__main__':
    main()
