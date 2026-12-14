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
"""Execute the production policy with explicit DOM/style and command boundaries.

Real layout, focus, native keyboard and rendering require the browser fixture;
these sanitizer checks do not substitute for that device acceptance.
"""
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class InvisibleImeScrollTests(unittest.TestCase):
    def test_production_hidden_editor_policy(self):
        patch = (ROOT/'patches/0650-preserve-invisible-ime-proxy-scroll.patch').read_text()
        name = 'third_party/blink/renderer/core/editing/pen_invisible_editable_scroll.h'
        section = patch.split('diff --git a/'+name+' b/'+name+'\n', 1)[1].split('\ndiff --git ', 1)[0]
        header = '\n'.join(line[1:] for line in section.splitlines()
                           if line.startswith('+') and not line.startswith('+++'))
        header = '\n'.join(line for line in header.splitlines() if not line.startswith('#include'))
        program = r'''
#include <cassert>
#include <string>
namespace base {
struct CommandLine {
  bool enabled = false;
  static CommandLine* ForCurrentProcess() { static CommandLine c; return &c; }
  bool HasSwitch(const char* name) const {
    assert(std::string(name) == "pen-invisible-ime-no-scroll"); return enabled;
  }
};
}
namespace blink {
struct Style { float opacity = 1; float Opacity() const { return opacity; } };
struct Node { virtual ~Node() = default; Node* flattened_parent = nullptr; };
struct Element : Node {
  bool text = false, editable = false;
  Style* style = nullptr;
  const Style* GetComputedStyle() const { return style; }
};
bool IsTextControl(const Element& e) { return e.text; }
bool IsEditable(const Element& e) { return e.editable; }
template<class T> T* DynamicTo(Node& n) { return dynamic_cast<T*>(&n); }
struct FlatTreeTraversal {
  struct Range {
    struct Iterator {
      Node* p;
      Node& operator*() const { return *p; }
      Iterator& operator++() { p = p->flattened_parent; return *this; }
      bool operator!=(const Iterator& b) const { return p != b.p; }
    };
    Node* first;
    Iterator begin() { return {first}; } Iterator end() { return {nullptr}; }
  };
  static Range InclusiveAncestorsOf(const Element& e) { return {const_cast<Element*>(&e)}; }
};
}
''' + header + r'''
int main() {
  using namespace blink;
  Style clear{0}, visible{1}, translucent{0.01f};
  Element root, proxy, editor;
  root.style = &visible; proxy.style = &clear; proxy.flattened_parent = &root;
  editor.text = true; editor.style = &visible; editor.flattened_parent = &proxy;
  assert(!PenSkipInvisibleEditableAutoScroll(editor));
  base::CommandLine::ForCurrentProcess()->enabled = true;
  assert(PenSkipInvisibleEditableAutoScroll(editor));
  proxy.style = &translucent; assert(!PenSkipInvisibleEditableAutoScroll(editor));
  proxy.style = &visible; editor.style = &clear; assert(PenSkipInvisibleEditableAutoScroll(editor));
  editor.text = false; assert(!PenSkipInvisibleEditableAutoScroll(editor));
  editor.editable = true; assert(PenSkipInvisibleEditableAutoScroll(editor));
  editor.style = nullptr; proxy.style = &clear; assert(PenSkipInvisibleEditableAutoScroll(editor));
  proxy.style = nullptr; assert(!PenSkipInvisibleEditableAutoScroll(editor));
  root.style = &clear; assert(PenSkipInvisibleEditableAutoScroll(editor));
}
'''
        self.compile_and_run(program)

    def test_renderer_policy_is_scoped_and_has_rollback(self):
        source = (ROOT/'embedder/pen_browser_client.cc').read_text()
        start = source.index('  const auto* browser = base::CommandLine::ForCurrentProcess();',
                             source.index('void BrowserClient::AppendExtraCommandLineSwitches('))
        end = source.index('\n  }', start) + len('\n  }')
        program = r'''
#include <cassert>
#include <map>
#include <string>
namespace base {
struct CommandLine {
  std::map<std::string, std::string> values;
  bool HasSwitch(const std::string& k) const { return values.count(k); }
  std::string GetSwitchValueASCII(const std::string& k) const {
    auto it=values.find(k); return it==values.end()?"":it->second;
  }
  void AppendSwitch(const std::string& k) { values[k]=""; }
  static CommandLine* ForCurrentProcess() { static CommandLine c; return &c; }
};
}
void configure(base::CommandLine* command) {
''' + source[start:end] + r'''
}
int main() {
  auto* b=base::CommandLine::ForCurrentProcess();
  for(bool runtime:{false,true}) for(const char* backend:{"","local","system"})
    for(bool rollback:{false,true}) for(const char* type:{"renderer","gpu-process","utility"}) {
      b->values.clear(); if(runtime)b->values["pen-runtime"]="";
      b->values["pen-keyboard-backend"]=backend;
      if(rollback)b->values["pen-allow-invisible-focus-scroll"]="";
      base::CommandLine child;child.values["type"]=type;configure(&child);
      assert(child.HasSwitch("pen-invisible-ime-no-scroll") ==
        (runtime && std::string(backend)!="system" && !rollback && std::string(type)=="renderer"));
    }
}
'''
        self.compile_and_run(program)

    def compile_and_run(self, program):
        with tempfile.TemporaryDirectory(prefix='pen-invisible-ime-') as directory:
            binary = Path(directory)/'test'
            subprocess.run(['c++', '-std=c++20', '-Wall', '-Wextra', '-Werror',
                            '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                            '-x', 'c++', '-', '-o', str(binary)], input=program,
                           text=True, check=True, timeout=30)
            subprocess.run([str(binary)], check=True, timeout=10)


if __name__ == '__main__':
    unittest.main()
