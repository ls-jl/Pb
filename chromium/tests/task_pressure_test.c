// Pb-specific modifications only: Copyright (c) 2026 ls-jl.
// 仅限 Pb 测试场景、预期结果及断言，不含提取方法和接口模拟。
// Only Pb scenarios, expected results and assertions; excludes extracted methods and interface mocks.
// 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权，仅限明确授予的范围。
// 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
// Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
// Separate written authorization is limited to expressly granted rights.
// Framework templates, third-party material and test inputs retain their own terms.
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#define main pressure_cli_main
#include "../../tools/diagnostics/pen_task_pressure.c"
#undef main
#include <assert.h>

int main(void) {
  char text[4096];
  struct counts c;
  uint64_t v, a, b;
  assert(!number("-1", &v) && !number("+1", &v) && !number("", &v));
  assert(!number("18446744073709551616", &v));
  assert(number("18446744073709551615", &v) && v == UINT64_MAX);
  snprintf(text, sizeof(text), "42 (worker ) with spaces) S 0 0 0 0 0 0 123 999 7 888 12 3 0 0 0 0 0 0 900 0 0\n");
  assert(parse_stat(text, 42, &c));
  assert(c.state == 'S' && c.minor == 123 && c.major == 7 && c.ticks == 15 && c.birth == 900);
  strcpy(text, "43 (bad) S 0 0 0");
  assert(!parse_stat(text, 42, &c));
  strcpy(text, "42 (bad) SS 0 0 0");
  assert(!parse_stat(text, 42, &c));
  strcpy(text, "42 (bad) S 0 0 0 0 0 0 -1 0 0 0 0 0 0 0 0 0 0 0 1");
  assert(!parse_stat(text, 42, &c));
  strcpy(text, "42 (bad) S 0 0 0 0 0 0 0 0 0 0 18446744073709551615 1 0 0 0 0 0 0 1");
  assert(!parse_stat(text, 42, &c));
  assert(labelled("Other: 2 kB\nMemAvailable: 192000 kB\n", "MemAvailable:", &v) && v == 192000);
  assert(labelled("pswpin 17\npswpout 5\n", "pswpin", &v) && v == 17);
  assert(!labelled("pswpin_bad 9\n", "pswpin", &v));
  assert(!labelled("pswpin -1\n", "pswpin", &v));
  assert(!labelled("pswpin 1x\n", "pswpin", &v));
  assert(psi_totals("some avg10=0.0 avg60=0.0 avg300=0.0 total=12\nfull avg10=0.0 avg60=0.0 avg300=0.0 total=5\n", &a, &b));
  assert(a == 12 && b == 5);
  assert(!psi_totals("some avg10=0.0 total=12\n", &a, &b));
  assert(!psi_totals("some total=-1\nfull total=0\n", &a, &b));
  assert(!psi_totals("some total=12bad\nfull total=0\n", &a, &b));
  puts("task-pressure parser tests passed");
  return 0;
}
