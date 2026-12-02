#!/usr/bin/env python3
"""Render exact element-name glyphs so old firmware fonts cannot show tofu."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, PngImagePlugin

ROOT = Path(__file__).resolve().parents[1]
REVISION = 'f8d157532fbfaeda587e826d4cd5b21a49186f7c'
SOURCE = 'https://github.com/notofonts/noto-cjk/blob/' + REVISION + '/Sans/OTF/SimplifiedChinese/NotoSansCJKsc-Regular.otf'
FONT_SHA256 = '2c76254f6fc379fddfce0a7e84fb5385bb135d3e399294f6eeb6680d0365b74b'


def centered(draw, text, font, box, fill):
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font)
    x, y, width, height = box
    draw.text((x + (width - right + left) / 2 - left,
               y + (height - bottom + top) / 2 - top), text, font=font, fill=fill)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--font', type=Path, required=True)
    args = parser.parse_args()
    with args.font.open('rb') as source:
        assert hashlib.file_digest(source, 'sha256').hexdigest() == FONT_SHA256, 'Pinned Noto font hash mismatch'
    data = json.loads((ROOT/'src/data/periodic-elements.json').read_text())
    output = ROOT/'src/assets/periodic'
    output.mkdir(parents=True, exist_ok=True)
    font = ImageFont.truetype(str(args.font), 132)
    missing = bytes(font.getmask('\U0010ffff'))
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text('Source', SOURCE)
    metadata.add_text('Generator', 'scripts/generate_periodic_glyphs.py; scientific labels, not an illustration')
    imports, bindings = [], []
    for element in data['elements']:
        name = element['nameZh']
        assert bytes(font.getmask(name)) != missing, 'Missing exact glyph: ' + name
        image = Image.new('RGBA', (160, 160))
        centered(ImageDraw.Draw(image), name, font, (8, 8, 144, 144), '#16232a')
        assert image.getbbox(), 'Blank element glyph'
        image.save(output/(element['symbol']+'.png'), pnginfo=metadata, optimize=True)
        symbol = element['symbol']
        imports.append('import glyph'+symbol+" from '../assets/periodic/"+symbol+".png'")
        bindings.append('  '+symbol+': glyph'+symbol+',')
    (ROOT/'src/data/periodic-glyphs.js').write_text('\n'.join(imports)+'\n\nexport default {\n'+'\n'.join(bindings)+'\n}\n')
    icon = Image.new('RGB', (240, 240), '#e5f2eb')
    draw = ImageDraw.Draw(icon)
    draw.rounded_rectangle((5, 5, 234, 234), radius=16, outline='#186447', width=5)
    draw.text((20, 13), '82', font=ImageFont.truetype(str(args.font), 28), fill='#284f40')
    centered(draw, 'Pb', ImageFont.truetype(str(args.font), 100), (12, 42, 216, 111), '#123e30')
    centered(draw, '铅', ImageFont.truetype(str(args.font), 32), (12, 160, 216, 38), '#123e30')
    centered(draw, '207.2', ImageFont.truetype(str(args.font), 21), (12, 201, 216, 25), '#284f40')
    icon.save(ROOT/'icon.png', pnginfo=metadata)
    manifest = dict(source=SOURCE, revision=REVISION,
        font_sha256=hashlib.file_digest(args.font.open('rb'), 'sha256').hexdigest(),
        generator='scripts/generate_periodic_glyphs.py',
        icon_sha256=hashlib.file_digest((ROOT/'icon.png').open('rb'), 'sha256').hexdigest(),
        glyphs={p.name: hashlib.file_digest(p.open('rb'), 'sha256').hexdigest() for p in sorted(output.glob('*.png'))})
    (output/'provenance.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print('Rendered all 118 exact glyphs and the 240x240 Pb icon')


if __name__ == '__main__': main()
