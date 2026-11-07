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
