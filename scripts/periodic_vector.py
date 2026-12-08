"""Data-bound SVG geometry with portable, pinned-font glyph outlines."""
from html import escape
from fontTools.ttLib import TTFont
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen


class PeriodicVector:
    def __init__(self, font_path):
        self.font = TTFont(font_path)
        self.glyphs = self.font.getGlyphSet()
        self.cmap = self.font.getBestCmap()
        self.units = self.font['head'].unitsPerEm
        self.cache = {}

    def glyph(self, char):
        if char not in self.cache:
            name = self.cmap.get(ord(char))
            if name is None or name == '.notdef':
                raise ValueError(f'Missing exact glyph U+{ord(char):04X}')
            outline, bounds = SVGPathPen(self.glyphs), BoundsPen(self.glyphs)
            self.glyphs[name].draw(outline)
            self.glyphs[name].draw(bounds)
            self.cache[char] = (outline.getCommands(), bounds.bounds,
                                self.font['hmtx'][name][0])
        return self.cache[char]

    def text(self, x, y, value, size, color):
        scale = size / self.units
        top = max((self.glyph(c)[1][3] for c in value if self.glyph(c)[1]), default=0)
        baseline = y + top * scale
        uses = []
        for char in value:
            _, _, advance = self.glyph(char)
            uses.append(f'<use xlink:href="#g{ord(char):x}" transform="translate({x:.4f} {baseline:.4f}) scale({scale:.6f} {-scale:.6f})"/>')
            x += advance * scale
        return f'<g fill="{color}" aria-label="{escape(value, quote=True)}">' + ''.join(uses) + '</g>'

    def document(self, width, height, body, title):
        definitions = ''.join(f'<path id="g{ord(char):x}" d="{path}"/>'
                              for char, (path, _, _) in sorted(self.cache.items()))
        return (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
                f'width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
                f'<title>{escape(title)}</title><defs>{definitions}</defs>{body}</svg>\n')

    def chart(self, data, layout, palette):
        cw, ch = layout['cellWidth'], layout['cellHeight']
        width = layout['left'] + layout['columns'] * cw
        height = layout['top'] + layout['rows'] * ch + layout['bottom']
        parts = [f'<rect width="{width}" height="{height}" fill="{palette["background"]}"/>']

        def cell(column, row, color):
            x, y = layout['left'] + (column - 1) * cw, layout['top'] + (row - 1) * ch
            return x, y, (f'<rect x="{x}" y="{y}" width="{cw-layout["gap"]}" '
                          f'height="{ch-layout["gap"]}" rx="3" fill="{color}" '
                          f'stroke="{palette["border"]}"/>')

        for e in data['elements']:
            x, y, rect = cell(e['column'], e['row'], palette[e['region']])
            parts.append(f'<g id="element-{e["number"]}" data-symbol="{e["symbol"]}"><title>' +
                         escape(f'{e["number"]} {e["symbol"]} {e["nameZh"]} {e["name"]}; Ar: {e["standard"] or "not defined"}') + '</title>' + rect)
            for dx, dy, value, size, color in (
                (3, 2, str(e['number']), 11, palette['number']),
                (3, 16, e['symbol'], 25, palette['text']),
                (3, 46, e['nameZh'], 16, palette['text']),
                (3, 63, e['displayWeight'], 11, palette['muted'])):
                parts.append(self.text(x + dx, y + dy, value, size, color))
            parts.append('</g>')
        for column in range(1, 19):
            parts.append(self.text(layout['left'] + (column - 1) * cw + 3, 2, str(column), 12, palette['axis']))
        for row in range(1, 11):
            if row != 8:
                parts.append(self.text(2, layout['top'] + (row - 1) * ch + 22,
                                       str(row) if row < 8 else '镧' if row == 9 else '锕', 12, palette['axis']))
        for row, label, span in ((6, '镧系', '57–71'), (7, '锕系', '89–103')):
            x, y, rect = cell(3, row, palette['placeholder'])
            parts += [rect, self.text(x + 3, y + 20, span, 11, palette['muted']),
                      self.text(x + 3, y + 40, label, 11, palette['muted'])]
        return self.document(width, height, ''.join(parts), '118 elements; ' + data['edition'])

    def name(self, value, color):
        _, bounds, _ = self.glyph(value)
        factor = 132 / self.units
        x = 80 - (bounds[0] + bounds[2]) * factor / 2
        y = 80 - (bounds[3] - bounds[1]) * factor / 2
        return self.document(160, 160, self.text(x, y, value, 132, color), value)
