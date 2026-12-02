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


def render_icon(element, font_path):
    scale = 4
    image = Image.new('RGBA', (240 * scale, 240 * scale))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, 240 * scale - 1, 240 * scale - 1),
                           radius=56 * scale, fill='#e5f2eb', outline='#186447', width=4 * scale)
    draw.text((28 * scale, 24 * scale), str(element['number']),
              font=ImageFont.truetype(str(font_path), 28 * scale), fill='#284f40', anchor='lt')
    centered(draw, element['symbol'], ImageFont.truetype(str(font_path), 108 * scale),
             tuple(value * scale for value in (16, 58, 208, 117)), '#123e30')
    centered(draw, element['displayWeight'], ImageFont.truetype(str(font_path), 28 * scale),
             tuple(value * scale for value in (16, 185, 208, 32)), '#284f40')
    return image.resize((240, 240), Image.Resampling.LANCZOS)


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
    icon_metadata = PngImagePlugin.PngInfo()
    lead = next(element for element in data['elements'] if element['number'] == 82)
    icon_metadata.add_text('Source', SOURCE)
    icon_metadata.add_text('Generator', 'scripts/generate_periodic_glyphs.py; original element-tile geometry')
    icon_metadata.add_text('Labels', ' '.join((str(lead['number']), lead['symbol'], lead['displayWeight'])))
    render_icon(lead, args.font).save(ROOT/'icon.png', pnginfo=icon_metadata, optimize=True)
    manifest = dict(source=SOURCE, revision=REVISION,
        font_sha256=hashlib.file_digest(args.font.open('rb'), 'sha256').hexdigest(),
        generator='scripts/generate_periodic_glyphs.py',
        generator_sha256=hashlib.file_digest(Path(__file__).open('rb'), 'sha256').hexdigest(),
        icon_design=dict(motif='lead-element', labels=[str(lead['number']), lead['symbol'], lead['displayWeight']],
                         size=240, corner_radius=56, transparent_corners=True, chinese_name=False),
        icon_sha256=hashlib.file_digest((ROOT/'icon.png').open('rb'), 'sha256').hexdigest(),
        glyphs={p.name: hashlib.file_digest(p.open('rb'), 'sha256').hexdigest() for p in sorted(output.glob('*.png'))})
    (output/'provenance.json').write_text(json.dumps(manifest, indent=2)+'\n')
    print('Rendered all 118 exact glyphs and the rounded 240x240 Pb icon without a Chinese label')


if __name__ == '__main__': main()
