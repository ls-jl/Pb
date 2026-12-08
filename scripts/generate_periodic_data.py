#!/usr/bin/env python3
"""Extract numeric facts from primary CIAAW tables; no runtime network access."""
import argparse
import datetime
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
from urllib.request import urlopen

SOURCES = {
    'standard': 'https://ciaaw.org/atomic-weights.htm',
    'abridged': 'https://ciaaw.org/abridged-atomic-weights.htm',
}
CHINESE = '''氢 氦 锂 铍 硼 碳 氮 氧 氟 氖 钠 镁 铝 硅 磷 硫 氯 氩 钾 钙
钪 钛 钒 铬 锰 铁 钴 镍 铜 锌 镓 锗 砷 硒 溴 氪 铷 锶 钇 锆 铌 钼 锝 钌 铑 钯 银 镉 铟 锡
锑 碲 碘 氙 铯 钡 镧 铈 镨 钕 钷 钐 铕 钆 铽 镝 钬 铒 铥 镱 镥 铪 钽 钨 铼 锇 铱 铂 金 汞
铊 铅 铋 钋 砹 氡 钫 镭 锕 钍 镤 铀 镎 钚 镅 锔 锫 锎 锿 镄 钔 锘 铹
𬬻 𬭊 𬭳 𬭛 𬭶 鿏 𫟼 𬬭 鿔 鿭 𫓧 镆 𫟷 鿬 鿫'''.split()


class Table(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.row, self.cell = [], None, None

    def handle_starttag(self, tag, attrs):
        if tag == 'tr': self.row = []
        elif tag in ('td', 'th') and self.row is not None: self.cell = []

    def handle_data(self, data):
        if self.cell is not None: self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ('td', 'th') and self.cell is not None:
            self.row.append(' '.join(''.join(self.cell).split()))
            self.cell = None
        elif tag == 'tr' and self.row is not None:
            if len(self.row) >= 4 and self.row[0].isdigit(): self.rows.append(self.row)
            self.row = None


def placement(number):
    if 57 <= number <= 71: return 6, None, number - 54, 9, 'lanthanoids'
    if 89 <= number <= 103: return 7, None, number - 86, 10, 'actinoids'
    starts = ((1, 1), (3, 2), (11, 3), (19, 4), (37, 5), (55, 6), (87, 7))
    start, period = next((s, p) for s, p in reversed(starts) if number >= s)
    offset = number - start
    if period == 1: group = 1 if number == 1 else 18
    elif period in (2, 3): group = offset + 1 if offset < 2 else offset + 11
    elif period in (6, 7): group = offset + 1 if offset < 2 else offset - 13
    else: group = offset + 1
    region = 'main' if group in (1, 2, 13, 14, 15, 16) else 'halogens' if group == 17 else 'noble' if group == 18 else 'transition-region'
    return period, group, group, period, region


def collect():
    tables, provenance = {}, {}
    for kind, url in SOURCES.items():
        with urlopen(url, timeout=30) as response:
            body = response.read(2 * 1024 * 1024 + 1)
        assert len(body) <= 2 * 1024 * 1024
        parser = Table(); parser.feed(body.decode('utf-8'))
        assert len(parser.rows) == 118, 'Missing or duplicate primary-source rows'
        values = {int(row[0]): row for row in parser.rows}
        assert len(values) == 118 and sorted(values) == list(range(1, 119))
        tables[kind] = values
        provenance[kind] = {'url': url, 'sha256': hashlib.sha256(body).hexdigest()}
    assert len(CHINESE) == 118
    elements = []
    for number in range(1, 119):
        full, short = tables['standard'][number], tables['abridged'][number]
        assert full[:3] == short[:3]
        period, group, column, row, region = placement(number)
        standard = ''.join(full[3].split())
        abridged = short[3]
        missing = standard in ('—', '-', '')
        assert missing == (abridged in ('—', '-', ''))
        display = '—' if missing else abridged.split('±')[0].strip()
        elements.append(dict(number=number, symbol=full[1], name=full[2], nameZh=CHINESE[number-1],
            standard=None if missing else standard, abridged=None if missing else abridged,
            displayWeight=display, period=period, group=group, column=column, row=row, region=region))
    assert elements[81]['symbol'] == 'Pb' and elements[81]['standard'] == '[206.14,207.94]'
    assert elements[39]['standard'] == '91.222(3)'
    return {'edition': 'CIAAW 2024', 'retrieved': datetime.date.today().isoformat(),
        'sources': provenance, 'elements': elements}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument('--output', type=Path)
    target.add_argument('--check', type=Path, help='Compare every field without rewriting the offline dataset')
    args = parser.parse_args()
    result = collect()
    if args.check:
        current = json.loads(args.check.read_text())
        assert current['edition'] == result['edition']
        assert current['elements'] == result['elements'], 'Offline element records differ from the primary tables'
        print('All fields of all 118 offline elements match both current CIAAW tables')
    else:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
        print('Validated 118 elements from both primary tables')
