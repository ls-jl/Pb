// Copyright (c) 2026 ls-jl.
// SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
// See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
//
// 本文件是 Pb 项目的一部分。
// 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
// 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
//
// This file is part of Pb.
// Choose GNU AGPL version 3 only, or separate written authorization
// from the applicable rightsholder(s), limited to the rights expressly granted.
//
// 第三方材料仍适用其原有许可。
// Third-party materials remain under their respective licenses.
/*
 * Execute the production transaction with instrumented Wayland/KMS boundaries.
 */
#define _GNU_SOURCE
#include "../shared/pen-orientation-io.h"
#include <stdint.h>
#include <time.h>
#include <wayland-server-core.h>
static unsigned reads;
static int timer_ms;
static uint64_t simulated_ns;
static int test_clock(clockid_t clock,struct timespec *ts)
{
    if(!simulated_ns)return clock_gettime(clock,ts);
    ts->tv_sec=simulated_ns/1000000000;ts->tv_nsec=simulated_ns%1000000000;
    return 0;
}
#define clock_gettime test_clock
#define pen_orientation_read(...) (++reads,pen_orientation_read(__VA_ARGS__))
#define wl_event_source_timer_update(source,ms) wl_event_source_timer_update(source,timer_ms=(ms))
#include "../platform/pen-rotation.c"
#undef wl_event_source_timer_update
#undef pen_orientation_read
#undef clock_gettime
#include <assert.h>
#include <dirent.h>

static bool focus=true,contacts,blocked,configured,configuration_ready,gpu_idle=true;
static unsigned transforms,finishes,prepares,authority_checks;
static uint32_t configured_epoch;
static int configured_delta;
static double animation_progress;
static unsigned animation_steps;
int weston_log(const char *format,...) {(void)format;return 0;}
bool pen_input_rotation_allowed(struct pen_input *input) {(void)input;++authority_checks;return focus;}
bool pen_input_has_contacts(const struct pen_input *input) {(void)input;return contacts;}
void pen_input_set_rotating(struct pen_input *input,bool value) {(void)input;blocked=value;}
bool pen_input_apply_geometry(struct pen_input *input,const struct pen_orientation_geometry *g)
{(void)input;assert(blocked);return pen_orientation_geometry_valid(g);}
void weston_output_damage(struct weston_output *output) {(void)output;}
void weston_output_set_transform(struct weston_output *output,uint32_t transform)
{output->transform=transform;++transforms;}
static bool shell_idle(struct weston_compositor *c) {(void)c;return !configured;}
static bool shell_prepare(struct weston_compositor *c,uint32_t epoch,int width,int height,int degrees)
{
    (void)c;assert(width>=64 && height>=64);configured=true;configuration_ready=false;
    configured_epoch=epoch;configured_delta=degrees;animation_progress=0;++prepares;return true;
}
static bool shell_ready(struct weston_compositor *c,uint32_t epoch)
{(void)c;return configuration_ready && epoch==configured_epoch;}
static void shell_finish(struct weston_compositor *c,uint32_t epoch)
{(void)c;(void)epoch;configured=false;++finishes;}
static bool shell_animate(struct weston_compositor *c,uint32_t epoch,double progress)
{(void)c;assert(epoch==configured_epoch && progress>=animation_progress && progress<=1);
 animation_progress=progress;++animation_steps;return true;}
static const struct pen_shell_geometry_api api={shell_idle,shell_prepare,shell_ready,shell_finish,shell_animate};
const void *weston_plugin_api_get(struct weston_compositor *c,const char *name,size_t size)
{(void)c;assert(!strcmp(name,PEN_SHELL_GEOMETRY_API) && size==sizeof(api));return &api;}
static bool output_idle(void *data) {(void)data;return gpu_idle;}
static unsigned sequence;
static void dispatch(struct pen_rotation *r)
{
    struct wl_event_loop *loop=wl_display_get_event_loop(r->output->compositor->wl_display);
    assert(r->ipc_source && wl_event_loop_dispatch(loop,0)==0);
}
static void editing_lease(struct pen_rotation *r,bool open)
{
    struct pen_orientation_keyboard value={.magic=PEN_ORIENTATION_MAGIC,.version=1,
        .generation=r->state.generation,.open=open,.observed_ns=now_ns()};
    memcpy(value.session,r->state.session,32);
    assert(pen_orientation_write(r->ipc,PEN_ORIENTATION_KEYBOARD_FILE,&value,sizeof(value),false));
}
static void request(struct pen_rotation *r,unsigned action,unsigned mode)
{
    struct pen_orientation_request value={0};value.magic=PEN_ORIENTATION_MAGIC;value.version=1;
    value.generation=r->state.generation;value.sequence=++sequence;value.action=action;value.mode=mode;
    memcpy(value.session,r->state.session,32);
    assert(pen_orientation_write(r->ipc,"orientation-request.v1",&value,sizeof(value),false));
    if(r->ipc_source)dispatch(r);else tick(r);
    assert(r->state.sequence==sequence);
}
static void acknowledge_motion(struct pen_rotation *r,uint32_t epoch,unsigned duration)
{
    struct pen_orientation_ack ack={0};ack.magic=PEN_ORIENTATION_MAGIC;ack.version=PEN_ORIENTATION_ACK_VERSION;
    ack.animation_ms=duration;
    ack.generation=r->state.generation;ack.epoch=epoch;memcpy(ack.session,r->state.session,32);
    assert(pen_orientation_write(r->ipc,"orientation-ui-ready.v1",&ack,sizeof(ack),false));
    if(r->ipc_source)dispatch(r);else tick(r);
}
static void acknowledge(struct pen_rotation *r,uint32_t epoch) {acknowledge_motion(r,epoch,0);}
static void remove_directory(const char *path)
{
    DIR *dir=opendir(path);assert(dir);struct dirent *entry;
    while((entry=readdir(dir)))if(entry->d_name[0]!='.')assert(!unlinkat(dirfd(dir),entry->d_name,0));
    closedir(dir);assert(!rmdir(path));
}
static void stable_pose(struct pen_rotation *r,int peer,int x,int y)
{
    uint64_t now=now_ns();
    struct pen_orientation_sample sample={x,y,0,1,now-UINT64_C(800000000)};
    assert(send(peer,&sample,sizeof(sample),0)==sizeof(sample));sensor_ready(r->sensor_fd,WL_EVENT_READABLE,r);
    sample.observed_ns=now-UINT64_C(100000000);
    assert(send(peer,&sample,sizeof(sample),0)==sizeof(sample));sensor_ready(r->sensor_fd,WL_EVENT_READABLE,r);
}
static void ready_sensor(struct pen_rotation *r,int sockets[2])
{
    assert(r->sensor_fd==-1);
    assert(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_NONBLOCK,0,sockets));
    r->sensor_fd=sockets[0];r->sensor_attempted=true;
    sensor_status(r,PEN_SENSOR_OK);
}
int main(void)
{
    char private[]="/tmp/pen-orient-private-XXXXXX",ipc[]="/tmp/pen-orient-ipc-XXXXXX";
    assert(mkdtemp(private) && mkdtemp(ipc));
    const char* session="0123456789abcdef0123456789abcdef";
    assert(!setenv("CHROMIUM_VAR_DIR",private,1) && !setenv("XDG_RUNTIME_DIR",ipc,1));
    assert(!setenv("CHROMIUM_SESSION_ID",session,1) && !setenv("CHROMIUM_PLATFORM_GENERATION","2",1));
    assert(!setenv("CHROMIUM_RUNTIME_ROOT","/nonexistent/pen-orientation-fixture",1));
    struct pen_orientation_table table={0};table.magic=PEN_ORIENTATION_MAGIC;table.version=1;
    memcpy(table.session,session,32);
    for(unsigned i=0;i<4;++i)table.modes[i]=(struct pen_orientation_geometry){i%2?280:936,
        i%2?936:280,(270+(int)i*90)%360,(270+(int)i*90)%360,0};
    int fd=pen_orientation_directory(private);assert(fd>=0);
    assert(pen_orientation_write(fd,"orientation-table.v1",&table,sizeof(table),false));close(fd);
    struct wl_display *display=wl_display_create();assert(display);
    struct weston_compositor compositor={.wl_display=display};
    struct weston_output output={.compositor=&compositor};
    wl_list_init(&output.head_list);
    struct pen_rotation *r=pen_rotation_create(&output,NULL,output_idle,NULL);assert(r);
    editing_lease(r,false);
    assert(r->state.sensor==PEN_SENSOR_CHECKING && !r->state.automatic && r->sensor_probe);
    sensor_exited(r,3<<8);assert(r->state.sensor==PEN_SENSOR_BUSY);
    sensor_exited(r,4<<8);assert(r->state.sensor==PEN_SENSOR_CONTROL_FAILED);
    sensor_exited(r,5<<8);assert(r->state.sensor==PEN_SENSOR_READ_FAILED);
    sensor_exited(r,6<<8);assert(r->state.sensor==PEN_SENSOR_RESTORE_FAILED);
    sensor_exited(r,SIGKILL);assert(r->state.sensor==PEN_SENSOR_HELPER_FAILED);
    /* The compositor can reap the guard first: READABLE+HUP must still drain
     * its structured error instead of discarding it or requiring waitpid. */
    int samples[2];assert(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_NONBLOCK,0,samples));
    struct pen_orientation_sample packet={.valid=PEN_ORIENTATION_SAMPLE_ERROR|PEN_SENSOR_BUSY};
    assert(send(samples[1],&packet,sizeof(packet),0)==sizeof(packet));close(samples[1]);
    r->sensor_fd=samples[0];r->sensor_pid=-1;
    sensor_ready(r->sensor_fd,WL_EVENT_READABLE|WL_EVENT_HANGUP,r);
    assert(r->state.sensor==PEN_SENSOR_BUSY && r->sensor_fd==-1);
    request(r,PEN_ORIENT_AUTO,0);
    assert(!r->prefs.automatic && !r->state.automatic && r->state.reason==PEN_ORIENT_UNAVAILABLE);
    request(r,PEN_ORIENT_CALIBRATE,0);
    assert(r->state.calibration_step==PEN_CALIBRATION_NONE && r->state.reason==PEN_ORIENT_UNAVAILABLE);
    r->prefs.automatic=0;
    request(r,PEN_ORIENT_LOCK,0);
    assert(!r->state.automatic && !r->prefs.calibrated && r->state.reason==PEN_ORIENT_OK);
    request(r,PEN_ORIENT_MANUAL,1);
    assert(r->state.phase==PEN_ORIENT_PREPARING && r->state.mode==0 && blocked && !transforms);
    assert(!pen_rotation_repaint(r));
    acknowledge(r,r->state.epoch-1);assert(!transforms);
    acknowledge(r,r->state.epoch);assert(transforms==1 && prepares==1);
    assert(!pen_rotation_repaint(r));
    pen_rotation_presented(r,r->state.epoch);assert(r->state.mode==0);
    configuration_ready=true;assert(pen_rotation_repaint(r));
    assert(r->state.mode==0);pen_rotation_presented(r,r->state.epoch-1);assert(r->state.mode==0);
    pen_rotation_presented(r,r->state.epoch);
    assert(r->state.mode==1 && !blocked && !r->state.automatic && finishes==1);
    /* Same-size 180-degree turn still requires a new UI and xdg epoch. */
    uint32_t old_epoch=r->state.epoch;
    request(r,PEN_ORIENT_MANUAL,3);acknowledge(r,old_epoch);
    assert(transforms==1 && !pen_rotation_repaint(r));
    acknowledge(r,r->state.epoch);assert(transforms==2);
    configuration_ready=true;assert(pen_rotation_repaint(r));pen_rotation_presented(r,r->state.epoch);
    assert(r->state.mode==3);
    /* Timeout before applying keeps the old scanout and old input mapping. */
    request(r,PEN_ORIENT_MANUAL,0);r->started=now_ns()-PEN_ORIENTATION_DEADLINE_NS;tick(r);
    assert(r->state.phase==PEN_ORIENT_IDLE && r->state.mode==3 && !blocked && transforms==2);
    /* Timeout after preparing performs a separately acknowledged rollback. */
    request(r,PEN_ORIENT_MANUAL,0);acknowledge(r,r->state.epoch);
    assert(transforms==3);r->started=now_ns()-PEN_ORIENTATION_DEADLINE_NS;tick(r);
    assert(r->state.phase==PEN_ORIENT_ROLLBACK && blocked && r->state.mode==3);
    /* A delayed rollback ack must still restore the committed geometry. The
     * timeout must not permanently shadow every subsequent valid UI reply. */
    r->started=now_ns()-PEN_ORIENTATION_DEADLINE_NS;tick(r);
    assert(r->state.phase==PEN_ORIENT_ROLLBACK && !r->applied);
    acknowledge(r,r->state.epoch);assert(r->applied);configuration_ready=true;
    assert(pen_rotation_repaint(r));pen_rotation_presented(r,r->state.epoch);
    assert(r->state.mode==3 && r->state.phase==PEN_ORIENT_IDLE && !blocked && transforms==4);
    /* Do not repurpose an in-flight candidate when its deadline expires. */
    request(r,PEN_ORIENT_MANUAL,0);acknowledge(r,r->state.epoch);
    configuration_ready=true;assert(pen_rotation_repaint(r));gpu_idle=false;
    uint32_t in_flight=r->state.epoch;r->started=now_ns()-PEN_ORIENTATION_DEADLINE_NS;tick(r);
    assert(r->cancel_requested && r->state.epoch==in_flight && blocked);
    assert(!pen_rotation_can_present(r,in_flight) && !pen_rotation_repaint(r));
    gpu_idle=true;tick(r);assert(r->state.phase==PEN_ORIENT_ROLLBACK);
    acknowledge(r,r->state.epoch);configuration_ready=true;
    assert(pen_rotation_repaint(r));pen_rotation_presented(r,r->state.epoch);
    assert(r->state.mode==3 && !blocked);
    /* Contacts delay a manual transaction; losing focus invalidates it. */
    contacts=true;request(r,PEN_ORIENT_MANUAL,2);assert(r->state.phase==PEN_ORIENT_IDLE);
    focus=false;tick(r);assert(timer_ms==50 && !r->pending_manual && r->pending_mode<0);
    focus=true;contacts=false;tick(r);assert(r->state.phase==PEN_ORIENT_IDLE && !blocked);
    contacts=true;request(r,PEN_ORIENT_MANUAL,2);
    contacts=false;tick(r);assert(r->state.phase==PEN_ORIENT_PREPARING);
    focus=false;tick(r);assert(r->state.mode==3 && !blocked && r->state.reason==PEN_ORIENT_INTERRUPTED);
    /* An animation advances on actual presentations, not UI ticks. Its final
     * pose must be painted and presented before mode/lock/input can commit. */
    int manual_sensor[2];ready_sensor(r,manual_sensor);
    focus=true;r->prefs.automatic=1;r->state.automatic=1;
    request(r,PEN_ORIENT_MANUAL,0);
    acknowledge_motion(r,r->state.epoch,99);assert(!r->applied);
    acknowledge_motion(r,r->state.epoch,PEN_ORIENTATION_ANIMATION_MS);
    assert(r->applied && configured_delta==-90);
    configuration_ready=true;assert(pen_rotation_repaint(r));
    pen_rotation_presented(r,r->state.epoch);
    assert(animation_steps==1 && animation_progress>0 && animation_progress<1 && blocked && r->state.mode==3);
    assert(r->prefs.automatic && !r->painted);
    r->animation_started=now_ns()-PEN_ORIENTATION_ANIMATION_MS*UINT64_C(1000000);
    pen_rotation_presented(r,r->state.epoch);assert(animation_steps==1);
    assert(pen_rotation_repaint(r));pen_rotation_presented(r,r->state.epoch);
    assert(animation_progress==1 && blocked && r->state.mode==3 && !r->painted);
    assert(pen_rotation_repaint(r));pen_rotation_presented(r,r->state.epoch-1);assert(blocked);
    pen_rotation_presented(r,r->state.epoch);
    assert(r->state.phase==PEN_ORIENT_IDLE && r->state.mode==0 && !blocked && !r->prefs.automatic);
    close(manual_sensor[1]);
    /* Home during a partial pose requests an unanimated, acknowledged rollback. */
    request(r,PEN_ORIENT_MANUAL,2);acknowledge_motion(r,r->state.epoch,PEN_ORIENTATION_ANIMATION_MS);
    assert(configured_delta==-180);configuration_ready=true;
    assert(pen_rotation_repaint(r));pen_rotation_presented(r,r->state.epoch);assert(blocked);
    focus=false;tick(r);assert(r->state.phase==PEN_ORIENT_ROLLBACK && !r->animation_ms);
    focus=true;acknowledge_motion(r,r->state.epoch,PEN_ORIENTATION_ANIMATION_MS);
    assert(configured_delta==0);configuration_ready=true;
    assert(pen_rotation_repaint(r));pen_rotation_presented(r,r->state.epoch);
    assert(r->state.mode==0 && !blocked);
    /* Busy video/WebGL cannot starve at the entry gate. No new repaint is
     * submitted while the old fence/KMS owner drains; mutation waits for it. */
    gpu_idle=false;unsigned before_transforms=transforms;
    request(r,PEN_ORIENT_MANUAL,1);
    assert(r->state.phase==PEN_ORIENT_PREPARING && blocked && !pen_rotation_repaint(r));
    acknowledge(r,r->state.epoch);assert(!r->applied && transforms==before_transforms);
    gpu_idle=true;tick(r);assert(r->applied && transforms==before_transforms+1);
    configuration_ready=true;assert(pen_rotation_repaint(r));pen_rotation_presented(r,r->state.epoch);
    assert(r->state.mode==1 && !blocked);
    /* Ready/Done each arm one measured pose. An extra click cannot skip a
     * pose, Home makes it retryable, and unlocked success queues its result. */
    r->prefs.automatic=1;r->state.automatic=1;
    int gravity[2];ready_sensor(r,gravity);
    request(r,PEN_ORIENT_CALIBRATE,0);
    assert(timer_ms==50 && r->state.calibration_step==PEN_CALIBRATION_UPRIGHT);
    request(r,PEN_ORIENT_CALIBRATE_NEXT,0);
    assert(r->state.calibration_step==PEN_CALIBRATION_CAPTURE_FIRST);
    request(r,PEN_ORIENT_CALIBRATE_NEXT,0);
    assert(r->state.calibration_step==PEN_CALIBRATION_CAPTURE_FIRST);
    focus=false;tick(r);assert(r->state.calibration_step==PEN_CALIBRATION_UPRIGHT);
    close(gravity[1]);
    focus=true;
    ready_sensor(r,gravity);
    stable_pose(r,gravity[1],0,1024);
    r->sample.observed_ns-=UINT64_C(500000000);r->filter.last_ns=r->sample.observed_ns;
    request(r,PEN_ORIENT_CALIBRATE_NEXT,0);
    assert(r->state.calibration_step==PEN_CALIBRATION_CAPTURE_FIRST);
    r->calibration_deadline=now_ns()-1;tick(r);
    assert(r->state.calibration_step==PEN_CALIBRATION_UPRIGHT && !r->calibration_deadline);
    request(r,PEN_ORIENT_CALIBRATE_NEXT,0);stable_pose(r,gravity[1],0,1024);
    assert(r->state.calibration_step==PEN_CALIBRATION_TURN);
    /* No pose can leave the confirmation button spinning indefinitely. */
    request(r,PEN_ORIENT_CALIBRATE_NEXT,0);
    r->calibration_deadline=now_ns()-1;tick(r);
    assert(r->state.calibration_step==PEN_CALIBRATION_TURN && !r->calibration_deadline &&
        r->state.reason==PEN_ORIENT_INVALID_SAMPLE);
    request(r,PEN_ORIENT_CALIBRATE_NEXT,0);stable_pose(r,gravity[1],-1024,0);
    assert(r->prefs.calibrated && r->prefs.automatic && r->state.calibration_step==PEN_CALIBRATION_DONE);
    /* Upright is native mode 0, not whichever orientation the wizard used. */
    assert(r->prefs.mapping[0]==0 && r->prefs.mapping[3]==1 && r->pending_mode==1);
    tick(r);assert(r->state.phase==PEN_ORIENT_IDLE && r->state.mode==1 && r->state.automatic);
    /* All keyboard layouts and the official handoff share one temporary gate.
     * Never save a lock preference or replay a pose sampled during editing. */
    editing_lease(r,true);dispatch(r);assert(r->keyboard_open);
    stable_pose(r,gravity[1],0,1024);tick(r);
    assert(r->prefs.automatic && r->state.phase==PEN_ORIENT_IDLE && r->pending_mode<0);
    editing_lease(r,false);dispatch(r);assert(!r->keyboard_open);
    assert(r->prefs.automatic && r->state.phase==PEN_ORIENT_IDLE && r->pending_mode<0 && !r->filter.initialized);
    r->pending_mode=0;r->filter.initialized=true;
    editing_lease(r,true);editing_lease(r,false);dispatch(r);
    assert(!r->keyboard_open && !r->filter.initialized && r->pending_mode<0 && !blocked);
    stable_pose(r,gravity[1],0,1024);
    assert(r->pending_mode<0 && !r->filter.initialized); /* queued pre-close samples are not fresh poses */
    struct pen_orientation_keyboard stale={.magic=PEN_ORIENTATION_MAGIC,.version=1,
        .generation=r->state.generation,.observed_ns=now_ns()-PEN_ORIENTATION_KEYBOARD_LEASE_NS};
    memcpy(stale.session,r->state.session,32);
    assert(!pen_orientation_keyboard_valid(&stale,r->state.session,r->state.generation,now_ns()));
    stale.observed_ns=now_ns();++stale.generation;
    assert(!pen_orientation_keyboard_valid(&stale,r->state.session,r->state.generation,now_ns()));
    --stale.generation;stale.session[0]^=1;
    assert(!pen_orientation_keyboard_valid(&stale,r->state.session,r->state.generation,now_ns()));
    assert(!unlinkat(r->ipc,PEN_ORIENTATION_KEYBOARD_FILE,0));
    dispatch(r);assert(r->prefs.automatic && r->keyboard_open);
    editing_lease(r,false);dispatch(r);
    /* An automatic rotation must respect a newly opened IME even if the
     * sensor, timer or ACK runs before the directory notification. */
    r->pending_mode=0;editing_lease(r,true);tick(r);
    assert(r->keyboard_open && r->pending_mode<0 && !blocked);
    editing_lease(r,false);dispatch(r);
    r->pending_mode=0;tick(r);assert(blocked);
    editing_lease(r,true);acknowledge(r,r->state.epoch);
    assert(!blocked && r->state.reason==PEN_ORIENT_INTERRUPTED && r->prefs.automatic);
    editing_lease(r,false);dispatch(r);
    close(gravity[1]);stop_sensor(r);
    /* Calibrating in locked mode records mapping but never auto-rotates. */
    request(r,PEN_ORIENT_LOCK,0);ready_sensor(r,gravity);request(r,PEN_ORIENT_CALIBRATE,0);
    /* Stable samples acquired before Ready (including the button's contact)
     * are reused without another 600 ms wait. Still no automatic rotation. */
    contacts=true;stable_pose(r,gravity[1],0,1024);
    assert(r->state.calibration_step==PEN_CALIBRATION_UPRIGHT && r->pending_mode==-1);
    request(r,PEN_ORIENT_CALIBRATE_NEXT,0);
    assert(r->state.calibration_step==PEN_CALIBRATION_TURN && !r->calibration_deadline);
    stable_pose(r,gravity[1],1024,0);request(r,PEN_ORIENT_CALIBRATE_NEXT,0);contacts=false;
    assert(r->state.calibration_step==PEN_CALIBRATION_DONE && !r->prefs.automatic && r->pending_mode==-1);
    struct pen_web_sensor_snapshot web;
    assert(pen_orientation_read(r->ipc,"web-sensor-sample.v1",&web,sizeof(web)) && web.status==PEN_WEB_SENSOR_WAITING);
    /* Immediate locked completion releases its calibration-only sensor lease. */
    assert(r->sensor_fd==-1);close(gravity[1]);
    assert(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_NONBLOCK,0,gravity));
    r->sensor_fd=gravity[0];r->sensor_attempted=true;
    struct pen_web_sensor_request demand={0};demand.magic=PEN_WEB_SENSOR_MAGIC;demand.version=1;
    demand.generation=r->state.generation;memcpy(demand.session,r->state.session,32);demand.observed_ns=now_ns();
    assert(pen_orientation_write(r->ipc,"web-sensor-demand.v1",&demand,sizeof(demand),false));
    dispatch(r);assert(r->sensor_fd>=0 && r->web_active);
    stable_pose(r,gravity[1],1024,0);
    assert(pen_orientation_read(r->ipc,"web-sensor-sample.v1",&web,sizeof(web)) && web.status==PEN_WEB_SENSOR_OK);
    demand.observed_ns=now_ns()-PEN_WEB_SENSOR_LEASE_NS-1;
    assert(pen_orientation_write(r->ipc,"web-sensor-demand.v1",&demand,sizeof(demand),false));
    dispatch(r);assert(r->sensor_fd==-1 && !r->sensor_attempted);
    focus=false;tick(r);
    assert(pen_orientation_read(r->ipc,"web-sensor-sample.v1",&web,sizeof(web)) && web.status==PEN_WEB_SENSOR_BLOCKED);
    close(gravity[1]);ready_sensor(r,gravity);
    focus=true;request(r,PEN_ORIENT_CALIBRATE,0);focus=false;request(r,PEN_ORIENT_CALIBRATE_CANCEL,0);
    assert(r->state.calibration_step==PEN_CALIBRATION_NONE && !r->prefs.automatic);
    close(gravity[1]);
    pen_rotation_destroy(r);
    /* A saved direction lock still probes once, without enabling automatic
     * mode. A positive sample enables the control; a stalled probe is bounded. */
    focus=true;r=pen_rotation_create(&output,NULL,output_idle,NULL);assert(r);
    assert(r->sensor_probe && !r->state.automatic && r->state.sensor==PEN_SENSOR_CHECKING);
    assert(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_NONBLOCK,0,gravity));
    r->sensor_fd=gravity[0];r->sensor_attempted=true;
    stable_pose(r,gravity[1],0,1024);
    assert(pen_orientation_sensor_available(&r->state) && !r->state.automatic && !r->sensor_probe);
    tick(r);assert(r->sensor_fd==-1);close(gravity[1]);
    ready_sensor(r,gravity);request(r,PEN_ORIENT_AUTO,0);
    assert(r->state.automatic && r->prefs.automatic);
    sensor_status(r,PEN_SENSOR_READ_FAILED);tick(r);
    assert(!r->state.automatic && !r->prefs.automatic && r->sensor_fd==-1);close(gravity[1]);
    ready_sensor(r,gravity);r->sensor_probe=true;
    r->sensor_probe_started=now_ns()-PEN_ORIENTATION_DEADLINE_NS;
    tick(r);assert(r->state.sensor==PEN_SENSOR_READ_FAILED && !r->sensor_probe && r->sensor_fd==-1);
    close(gravity[1]);
    /* Returning from a competing application rechecks capability once, but
     * never re-enables automatic mode without another user request. */
    focus=false;tick(r);focus=true;
    assert(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_NONBLOCK,0,gravity));r->sensor_fd=gravity[0];
    tick(r);assert(r->sensor_probe && r->state.sensor==PEN_SENSOR_CHECKING && !r->state.automatic);
    stable_pose(r,gravity[1],0,1024);tick(r);
    assert(!r->sensor_probe && pen_orientation_sensor_available(&r->state) && !r->state.automatic);
    close(gravity[1]);
    /* A quiet 3 s session, with real atomic publications and three timer
     * rescans. Count attempted file reads, including missing records. */
    simulated_ns=now_ns();
    editing_lease(r,false);dispatch(r);
    r->rescan_ns=0;reads=authority_checks=0;
    for(unsigned i=0;i<20;++i) {
        assert(timer_ms==150);simulated_ns+=timer_ms*UINT64_C(1000000);
        editing_lease(r,false);dispatch(r);
        tick(r);assert(!r->keyboard_open);
    }
    assert(reads<=30 && authority_checks<=21);
    printf("rotation idle 3s: %u IPC reads (previous 180), %u authority checks (previous 60)\n",
           reads,authority_checks);
    reads=0;
    for(unsigned i=0;i<10;++i)editing_lease(r,false);
    dispatch(r);assert(reads==1); /* burst coalesced */
    simulated_ns+=PEN_ORIENTATION_KEYBOARD_LEASE_NS;
    tick(r);assert(r->keyboard_open);
    editing_lease(r,false);dispatch(r);assert(!r->keyboard_open);
    ready_sensor(r,gravity);
    demand.observed_ns=now_ns();
    assert(pen_orientation_write(r->ipc,"web-sensor-demand.v1",&demand,sizeof(demand),false));
    dispatch(r);assert(r->web_active && timer_ms==50);
    simulated_ns+=PEN_WEB_SENSOR_LEASE_NS+1;
    tick(r);assert(!r->web_active && r->sensor_fd==-1);close(gravity[1]);
    /* Stable automatic mode retains the original sample and authority
     * checks. Count the extra fresh keyboard reads on the sensor path. */
    editing_lease(r,false);dispatch(r);
    ready_sensor(r,gravity);request(r,PEN_ORIENT_AUTO,0);
    assert(r->prefs.calibrated);
    const int poses[4][2]={{0,1024},{1024,0},{0,-1024},{-1024,0}};
    unsigned pose=0;
    while(pose<4 && r->prefs.mapping[pose]!=(int)r->state.mode)++pose;
    assert(pose<4);
    r->rescan_ns=0;reads=authority_checks=0;
    for(unsigned i=1;i<=60;++i) {
        assert(timer_ms==50);simulated_ns+=timer_ms*UINT64_C(1000000);
        if(i%3==0){editing_lease(r,false);dispatch(r);}
        if(i%4==0) {
            struct pen_orientation_sample sample={poses[pose][0],poses[pose][1],0,1,now_ns()};
            assert(send(gravity[1],&sample,sizeof(sample),0)==sizeof(sample));
            sensor_ready(r->sensor_fd,WL_EVENT_READABLE,r);
        }
        tick(r);assert(!blocked && r->state.automatic && !r->keyboard_open);
    }
    assert(reads<=50 && authority_checks==90 && r->filter.initialized);
    printf("rotation automatic 3s: %u IPC reads (previous 195), %u authority checks (unchanged)\n",
           reads,authority_checks);
    request(r,PEN_ORIENT_LOCK,0);close(gravity[1]);
    ready_sensor(r,gravity);
    demand.observed_ns=now_ns();
    assert(pen_orientation_write(r->ipc,"web-sensor-demand.v1",&demand,sizeof(demand),false));
    dispatch(r);assert(r->web_active);
    focus=false;tick(r);assert(!r->web_active && r->sensor_fd<0);close(gravity[1]);
    assert(!unlinkat(r->ipc,"web-sensor-demand.v1",0));
    focus=true;tick(r);assert(!r->web_active && !r->sensor_attempted);
    dispatch(r);
    /* Loss of the watch must rescan immediately, then poll even if there
     * are no more fd callbacks. Never trust cached keyboard state here. */
    int wd=inotify_add_watch(r->watch,ipc,IN_MASK_ADD|IN_MOVED_TO);
    assert(wd>=0 && !inotify_rm_watch(r->watch,wd));
    editing_lease(r,false);dispatch(r);
    assert(!r->ipc_source && r->watch<0 && !r->keyboard_open && timer_ms==50);
    editing_lease(r,true);tick(r);assert(r->keyboard_open);
    request(r,PEN_ORIENT_MANUAL,2);assert(blocked);
    acknowledge(r,r->state.epoch);assert(r->applied);
    configuration_ready=true;assert(pen_rotation_repaint(r));pen_rotation_presented(r,r->state.epoch);
    assert(!blocked && r->state.mode==2);
    pen_rotation_destroy(r);wl_display_destroy(display);
    remove_directory(private);remove_directory(ipc);
    return 0;
}
