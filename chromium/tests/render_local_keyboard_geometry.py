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
"""Render actual C++ layout bounds, not a Views/device screenshot or an IME test."""
import argparse
import hashlib
import html
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

PROJECT = Path(__file__).resolve().parents[2]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reference', type=Path, required=True)
    baseline = parser.add_mutually_exclusive_group()
    baseline.add_argument('--previous-header', type=Path)
    baseline.add_argument('--previous-evidence', type=Path)
    parser.add_argument('--previous-evidence-key', default='after-936x280')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--portrait-only', action='store_true')
    parser.add_argument('--portrait-layout', type=int, choices=(0, 1, 2), default=2)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    current = PROJECT/'chromium/embedder/pen_local_keyboard_layout.h'
    surface_source = PROJECT/'chromium/embedder/pen_local_keyboard_surface.h'
    previous = json.loads(args.previous_evidence.read_text()) if args.previous_evidence else None
    labels = dict(numbers='123', symbols='#+=', language='Lang', layout='26',
                  shift='Shift', backspace='Del', space='拼音', enter='Enter')
    blocks = ['<h1>Keyboard geometry comparison</h1>',
        '<p>Reference: existing PenChat capture. Other panels: actual C++ geometry rendered as HTML; '
        'NOT Chromium Views or device screenshots. Icon/font rendering is illustrative. '
        'Portrait OFF/ON share physical 280 x 936; CSS matrix and logical sizes come directly from '
        'LocalKeyboardPresentation, not a renderer-authored rotation.</p>',
        '<h2>PenChat reference · 936 × 280</h2><img width="936" height="280" src="'+args.reference.resolve().as_uri()+'">']
    evidence = dict(reference=str(args.reference.resolve()), reference_sha256=sha(args.reference),
        source_sha256=sha(current), renderer_sha256=sha(Path(__file__)),
        previous_header_sha256=sha(args.previous_header) if args.previous_header else None,
        surface_source=str(surface_source), surface_source_sha256=sha(surface_source),
        previous_evidence=dict(path=str(args.previous_evidence.resolve()),
            sha256=sha(args.previous_evidence), key=args.previous_evidence_key,
            source_sha256=previous['source_sha256']) if previous else None,
        view_sha256=sha(PROJECT/'chromium/embedder/pen_local_keyboard_view.cc'),
        geometry_exporter_sha256=sha(PROJECT/'chromium/tests/local_keyboard_geometry_dump.cc'),
        scope='C++ geometry diagnostic only; not Views/hardware acceptance',
        portrait_only=args.portrait_only, portrait_layout=args.portrait_layout, layouts={})
    with tempfile.TemporaryDirectory(prefix='keyboard-geometry-render-') as temporary:
        temp = Path(temporary)
        screenshot_height = 600
        versions = ([('before', args.previous_header)]
                    if args.previous_header or previous else []) + [('after', current)]
        if args.portrait_only: versions = [('after', current)]
        for name, header in versions:
            binary = temp/name
            if header:
                subprocess.run(['c++', '-std=c++17', '-O2', '-I'+str(header.parent),
                    *(['-DPEN_REFERENCE_LAYOUT'] if name == 'after' else []),
                    str(PROJECT/'chromium/tests/local_keyboard_geometry_dump.cc'), '-o', str(binary)], check=True)
            scenarios = [(936, 280, 0, 0, 0, 0, 0, 0, 0, 'zh26')]
            if name == 'after':
                scenarios += [
                    (936, 280, 2, 0, 0, 0, 0, 0, 0, 'T9-empty'),
                    (936, 280, 2, 0, 1, 0, 0, 0, 0, 'T9-composing-no-candidates'),
                    (936, 280, 2, 0, 1, 0, 0, 0, 10, 'T9-candidates-compact'),
                    (936, 280, 0, 0, 1, 0, 0, 0, 10, 'zh26-candidates-compact'),
                    (936, 280, 0, 0, 1, 0, 0, 0, 10, 'zh26-candidates-all'),
                    (280, 936, 2, 0, 1, 0, 0, 0, 10, 'portrait-candidates-all'),
                    (936, 280, 2, 0, 0, 2, 0, 0, 0, 'T9-punctuation'),
                    (936, 280, 2, 0, 0, 1, 0, 0, 0, 'T9-layout-menu'),
                    (936, 280, 0, 1, 0, 0, 0, 0, 0, 'numbers'),
                    (936, 280, 0, 2, 0, 0, 0, 0, 0, 'symbols'),
                    (936, 280, 1, 0, 1, 0, 0, 0, 10, 'English-parked'),
                    (936, 280, 1, 2, 0, 0, 1, 0, 0, 'password-symbols'),
                    (280, 936, args.portrait_layout, 0, 0, 0, 0, 0, 0, 'portrait-toggle-OFF'),
                    (280, 936, args.portrait_layout, 0, 0, 0, 0, 1, 0, 'portrait-toggle-ON'),
                ]
            if args.portrait_only:
                scenarios = [row for row in scenarios if row[-1].startswith('portrait-toggle-')]
            for width, height, layout, page_id, composing, popup, password, toggle, count, title in scenarios:
                if title != 'portrait-toggle-ON': screenshot_height += height + 80
                arguments = [width, height, layout, page_id]
                if name == 'after': arguments += [composing, popup, password, toggle,
                                                    int(title.endswith('candidates-all')), count,0,0,
                                                    'rotate90' if height>width else 'native']
                geometry = (previous['layouts'][args.previous_evidence_key] if name == 'before' and previous
                    else json.loads(subprocess.check_output([str(binary), *map(str, arguments)])))
                evidence['layouts'][f'{name}-{title}-{width}x{height}'] = geometry
                if title == 'portrait-toggle-OFF': blocks.append('<div class="portrait-pair">')
                logical_width, logical_height = geometry.get('logical_size', [width, height])
                affine = ','.join(map(str, geometry.get('affine', [1, 0, 0, 1, 0, 0])))
                blocks.append(f'<section><h2>{name} · {title} · physical {width} × {height} · '
                    f'logical {logical_width} × {logical_height} · geometry only</h2>')
                blocks.append(f'<div class="screen {name}" style="width:{width}px;height:{height}px">')
                blocks.append(f'<div class="local" style="width:{logical_width}px;height:{logical_height}px;'
                    f'transform:matrix({affine})">')
                def box(rect, label, kind='key', inset=2, action=None):
                    x,y,w,h=rect
                    if w <= 0 or h <= 0: return
                    inset=min(inset,w//2,h//2)
                    paths = {'enter':'M20 5V14H4M9 9L4 14L9 19',
                             'backspace':'M9 6H21V18H9L3 12ZM12 9L18 15M18 9L12 15',
                             'shift':'M5 14L12 7L19 14',
                             'language':'M2 12H22M12 2C5 6 5 18 12 22C19 18 19 6 12 2M12 2A10 10 0 1 0 12 22A10 10 0 1 0 12 2',
                             'paste':'M8 5H4V22H20V5H16M8 2H16V7H8ZM8 12H16M8 17H16'}
                    content = html.escape(label)
                    if action in paths:
                        content = '<svg viewBox="0 0 24 24"><path d="'+paths[action]+'"/></svg>'
                    blocks.append(f'<div class="{kind}" style="left:{x+inset}px;top:{y+inset}px;'
                        f'width:{w-2*inset}px;height:{h-2*inset}px">{content}</div>')
                for key in geometry['keys']:
                    action=key['action']
                    box(key['rect'], key.get('label', action[5:] if action.startswith('text:')
                        else labels.get(action, action)), action=action)
                box(geometry['preview'], '输入预览', 'preview', 1)
                if 'preedit' in geometry:
                    if composing and not password and layout != 1:
                        box(geometry['preedit'], '64426' if layout == 2 else 'ni hao', 'message', 0)
                    else:
                        box(geometry['status'], '拼音已暂存' if composing and layout == 1
                            and not password else '', 'message', 0)
                if 'exact' in geometry: box(geometry['exact'], '全部', 'rail', 1)
                box(geometry['candidates'], '', 'preview', 1)
                if geometry.get('candidate_cells'):
                    cx,cy,cw,ch=geometry['candidates']
                    blocks.append(f'<div style="position:absolute;left:{cx+1}px;top:{cy+1}px;'
                        f'width:{max(0,cw-2)}px;height:{max(0,ch-2)}px;overflow:hidden">')
                    for rect,label in zip(geometry['candidate_cells'],
                            ['你好','你','您好','你们好','你好啊','你好世界','您','你好同学们','你们','你好朋友']):
                        box(rect,label,'action',1)
                    blocks.append('</div>')
                for r,label in zip(geometry['finish'], ['取消','完成']):
                    box(r,label,'done' if label=='完成' else 'action',1)
                if 'official' in geometry:box(geometry['official'],'官方输入法','action',1)
                if 'clipboard' in geometry:box(geometry['clipboard'],'Paste','action',1,action='paste')
                if 'candidate_expand' in geometry:box(geometry['candidate_expand'],'收起' if title.endswith('candidates-all') else '展开','action',2)
                if 'popup' in geometry:
                    box(geometry['popup'], '', 'popup', 0)
                    for key in geometry['popup_keys']:
                        box(key['rect'], key['label'], 'action', 2)
                blocks.append('</div></div></section>')
                if title == 'portrait-toggle-ON': blocks.append('</div>')
        css='''body{margin:24px;background:#eceff1;color:#202124;font:14px sans-serif;letter-spacing:0}
        h1{font-size:22px}h2{font-size:16px;margin:20px 0 8px}p{max-width:936px}
        .screen{position:relative;background:#111}.screen.before{background:#292a2d}
        .screen{overflow:hidden}.local{position:absolute;left:0;top:0;transform-origin:0 0}
        section{width:max-content}section h2{max-width:936px}
        .portrait-pair{display:flex;gap:20px}.portrait-pair h2{max-width:280px;min-height:56px}
        .key,.action,.done,.preview,.rail,.popup,.message{position:absolute;display:flex;align-items:center;justify-content:center;
          border-radius:8px;background:#303030;color:#e8eaed;box-sizing:border-box;font-size:24px}
        .action,.done{font-size:16px}.done{background:#ebebeb;color:#202124}
        .preview{align-items:flex-start;justify-content:flex-start;padding:6px;font-size:18px}
        .rail{align-items:flex-start;padding-top:12px;font-size:14px;background:#111}
        .popup{background:#484848}
        .message{font-size:14px;line-height:20px;justify-content:flex-start;border-radius:0;background:#111}
        .before .key,.before .action,.before .preview{background:#3c4043;border-radius:6px;font-size:14px}
        .before .done{background:#8ab4f8}
        svg{width:min(24px,85%);height:24px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}'''
        page=args.output/'comparison.html'
        fit='''<script>const c=document.createElement('canvas').getContext('2d');
        for(const e of document.querySelectorAll('.after .key,.after .action,.after .done')){
          if(e.querySelector('svg'))continue;
          for(const n of e.classList.contains('key')?[24,18,14]:[16,14]){
            c.font=n+'px sans-serif';e.style.fontSize=n+'px';
            if(c.measureText(e.textContent).width<=e.clientWidth-4)break;
          }
        }</script>'''
        page.write_text('<!doctype html><meta charset="utf-8"><style>'+css+'</style>'+''.join(blocks)+fit)
        chrome=shutil.which('google-chrome')
        if not chrome: raise RuntimeError('google-chrome is required for the diagnostic screenshot')
        subprocess.run([chrome,'--headless=new','--disable-gpu','--no-first-run','--no-default-browser-check',
            '--user-data-dir='+str(temp/'chrome'),'--hide-scrollbars',
            '--window-size=1000,'+str(screenshot_height),
            '--screenshot='+str((args.output/'comparison.png').resolve()),page.resolve().as_uri()],check=True,timeout=60,
            stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
    evidence['screenshot_sha256']=sha(args.output/'comparison.png')
    (args.output/'evidence.json').write_text(json.dumps(evidence,indent=2)+'\n')
    print(args.output/'comparison.png')


if __name__ == '__main__': main()
