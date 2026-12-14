# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Render HTML diagnostics from existing C++ geometry and production palette.

NOT a Views or device capture. Fonts, labels, selection and state placement are
illustrative; dark native hover/press/disabled/focus feedback is not simulated.
Only host fixture compilation and a temporary Chrome profile are used.
"""
import argparse
import hashlib
import html
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from test_local_keyboard_theme import PROJECT, compiler, print_result, run_probe, source_hashes

DEFAULT_OUTPUT = Path("/srv/Pb-build/Pb/acceptance/keyboard-light-theme-20261101")
GEOMETRY = PROJECT / "chromium/tests/local_keyboard_geometry_dump.cc"
SOURCES = [PROJECT / "chromium/embedder" / name for name in (
    "pen_local_keyboard_theme.h", "pen_local_keyboard_layout.h",
    "pen_local_keyboard_surface.h", "pen_local_keyboard_view.cc")]
SOURCES += [GEOMETRY, Path(__file__).resolve(),
            PROJECT / "chromium/tests/local_keyboard_theme_test.cc",
            PROJECT / "chromium/tests/test_local_keyboard_theme.py"]


def color_style(colors):
    return f"background:{colors['background']};color:{colors['foreground']};border-color:{colors['outline']}"


def panel(name, theme, geometry):
    palette, keys = theme["palette"], theme["keys"]
    variables = ";".join(f"--{key.replace('_', '-')}:{value}" for key, value in palette.items())
    blocks = [f'<section class="theme" style="{variables}" data-theme="{name}">',
              f'<h2>{name.title()} / 936 x 280 / HTML diagnostic, NOT Views or device</h2>',
              '<p><strong>Native feedback not modeled</strong> / dark base colors only.</p>' if name == "dark" else '',
              '<p>Same C++ geometry; sample composition, preview selection and key states. '
              'Fonts and text/icon substitutes are illustrative.</p>',
              '<div class="screen" style="width:936px;height:280px">']
    annotations = []

    def box(rect, content, group="normal", state="normal", kind="control", inset=1):
        x, y, width, height = rect
        if width <= 0 or height <= 0:
            return
        dx, dy = min(inset, width // 2), min(inset, height // 2)
        colors = keys[group][state]
        styling = color_style(colors)
        if kind == "message":
            styling = "background:var(--canvas);color:var(--foreground);border-color:var(--canvas)"
        elif kind == "preview":
            styling = "background:var(--surface);color:var(--foreground);border-color:var(--outline)"
        elif kind == "candidate":
            background = palette["canvas"] if name == "light" else palette["surface"]
            styling = (f"background:{background};color:var(--foreground);border-color:var(--outline);"
                       "border-bottom-color:var(--divider)")
        blocks.append(f'<div class="box {kind}" data-rect="{x},{y},{width},{height}" '
                      f'data-group="{group}" data-state="{state}" '
                      f'style="left:{x+dx}px;top:{y+dy}px;width:{width-2*dx}px;'
                      f'height:{height-2*dy}px;{styling}">{content}</div>')

    for key in geometry["keys"]:
        action = key["action"]
        state = {"text:q": "hover", "text:w": "press", "text:e": "focus"}.get(action, "normal")
        group = "selected" if action == "shift" else "normal"
        label = {"language": "Lang", "backspace": "Del", "enter": "Enter", "shift": "Shift"}.get(
            action, key["label"])
        box(key["rect"], html.escape(label), group, state, "key", 2)
        if state != "normal" or group != "normal":
            annotations.append(dict(action=action, group=group, state=state, rect=key["rect"]))
    box(geometry["preedit"], "ni hao", kind="message", inset=0)
    box(geometry["preview"], 'Preview: <span class="selection">&#20320;&#22909;</span> / selected text',
        kind="preview")
    box(geometry["candidates"], "&#20320;&#22909; / &#20320;&#21495; / candidate " +
        ("hover" if name == "light" else "base"),
        kind="candidate", state="hover" if name == "light" else "normal")
    box(geometry["exact"], "All", kind="preview")
    for rect, label, group in zip(geometry["finish"], ("Cancel", "Done"), ("normal", "primary")):
        box(rect, label, group=group)
    box(geometry["official"], "Official IME")
    box(geometry["clipboard"], "Paste")
    box(geometry["candidate_expand"], "All", inset=2)
    blocks += ['</div>', '<p>Key samples: Q hover, W press, E focus, Shift selected. '
               'In dark these are exported legacy base colors only, not native feedback.</p>',
               '<h3>Production Palette</h3><div class="palette">']
    for token, value in palette.items():
        blocks.append(f'<div><i style="background:{value}"></i>{html.escape(token)} '
                      f'<code>{value}</code></div>')
    blocks += ['</div>', '<h3>Exported Key States</h3>',
               '<p><strong>Native feedback not modeled</strong> / all dark state swatches '
               'show only legacy C++ base colors.</p>' if name == "dark" else '',
               '<p>Columns: normal, selected, primary, selected + primary. Rows: normal, hover, '
               'press, disabled, focus. Dark rows do NOT simulate platform ink drops.</p>',
               '<div class="swatches">']
    for state in ("normal", "hover", "press", "disabled", "focus"):
        for group in ("normal", "selected", "primary", "selected_primary"):
            c = keys[group][state]
            blocks.append(f'<div class="swatch"><div class="sample" style="{color_style(c)}">'
                          f'Aa / {html.escape(state)}</div><div class="caption">{html.escape(group)}'
                          f'<br><code>{c["foreground"]} / {c["background"]}</code></div></div>')
    blocks += ['</div><p class="selection-example">Preview selection: '
               '<span class="selection">selected text / &#20320;&#22909;</span></p></section>']
    return "".join(blocks), annotations


CSS = """
*{box-sizing:border-box;letter-spacing:0}body{margin:24px;font:14px sans-serif;
background:var(--canvas);color:var(--foreground)}h1{font-size:22px;margin:0 0 10px}
h2{font-size:17px;margin:0 0 8px}h3{font-size:15px;margin:16px 0 8px}
p{line-height:1.5;max-width:936px;margin:8px 0 12px}.theme{width:936px;padding:16px 0;
background:var(--canvas);color:var(--foreground)}.screen{position:relative;overflow:hidden;
background:var(--canvas)}.box{position:absolute;display:flex;align-items:center;justify-content:center;
border:1px solid;border-radius:8px;font-size:16px;white-space:nowrap;overflow:hidden}
.key{font-size:24px}.preview,.candidate{justify-content:flex-start;padding:4px;gap:4px;border-radius:8px;
font-size:16px}.message{justify-content:flex-start;padding:0 4px;border-radius:0;font-size:14px;line-height:20px;border:0}
.candidate{border-radius:0}
.selection{background:var(--selection-background);color:var(--selection-foreground);padding:2px 3px}
.palette{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;font-size:12px}
.palette>div{display:flex;gap:6px;align-items:center;white-space:nowrap}.palette i{display:block;
width:16px;height:16px;border:1px solid var(--outline)}code{font-size:12px}
.swatches{display:grid;grid-template-columns:repeat(4,1fr);gap:12px 16px}
.sample{height:38px;display:flex;align-items:center;justify-content:center;border:1px solid;
border-radius:8px;font-size:16px}.caption{font-size:12px;line-height:1.4;padding-top:4px}
.selection-example{margin-bottom:0}#result{font-weight:bold}
"""

QA = """
<pre id="diagnostic-qa" hidden></pre><script>
function audit(){
const issues=[];
for(const element of document.querySelectorAll('.box')){
  for(const size of (element.classList.contains('key')?[24,18,14]:[16,14,12])){
    if(element.classList.contains('message'))break;
    element.style.fontSize=size+'px';
    if(element.scrollWidth<=element.clientWidth && element.scrollHeight<=element.clientHeight)break;
  }
  if(element.scrollWidth>element.clientWidth || element.scrollHeight>element.clientHeight)
    issues.push('text overflow: '+element.textContent);
  const a=element.getBoundingClientRect(), b=element.parentElement.getBoundingClientRect();
  if(a.left<b.left || a.top<b.top || a.right>b.right || a.bottom>b.bottom)
    issues.push('out of screen: '+element.textContent);
}
for(const screen of document.querySelectorAll('.screen')){
  const children=[...screen.children];
  for(let i=0;i<children.length;i++)for(let j=i+1;j<children.length;j++){
    const a=children[i].getBoundingClientRect(),b=children[j].getBoundingClientRect();
    if(Math.min(a.right,b.right)>Math.max(a.left,b.left) &&
       Math.min(a.bottom,b.bottom)>Math.max(a.top,b.top))issues.push('overlapping geometry');
  }
}
if(document.documentElement.scrollWidth>innerWidth)issues.push('page horizontal overflow');
document.getElementById('diagnostic-qa').textContent=JSON.stringify({issues,
  viewport_width:innerWidth,document_width:document.documentElement.scrollWidth,
  content_height:document.documentElement.scrollHeight,
  screen_rects:[...document.querySelectorAll('.screen')].map(e=>{
    const r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height];})});
}
// Headless startup can settle its viewport after the first inline script.
addEventListener('load',()=>document.fonts.ready.then(()=>setTimeout(audit,200)));
</script>
"""


def page(sections, report):
    p = report["themes"]["light"]["palette"]
    variables = ";".join(f"--{key.replace('_', '-')}:{value}" for key, value in p.items())
    failures = [c for c in report["checks"] if not c["passed"]]
    result = f"ASan/UBSan: {len(report['checks'])} checks; {len(failures)} failures."
    for c in failures:
        result += f" FAIL {c['name']}: {c.get('ratio', 0):.6f} / {c.get('minimum', 0)}."
    return ('<!doctype html><html lang="en"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Keyboard theme HTML diagnostic</title><style>' + CSS + '</style>'
            f'<body style="{variables}"><h1>Keyboard Theme / HTML Diagnostic</h1>'
            '<p>NOT Chromium Views, NOT a device screenshot, NOT engine acceptance. '
            'Production C++ palette + existing C++ geometry; no PenChat dependency. '
            'Dark native feedback remains a platform validation task.</p>'
            '<p id="result">' + html.escape(result) + '</p>' + "".join(sections) + QA + '</body></html>')


def capture(chrome, directory, page_path, name, temporary):
    command = [chrome, "--headless=new", "--disable-gpu", "--no-first-run",
               "--no-default-browser-check", "--disable-background-networking",
               "--user-data-dir=" + str(temporary / (name + "-profile")), "--hide-scrollbars",
               "--allow-file-access-from-files", "--virtual-time-budget=1000"]
    dom = subprocess.run([*command, "--window-size=1000,900", "--dump-dom", page_path.as_uri()],
                         check=True, capture_output=True, text=True, timeout=60).stdout
    match = re.search(r'<pre id="diagnostic-qa" hidden="">(.*?)</pre>', dom, re.S)
    if not match:
        raise RuntimeError("Chrome did not execute diagnostic layout checks")
    qa = json.loads(html.unescape(match.group(1)))
    if qa["issues"]:
        raise RuntimeError(f"HTML diagnostic QA failed: {qa['issues']}")
    screenshot = directory / (name + ".png")
    subprocess.run([*command, f"--window-size=1000,{qa['content_height']+100}",
                    "--screenshot=" + str(screenshot), page_path.as_uri()],
                   check=True, capture_output=True, timeout=60)
    if screenshot.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
        raise RuntimeError("Chrome did not produce a PNG")
    return qa


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT,
                        help="New directory only; never overwrites prior evidence")
    parser.add_argument("--browser", help="Host Chrome executable (default: google-chrome/chromium)")
    args = parser.parse_args()
    chrome = args.browser or shutil.which("google-chrome") or shutil.which("chromium")
    if not chrome:
        raise RuntimeError("A host Chrome/Chromium is required; this script does not install one")
    directory = args.output.resolve()
    directory.mkdir(parents=True, exist_ok=False)
    before = source_hashes(SOURCES)
    evidence = dict(scope=__doc__, source_sha256=before,
                    browser_version=subprocess.check_output([chrome, "--version"], text=True).strip(),
                    layout_arguments=[936, 280, 0, 0, 1, 0, 0, 0, 0, 10],
                    outputs={}, qa={})
    with tempfile.TemporaryDirectory(prefix="keyboard-theme-render-") as temporary:
        temp = Path(temporary)
        report = run_probe(temp)
        (directory / "theme-report.json").write_text(json.dumps(report, indent=2) + "\n")
        binary = temp / "geometry-dump"
        command = [*compiler(), "-std=c++17", "-O2", "-Wall", "-Wextra", "-Werror",
                   "-DPEN_REFERENCE_LAYOUT", "-I" + str(PROJECT / "chromium/embedder"),
                   str(GEOMETRY), "-o", str(binary)]
        subprocess.run(command, check=True, timeout=60)
        evidence["geometry_compile_command"] = command
        geometry = json.loads(subprocess.check_output(
            [str(binary), *map(str, evidence["layout_arguments"])], text=True, timeout=30))
        if geometry["physical_size"] != [936, 280] or geometry["logical_size"] != [936, 280]:
            raise RuntimeError("Unexpected C++ reference geometry")
        (directory / "geometry.json").write_text(json.dumps(geometry, indent=2) + "\n")
        sections = []
        for name, theme in report["themes"].items():
            section, annotations = panel(name, theme, geometry)
            sections.append(section)
            evidence.setdefault("illustrative_state_placement", {})[name] = annotations
            path = directory / (name + ".html")
            path.write_text(page([section], report), encoding="utf-8")
            evidence["qa"][name] = capture(chrome, directory, path, name, temp)
        path = directory / "comparison.html"
        path.write_text(page(sections, report), encoding="utf-8")
        evidence["qa"]["comparison"] = capture(chrome, directory, path, "comparison", temp)
    if before != source_hashes(SOURCES):
        raise RuntimeError("Sources changed during capture; evidence is not coherent, rerun in a new directory")
    evidence["test_exit_code"] = report["exit_code"]
    evidence["failures"] = [c for c in report["checks"] if not c["passed"]]
    evidence["outputs"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                           for p in sorted(directory.iterdir()) if p.is_file()}
    (directory / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print_result(report)
    print(directory / "comparison.png")
    return report["exit_code"]


if __name__ == "__main__":
    raise SystemExit(main())
