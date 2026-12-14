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
"""Verify the actual pinned Weston discard code and its generated protocol ABI."""
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'platform'))
from feedback_inputs import HEADER, prepare, verify

SDK = Path(os.environ.get('CHROMIUM_SDK_ROOT', '/srv/Pb-build/sdk'))
SOURCE = Path(os.environ.get('WESTON_SOURCE', '/srv/Pb-build/glibc231/weston/source'))


class FeedbackInputs(unittest.TestCase):
    def test_real_discard_and_stale_input_rejection(self):
        with tempfile.TemporaryDirectory(prefix='pb-feedback-') as name:
            output = Path(name)
            source = output / 'compositor.c'
            shutil.copy2(SOURCE / 'libweston/compositor.c', source)
            scanner = SDK / 'host/packages/usr/bin/wayland-scanner'
            xml = SDK / 'debian12-arm64/usr/share/wayland-protocols/stable/presentation-time/presentation-time.xml'
            self.assertEqual(prepare(output, source, scanner, xml), verify(output))
            test = output / 'test.c'
            test.write_text(r'''
#include <assert.h>
#include <stdlib.h>
#define WL_HIDE_DEPRECATED 1
#include <wayland-server-core.h>
#include "pen-weston-feedback.h"
struct wl_resource {struct weston_presentation_feedback *feedback;};
static unsigned sent, destroyed;
void wl_list_init(struct wl_list *list){list->next=list->prev=list;}
void wl_list_insert(struct wl_list *list,struct wl_list *item)
{item->next=list->next;item->prev=list;list->next->prev=item;list->next=item;}
void wl_list_remove(struct wl_list *item){item->prev->next=item->next;item->next->prev=item->prev;}
int wl_list_empty(const struct wl_list *list){return list->next==list;}
void wl_resource_post_event(struct wl_resource *r,uint32_t op,...)
{assert(r&&op==WP_PRESENTATION_FEEDBACK_DISCARDED);++sent;}
void wl_resource_destroy(struct wl_resource *r)
{++destroyed;wl_list_remove(&r->feedback->link);free(r->feedback);free(r);}
int main(void){
 struct wl_list list;wl_list_init(&list);
 for(unsigned i=0;i<3;++i){
  struct weston_presentation_feedback *f=calloc(1,sizeof(*f));assert(f);
  f->resource=calloc(1,sizeof(*f->resource));assert(f->resource);
  f->resource->feedback=f;wl_list_insert(&list,&f->link);
 }
 weston_presentation_feedback_discard_list(&list);
 assert(wl_list_empty(&list)&&sent==3&&destroyed==3);
 weston_presentation_feedback_discard_list(&list);assert(sent==3);
 return 0;
}
''')
            binary = output / 'test'
            subprocess.run(['cc', '-std=c11', '-Wall', '-Wextra', '-Werror', '-O1', '-g',
                            '-fsanitize=address,undefined', '-fno-pie', '-no-pie',
                            '-I' + str(output), '-idirafter', str(SDK / 'debian12-arm64/usr/include'),
                            str(test), '-o', str(binary)], check=True)
            subprocess.run([binary], check=True, timeout=10, env=dict(os.environ,
                           ASAN_OPTIONS='halt_on_error=1:detect_leaks=1', UBSAN_OPTIONS='halt_on_error=1'))
            header = output / HEADER
            saved = header.read_bytes()
            header.write_bytes(saved + b'\n')
            with self.assertRaises(AssertionError): verify(output)
            header.write_bytes(saved)
            source.write_bytes(source.read_bytes() + b'\n')
            with self.assertRaises(AssertionError): verify(output)
            with self.assertRaises(AssertionError): prepare(output, source, scanner, xml)


if __name__ == '__main__':
    unittest.main()
