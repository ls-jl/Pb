"""Execute the final output boundary against clients of different versions."""
from pathlib import Path
import subprocess,tempfile
from test_mpp_video_encoder_rates import method
root=Path(__file__).resolve().parents[2]
actual=method((root/'chromium/platform/pen-rotation.c').read_text(),
              'static void flush_output_geometry(')
fixture=r'''
#include <assert.h>
#include <stddef.h>
struct wl_resource {int version,done;struct wl_resource *next;};
struct resources {struct wl_resource *first;};
struct weston_head {struct resources resource_list;struct weston_head *next;};
struct heads {struct weston_head *first;};
struct weston_output {struct heads head_list;};
#define WL_OUTPUT_DONE_SINCE_VERSION 2
#define wl_list_for_each(item,list,member) for(item=(list)->first;item;item=item->next)
#define wl_resource_for_each(item,list) for(item=(list)->first;item;item=item->next)
static int wl_resource_get_version(struct wl_resource *r) {return r->version;}
static void wl_output_send_done(struct wl_resource *r) {++r->done;}
#include "metrics.inc"
int main(void) {
    struct wl_resource old={1,0,NULL},second={2,0,&old},newer={4,0,&second};
    struct weston_head head={.resource_list={&newer}};
    struct weston_output output={.head_list={&head}};
    flush_output_geometry(&output);
    assert(old.done==0 && second.done==1 && newer.done==1);
    return 0;
}
'''
with tempfile.TemporaryDirectory(prefix='pen-output-metrics-') as temporary:
    p=Path(temporary);(p/'metrics.inc').write_text(actual);(p/'test.c').write_text(fixture)
    subprocess.run(['cc','-std=c11','-Wall','-Wextra','-Werror','-O1','-g',
        '-fsanitize=address,undefined','-fno-pie','-no-pie','-I'+str(p),str(p/'test.c'),'-o',str(p/'test')],check=True)
    subprocess.run([str(p/'test')],check=True)
print('orientation metrics: versioned output completion boundary passed')
