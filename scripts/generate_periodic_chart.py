#!/usr/bin/env python3
"""Author SVG masters and pre-rasterize bounded caches for old Falcon decoders."""
import argparse
import hashlib
import json
from pathlib import Path
import io
import cairosvg
import fontTools
from PIL import Image, PngImagePlugin
from generate_periodic_glyphs import FONT_SHA256, SOURCE, REVISION
from periodic_vector import PeriodicVector

ROOT = Path(__file__).resolve().parents[1]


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
    themes_path = ROOT/'src/data/periodic-theme.json'
    themes = json.loads(themes_path.read_text())
    cw, ch = layout['cellWidth'], layout['cellHeight']
    width = layout['left'] + layout['columns'] * cw
    height = layout['top'] + layout['rows'] * ch + layout['bottom']
    scale = layout['detailScale']
    output = ROOT/'src/assets/periodic-chart'
    output.mkdir(parents=True, exist_ok=True)
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text('Source', SOURCE)
    metadata.add_text('Generator', 'scripts/generate_periodic_chart.py')
    imports, names, vectors = [], [], {}
    vector = PeriodicVector(args.font)
    for theme in ('light', 'dark'):
        master = output/f'periodic-table-{theme}.svg'
        master.write_text(vector.chart(data, layout, themes[theme]))
        vectors[master.name] = sha(master)
        image = Image.open(io.BytesIO(cairosvg.svg2png(url=str(master), scale=scale))).convert('RGB')
        name = 'overview.png' if theme == 'light' else 'overview-dark.png'
        image.resize((width, height), Image.Resampling.LANCZOS).save(output/name, pnginfo=metadata, optimize=True)
        imports.append(f"import {theme}Overview from '../assets/periodic-chart/{name}'")
        for y in range(0, height, layout['tileSize']):
            for x in range(0, width, layout['tileSize']):
                column, row = x // layout['tileSize'], y // layout['tileSize']
                name = f'tile-{column}-{row}' + ('' if theme == 'light' else '-dark') + '.png'
                image.crop((x * scale, y * scale, min(x + layout['tileSize'], width) * scale,
                            min(y + layout['tileSize'], height) * scale)).save(output/name, pnginfo=metadata, optimize=True)
                imports.append(f"import {theme}Tile{column}_{row} from '../assets/periodic-chart/{name}'")
    for element in data['elements']:
        symbol = element['symbol']
        name = f'name-{symbol}-dark.png'
        body = vector.name(element['nameZh'], themes['dark']['text'])
        (output/name).write_bytes(cairosvg.svg2png(bytestring=body.encode()))
        imports.append(f"import name{symbol} from '../assets/periodic-chart/{name}'")
        names.append(f'    {symbol}: name{symbol}')
    tiles = []
    size = layout['tileSize']
    for y in range(0, height, size):
        for x in range(0, width, size):
            column, row = x // size, y // size
            tiles.append(f"  Object.freeze({{ key: '{column}-{row}', column: {column}, row: {row}, width: {min(size, width-x)}, height: {min(size, height-y)}, src: lightTile{column}_{row}, darkSrc: darkTile{column}_{row} }})")
    (ROOT/'src/data/periodic-chart.js').write_text('\n'.join(imports) +
        '\n\nexport default Object.freeze({ overview: lightOverview, darkOverview, darkNames: Object.freeze({\n' + ',\n'.join(names) +
        '\n  }), tiles: Object.freeze([\n' + ',\n'.join(tiles) + '\n]) })\n')
    record = dict(source=SOURCE, revision=REVISION, font_sha256=FONT_SHA256,
        dataset_sha256=sha(dataset), layout_sha256=sha(geometry),
        generator_sha256=sha(Path(__file__)), vector_generator_sha256=sha(ROOT/'scripts/periodic_vector.py'),
        theme_sha256=sha(themes_path), vectors=vectors,
        renderer=dict(cairosvg=cairosvg.__version__, fonttools=fontTools.__version__), width=width, height=height,
        detail_scale=scale, tiles=len(tiles),
        files={p.name: sha(p) for p in sorted(output.glob('*.png'))})
    (output/'provenance.json').write_text(json.dumps(record, indent=2)+'\n')
    print(f'Rendered {width}x{height} chart and {len(tiles)} bounded detail tiles from all 118 elements')


if __name__ == '__main__':
    main()
