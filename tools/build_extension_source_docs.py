#!/usr/bin/env python3
"""Render the source-v1 Markdown subset as a self-contained static document."""
from pathlib import Path
import html
import re

ROOT = Path(__file__).resolve().parents[1] / "docs/extension-source"


def inline(value):
    parts = re.split(r"(`[^`]+`)", value)
    return "".join("<code>" + html.escape(part[1:-1]) + "</code>" if part.startswith("`") else html.escape(part)
                   for part in parts)


def render():
    blocks = []; paragraph = []; code = []; fenced = False; listing = None
    def flush():
        if paragraph:
            blocks.append("<p>" + inline(" ".join(paragraph)) + "</p>")
            paragraph.clear()
    for line in (ROOT / "source-format-v1.md").read_text().splitlines():
        if line.startswith("```"):
            flush()
            if listing: blocks.append("</" + listing + ">"); listing = None
            if fenced: blocks.append("<pre><code>" + html.escape("\n".join(code)) + "</code></pre>"); code.clear()
            fenced = not fenced
            continue
        if fenced: code.append(line); continue
        if not line:
            flush()
            if listing: blocks.append("</" + listing + ">"); listing = None
            continue
        match = re.match(r"^(#{1,2}) (.+)$", line)
        if match:
            flush(); tag = "h" + str(len(match[1])); blocks.append(f"<{tag}>" + inline(match[2]) + f"</{tag}>"); continue
        item = re.match(r"^(?:- |[0-9]+\. )(.+)$", line)
        if item:
            flush(); kind = "ul" if line.startswith("-") else "ol"
            if listing != kind:
                if listing: blocks.append("</" + listing + ">")
                listing = kind; blocks.append("<" + listing + ">")
            blocks.append("<li>" + inline(item[1]) + "</li>")
        elif listing and line.startswith("  "):
            blocks[-1] = blocks[-1][:-5] + " " + inline(line.strip()) + "</li>"
        else: paragraph.append(line.strip())
    flush()
    if listing: blocks.append("</" + listing + ">")
    return """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Pb 扩展源规范 v1</title><style>
body{margin:0;background:#f5f6f8;color:#202124;font:16px/1.7 system-ui,sans-serif}
main{max-width:800px;margin:0 auto;padding:28px 20px 56px}h1{font-size:28px}h2{font-size:21px;margin-top:32px}
pre{overflow:auto;background:#fff;border:1px solid #d5d8de;border-radius:6px;padding:16px;font-size:14px;line-height:1.5}
p,li{overflow-wrap:anywhere}code{font-family:ui-monospace,monospace}li{margin-bottom:10px}a{color:#1455b7}
@media(prefers-color-scheme:dark){body{background:#202124;color:#e8eaed}pre{background:#292a2d;border-color:#5f6368}a{color:#8ab4f8}}
</style><main>""" + "\n".join(blocks) + "</main></html>\n"


if __name__ == "__main__":
    target = ROOT / "source-format-v1.html"
    target.write_text(render(), encoding="utf-8")
    print(target)
