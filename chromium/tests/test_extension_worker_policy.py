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
"""Execute native worker-policy hooks with explicit URL/base-client boundaries.

This checks scheme selection, not URL parsing, network enforcement or live
ServiceWorker policy propagation. Device trials remain necessary.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from test_guest_extension_retirement import extract_method

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / 'chromium/embedder/pen_browser_client_extensions.cc'


class WorkerPolicyTest(unittest.TestCase):
    def test_production_hooks_preserve_web_policy(self):
        source = SOURCE.read_text()
        methods = '\n'.join(extract_method(source, signature) for signature in (
            'network::mojom::IPAddressSpace BrowserClient::DetermineAddressSpaceFromURL(',
            'bool BrowserClient::ShouldServiceWorkerInheritPolicyContainerFromCreator('))
        code = r'''
#include <cassert>
#include <string>
namespace network::mojom { enum class IPAddressSpace { kUnknown, kLoopback }; }
namespace extensions { constexpr char kExtensionScheme[] = "chrome-extension"; }
// URL normalization/parsing is an explicit boundary, not a replacement GURL.
struct GURL {
  std::string scheme;
  bool SchemeIs(const char* value) const { return scheme == value; }
  bool SchemeIsLocal() const { return scheme == "file"; }
};
namespace content {
class ContentBrowserClient {
 public:
  int base_calls = 0;
  network::mojom::IPAddressSpace DetermineAddressSpaceFromURL(const GURL&) {
    ++base_calls; return network::mojom::IPAddressSpace::kUnknown;
  }
};
}
namespace pen {
class BrowserClient : public content::ContentBrowserClient {
 public:
  network::mojom::IPAddressSpace DetermineAddressSpaceFromURL(const GURL&);
  bool ShouldServiceWorkerInheritPolicyContainerFromCreator(const GURL&);
};
METHODS
}
int main() {
  pen::BrowserClient client;
  using Space = network::mojom::IPAddressSpace;
  const GURL extension{"chrome-extension"};
  assert(client.DetermineAddressSpaceFromURL(extension) == Space::kLoopback);
  assert(client.base_calls == 0);
  assert(client.ShouldServiceWorkerInheritPolicyContainerFromCreator(extension));
  for (const auto* scheme : {"http", "https", "data", "about", "blob", "invalid"}) {
    GURL url{scheme};
    assert(client.DetermineAddressSpaceFromURL(url) == Space::kUnknown);
    assert(!client.ShouldServiceWorkerInheritPolicyContainerFromCreator(url));
  }
  assert(client.base_calls == 6);
  assert(client.ShouldServiceWorkerInheritPolicyContainerFromCreator(GURL{"file"}));
}
'''.replace('METHODS', methods)
        with tempfile.TemporaryDirectory(prefix='extension-worker-policy-') as scratch:
            unit = Path(scratch) / 'test.cc'
            binary = Path(scratch) / 'test'
            unit.write_text(code)
            subprocess.run(['c++', '-std=c++20', '-O1', '-g', '-Wall', '-Wextra',
                            '-Werror', '-fsanitize=address,undefined', '-fno-pie',
                            '-no-pie', str(unit), '-o', str(binary)],
                           check=True, timeout=30)
            subprocess.run([str(binary)], check=True, timeout=10, env=dict(os.environ,
                ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))


if __name__ == '__main__':
    unittest.main()
