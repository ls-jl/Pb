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
 * AGPL section 7, Covered Pb Code only: LICENSES/Pb-Mali-Linking-Exception-1.0.txt
 * Live geometry transactions never disable the output or its KMS plane.
 */
#define _GNU_SOURCE
#include "pen-rotation.h"
#include "pen-rotation-plugin.h"
#include "pen-rotation-animation.h"
#include "pen-input.h"
#include "../shared/pen-orientation.h"
#include "../shared/pen-orientation-io.h"
#include "../shared/pen-orientation-sensor-protocol.h"
#include "../shared/pen-web-sensor.h"
#include <libweston/libweston.h>
#include <libweston/plugin-registry.h>
#include "backend.h"
#include <errno.h>
#include <signal.h>
#include <spawn.h>
#include <stdlib.h>
#include <sys/inotify.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <time.h>

enum ipc_change {
    KEYBOARD_CHANGED=1, REQUEST_CHANGED=2, ACK_CHANGED=4, WEB_CHANGED=8,
    ALL_CHANGED=KEYBOARD_CHANGED|REQUEST_CHANGED|ACK_CHANGED|WEB_CHANGED
};
struct pen_rotation {
    struct weston_output *output;
    struct pen_input *input;
    const struct pen_shell_geometry_api *shell;
    struct pen_orientation_table table;
    struct pen_orientation_state state,published;
    struct pen_orientation_preferences prefs;
    struct pen_orientation_filter filter;
    struct wl_event_source *timer,*sensor_source,*ipc_source;
    int directory,ipc,sensor_fd,sensor_control,watch;
    uint64_t rescan_ns;
    struct pen_orientation_keyboard keyboard;
    struct pen_web_sensor_request demand;
    pid_t sensor_pid;
    bool (*idle)(void *);
    void *data;
    uint64_t started;
    uint64_t calibration_deadline;
    uint64_t sensor_probe_started;
    uint64_t keyboard_released_ns;
    uint64_t animation_started;
    unsigned animation_ms;
    bool animation_final;
    bool applied,painted,sensor_attempted,lock_after_present,sensor_probe;
    bool pending_manual;
    bool cancel_requested,web_active,was_active,keyboard_open;
    unsigned cancel_reason;
    int calibration_first,pending_mode,rejected_mode;
    unsigned calibration_mode;
    struct pen_orientation_sample sample;
    struct pen_web_sensor_snapshot web_published;
};
static uint64_t now_ns(void)
{
    struct timespec now;
    return clock_gettime(CLOCK_MONOTONIC,&now)?0:(uint64_t)now.tv_sec*1000000000u+now.tv_nsec;
}
static void publish(struct pen_rotation *r)
{
    r->state.automatic=r->prefs.automatic && pen_orientation_sensor_available(&r->state);
    if(memcmp(&r->state,&r->published,sizeof(r->state)) &&
       pen_orientation_write(r->ipc,"orientation-state.v1",&r->state,sizeof(r->state),false))
        r->published=r->state;
}
static bool save(struct pen_rotation *r)
{
    if(pen_orientation_write(r->directory,"orientation-preferences.v1",&r->prefs,sizeof(r->prefs),true))return true;
    r->state.reason=PEN_ORIENT_STORAGE;return false;
}
static void sensor_status(struct pen_rotation *r,unsigned status)
{
    if(r->state.sensor!=status)weston_log("Pen orientation sensor: status=%u\n",status);
    r->state.sensor=status;r->sensor_probe=false;r->sensor_probe_started=0;
    if(status==PEN_SENSOR_OK)return;
    if(r->prefs.automatic){r->prefs.automatic=0;r->prefs.locked_mode=r->state.mode;save(r);}
    if(!r->pending_manual)r->pending_mode=-1;
    if(pen_orientation_calibrating(r->state.calibration_step))r->state.calibration_step=PEN_CALIBRATION_NONE;
    r->calibration_deadline=0;
}
static void sensor_exited(struct pen_rotation *r,int status)
{
    if(WIFEXITED(status) && WEXITSTATUS(status)==0)return;
    int code=WIFEXITED(status)?WEXITSTATUS(status):-1;
    unsigned sensor=pen_orientation_sensor_for_exit(code);
    sensor_status(r,sensor);
}
static void stop_sensor(struct pen_rotation *r)
{
    if(r->sensor_source){wl_event_source_remove(r->sensor_source);r->sensor_source=NULL;}
    if(r->sensor_control>=0){close(r->sensor_control);r->sensor_control=-1;}
    if(r->sensor_fd>=0){close(r->sensor_fd);r->sensor_fd=-1;}
    pen_orientation_filter_reset(&r->filter);
    if(r->sensor_pid>0) {
        int status;
        pid_t done=waitpid(r->sensor_pid,&status,WNOHANG);
        if(done==r->sensor_pid){sensor_exited(r,status);r->sensor_pid=-1;}
        else if(done<0 && errno==ECHILD)r->sensor_pid=-1;
    }
}
static bool interactive(struct pen_rotation *r)
{ return pen_input_rotation_allowed(r->input); }
static struct pen_orientation_keyboard read_keyboard(struct pen_rotation *r)
{
    struct pen_orientation_keyboard value={0};
    if(!pen_orientation_read(r->ipc,PEN_ORIENTATION_KEYBOARD_FILE,&value,sizeof(value)))
        value.observed_ns=0;
    return value;
}
static bool keyboard_blocks(struct pen_rotation *r,const struct pen_orientation_keyboard *value,uint64_t now)
{
    return !pen_orientation_keyboard_valid(value,r->state.session,r->state.generation,now) || value->open;
}
static bool update_keyboard(struct pen_rotation *r,bool refresh,bool interrupted)
{
    /* A burst may hide an open/close pair. A renewal after a gap also
     * cannot validate poses collected during the missing lease. */
    if(refresh) {
        if(r->keyboard.observed_ns && keyboard_blocks(r,&r->keyboard,now_ns()))interrupted=true;
        r->keyboard=read_keyboard(r);
    }
    uint64_t now=now_ns();
    bool open=keyboard_blocks(r,&r->keyboard,now);
    if(open==r->keyboard_open && (!interrupted || open ||
       pen_orientation_calibrating(r->state.calibration_step)))return false;
    r->keyboard_open=open;
    if(!open)r->keyboard_released_ns=now;
    pen_orientation_filter_reset(&r->filter);
    if(!r->pending_manual)r->pending_mode=-1;
    return true;
}
static void publish_web_sensor(struct pen_rotation *r,bool active)
{
    struct pen_web_sensor_snapshot value={0};
    value.magic=PEN_WEB_SENSOR_MAGIC;value.version=1;value.generation=r->state.generation;
    memcpy(value.session,r->state.session,32);
    value.status=!active || pen_orientation_calibrating(r->state.calibration_step)?PEN_WEB_SENSOR_BLOCKED:
        !r->web_active?PEN_WEB_SENSOR_WAITING:
        r->state.sensor==PEN_SENSOR_CHECKING?PEN_WEB_SENSOR_WAITING:
        r->state.sensor!=PEN_SENSOR_OK?PEN_WEB_SENSOR_UNAVAILABLE:
        !r->prefs.calibrated?PEN_WEB_SENSOR_UNCALIBRATED:
        !r->sample.valid?PEN_WEB_SENSOR_WAITING:PEN_WEB_SENSOR_OK;
    if(value.status==PEN_WEB_SENSOR_OK) {
        if(pen_web_sensor_screen_mapping(&r->prefs,&r->table,value.mapping))value.sample=r->sample;
        else {value.status=PEN_WEB_SENSOR_UNAVAILABLE;memset(value.mapping,0,sizeof(value.mapping));}
    }
    if(memcmp(&value,&r->web_published,sizeof(value)) &&
       pen_orientation_write(r->ipc,"web-sensor-sample.v1",&value,sizeof(value),false))r->web_published=value;
}
static void flush_output_geometry(struct weston_output *output)
{
    struct weston_head *head;
    struct wl_resource *resource;
    /* Weston 10 sends wl_output.done before xdg-output v2 logical_size.
     * Finish the complete batch as well: clients using wl_output.done as
     * their atomic metrics boundary must not retain the previous size. */
    wl_list_for_each(head,&output->head_list,output_link)
        wl_resource_for_each(resource,&head->resource_list)
            if(wl_resource_get_version(resource)>=WL_OUTPUT_DONE_SINCE_VERSION)
                wl_output_send_done(resource);
}
static void capture_calibration_pose(struct pen_rotation *r,int q)
{
    if(q<0 || q>3)return;
    if(r->state.calibration_step==PEN_CALIBRATION_CAPTURE_FIRST) {
        r->calibration_first=q;r->state.calibration_step=PEN_CALIBRATION_TURN;
    } else if(r->state.calibration_step==PEN_CALIBRATION_CAPTURE_SECOND) {
        struct pen_orientation_preferences previous=r->prefs;
        r->state.calibration_step=PEN_CALIBRATION_TURN;
        if(pen_orientation_calibrate(&r->prefs,r->calibration_first,q,r->calibration_mode)) {
            if(save(r)) {
                r->state.calibration_step=PEN_CALIBRATION_DONE;r->state.reason=PEN_ORIENT_OK;
                if(r->prefs.automatic)r->pending_mode=r->prefs.mapping[q];
            } else r->prefs=previous;
        } else r->state.reason=PEN_ORIENT_INVALID_SAMPLE;
    } else return;
    r->calibration_deadline=0;
    pen_orientation_filter_reset(&r->filter);
}
static int sensor_ready(int fd,uint32_t mask,void *data)
{
    struct pen_rotation *r=data;
    bool ended=(mask&WL_EVENT_ERROR)!=0,reported=false;
    struct pen_orientation_sample sample;
    for(unsigned i=0;i<8;++i) {
        ssize_t bytes=recv(fd,&sample,sizeof(sample),MSG_DONTWAIT|MSG_TRUNC);
        if(bytes<0 && errno==EINTR)break;
        if(bytes<0 && errno==EAGAIN){ended=ended || (mask&WL_EVENT_HANGUP)!=0;break;}
        if(bytes!=(ssize_t)sizeof(sample)){ended=true;break;}
        unsigned error=pen_orientation_sample_error(&sample);
        if(error){
            sensor_status(r,error);reported=ended=true;break;
        }
        if(sample.valid!=1){ended=true;break;}
        r->sample=sample;
        sensor_status(r,PEN_SENSOR_OK);
        const bool calibrating=pen_orientation_calibrating(r->state.calibration_step);
        /* Sensor and directory fds may be ready in either order. */
        bool allowed=interactive(r);
        if(allowed && !calibrating) {
            allowed=!pen_input_has_contacts(r->input) && !r->keyboard_open &&
                sample.observed_ns>=r->keyboard_released_ns;
            if(allowed) {
                struct pen_orientation_keyboard value=read_keyboard(r);
                allowed=!keyboard_blocks(r,&value,now_ns());
            }
        }
        if(!allowed) {
            pen_orientation_filter_reset(&r->filter);
            if(!r->pending_manual)r->pending_mode=-1;
            continue;
        }
        int q=pen_orientation_filter_update(&r->filter,&sample,now_ns());
        if(q<0)continue;
        if(r->state.calibration_step==PEN_CALIBRATION_CAPTURE_FIRST ||
           r->state.calibration_step==PEN_CALIBRATION_CAPTURE_SECOND) {
            capture_calibration_pose(r,pen_orientation_filter_stable(&r->filter,&sample,now_ns()));
        } else if(r->prefs.automatic && r->prefs.calibrated && !pen_orientation_calibrating(r->state.calibration_step) &&
                  r->state.phase==PEN_ORIENT_IDLE && !r->pending_manual) {
            int mode=r->prefs.mapping[q];
            if(mode!=r->rejected_mode){r->rejected_mode=-1;r->pending_mode=mode;}
        }
    }
    if(ended){if(!reported)sensor_status(r,PEN_SENSOR_HELPER_FAILED);stop_sensor(r);}
    bool active=interactive(r);
    if(r->web_active)r->web_active=active && pen_web_sensor_request_valid(&r->demand,&r->state,now_ns());
    publish_web_sensor(r,active);publish(r);return 0;
}
static void start_sensor(struct pen_rotation *r)
{
    if(r->sensor_attempted || r->sensor_fd>=0 || r->sensor_pid>0)return;
    r->sensor_attempted=true;
    if(r->sensor_probe)r->sensor_probe_started=now_ns();
    const char *root=getenv("CHROMIUM_RUNTIME_ROOT");
    char helper[4096];
    int n=root?snprintf(helper,sizeof(helper),"%s/pen-orientation-sensor",root):-1;
    if(access("/sys/kernel/gsensor/axis_data",R_OK)){sensor_status(r,PEN_SENSOR_UNAVAILABLE);return;}
    if(n<1 || n>=(int)sizeof(helper) || access(helper,X_OK)){sensor_status(r,PEN_SENSOR_HELPER_FAILED);return;}
    int control[2],samples[2];
    if(pipe2(control,O_CLOEXEC)) {sensor_status(r,PEN_SENSOR_HELPER_FAILED);return;}
    if(socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_NONBLOCK|SOCK_CLOEXEC,0,samples)) {
        close(control[0]);close(control[1]);sensor_status(r,PEN_SENSOR_HELPER_FAILED);return;
    }
    posix_spawn_file_actions_t actions;posix_spawn_file_actions_init(&actions);
    posix_spawn_file_actions_adddup2(&actions,control[0],STDIN_FILENO);
    posix_spawn_file_actions_adddup2(&actions,samples[1],STDOUT_FILENO);
    posix_spawn_file_actions_addclose(&actions,control[1]);
    posix_spawn_file_actions_addclose(&actions,samples[0]);
    posix_spawn_file_actions_addclose(&actions,control[0]);
    posix_spawn_file_actions_addclose(&actions,samples[1]);
    char *args[]={helper,NULL};
    /* Do not load Mali into the sensor guard or inherit GPU search paths. */
    char path[]="PATH=/usr/bin:/bin";char *environment[]={path,NULL};
    posix_spawnattr_t attributes;posix_spawnattr_init(&attributes);
    posix_spawnattr_setpgroup(&attributes,0);
    posix_spawnattr_setflags(&attributes,POSIX_SPAWN_SETPGROUP);
    pid_t pid=-1;int rc=posix_spawn(&pid,helper,&actions,&attributes,args,environment);
    posix_spawnattr_destroy(&attributes);
    posix_spawn_file_actions_destroy(&actions);close(control[0]);close(samples[1]);
    if(rc){close(control[1]);close(samples[0]);sensor_status(r,PEN_SENSOR_HELPER_FAILED);return;}
    r->sensor_pid=pid;r->sensor_control=control[1];r->sensor_fd=samples[0];
    r->sensor_source=wl_event_loop_add_fd(wl_display_get_event_loop(r->output->compositor->wl_display),
        r->sensor_fd,WL_EVENT_READABLE,sensor_ready,r);
    if(!r->sensor_source){sensor_status(r,PEN_SENSOR_HELPER_FAILED);stop_sensor(r);}
}
static void finish(struct pen_rotation *r,bool success)
{
    r->shell->finish(r->output->compositor,r->state.epoch);
    if(success && r->state.phase==PEN_ORIENT_PREPARING) {
        r->state.mode=r->state.target;
        if(r->lock_after_present){r->prefs.automatic=0;r->prefs.locked_mode=r->state.mode;}
        const char *modes[]={"native","rotate90","rotate180","rotate270"};
        if(!pen_orientation_write(r->directory,"display-mode",modes[r->state.mode],strlen(modes[r->state.mode]),true))
            r->state.reason=PEN_ORIENT_STORAGE;
        save(r);
    }
    r->state.phase=PEN_ORIENT_IDLE;r->state.target=r->state.mode;
    r->state.geometry=r->table.modes[r->state.mode];r->state.automatic=r->prefs.automatic;
    r->applied=r->painted=r->lock_after_present=false;
    r->animation_started=0;r->animation_ms=0;r->animation_final=false;
    r->cancel_requested=false;
    pen_input_set_rotating(r->input,false);
    pen_orientation_filter_reset(&r->filter);
    weston_log("Pen orientation: epoch=%u mode=%u phase=idle reason=%u\n",
        r->state.epoch,r->state.mode,r->state.reason);
    publish(r);
}
static void rollback(struct pen_rotation *r,unsigned reason,uint64_t now)
{
    if(reason==PEN_ORIENT_TIMEOUT || reason==PEN_ORIENT_INVALID_GEOMETRY)r->rejected_mode=(int)r->state.target;
    if(!r->idle(r->data)) {
        /* A fence or KMS submission owns its storage until completion. Stop
         * new submissions now; drain it before changing this epoch. */
        r->cancel_requested=true;r->cancel_reason=reason;r->state.reason=reason;publish(r);return;
    }
    r->cancel_requested=false;
    if(!r->pending_manual || reason!=PEN_ORIENT_INTERRUPTED){r->pending_mode=-1;r->pending_manual=false;}
    r->state.reason=reason;
    if(!r->applied){finish(r,false);return;}
    if(r->state.epoch==UINT32_MAX)return;
    r->state.phase=PEN_ORIENT_ROLLBACK;r->state.target=r->state.mode;
    r->state.geometry=r->table.modes[r->state.mode];++r->state.epoch;
    weston_log("Pen orientation: epoch=%u mode=%u phase=rollback reason=%u\n",
        r->state.epoch,r->state.mode,reason);
    /* End the previous resize barrier before publishing the rollback epoch. */
    r->shell->finish(r->output->compositor,r->state.epoch-1);
    r->applied=r->painted=false;r->started=now;
    r->animation_started=0;r->animation_ms=0;r->animation_final=false;publish(r);
}
static void handle_request(struct pen_rotation *r)
{
    struct pen_orientation_request request;
    if(!pen_orientation_read(r->ipc,"orientation-request.v1",&request,sizeof(request)) ||
       !pen_orientation_request_valid(&request,&r->state))return;
    r->state.sequence=request.sequence;
    if(!interactive(r) && request.action!=PEN_ORIENT_CALIBRATE_CANCEL){r->state.reason=PEN_ORIENT_INTERRUPTED;publish(r);return;}
    r->sensor_attempted=false;
    switch(request.action) {
    case PEN_ORIENT_MANUAL:
        r->rejected_mode=-1;
        if(r->state.phase==PEN_ORIENT_PREPARING)rollback(r,PEN_ORIENT_INTERRUPTED,now_ns());
        r->pending_mode=(int)request.mode;r->pending_manual=true;
        r->state.calibration_step=PEN_CALIBRATION_NONE;
        break;
    case PEN_ORIENT_LOCK:
        r->pending_mode=-1;r->pending_manual=false;r->prefs.automatic=0;r->prefs.locked_mode=r->state.mode;
        if(r->state.phase==PEN_ORIENT_PREPARING)rollback(r,PEN_ORIENT_INTERRUPTED,now_ns());
        r->state.calibration_step=PEN_CALIBRATION_NONE;
        if(save(r))r->state.reason=PEN_ORIENT_OK;
        break;
    case PEN_ORIENT_AUTO:
        if(!pen_orientation_sensor_available(&r->state)){r->state.reason=PEN_ORIENT_UNAVAILABLE;break;}
        r->rejected_mode=-1;
        r->pending_mode=-1;r->pending_manual=false;r->prefs.automatic=1;r->lock_after_present=false;
        r->state.reason=r->prefs.calibrated?PEN_ORIENT_OK:PEN_ORIENT_CALIBRATION_REQUIRED;save(r);break;
    case PEN_ORIENT_CALIBRATE:
        if(!pen_orientation_sensor_available(&r->state)){r->state.reason=PEN_ORIENT_UNAVAILABLE;break;}
        if(r->state.phase!=PEN_ORIENT_IDLE){r->state.reason=PEN_ORIENT_BUSY;break;}
        r->state.calibration_step=PEN_CALIBRATION_UPRIGHT;r->pending_mode=-1;
        r->pending_manual=false;r->calibration_first=-1;r->calibration_mode=0;
        r->calibration_deadline=0;pen_orientation_filter_reset(&r->filter);
        r->state.reason=PEN_ORIENT_OK;break;
    case PEN_ORIENT_CALIBRATE_NEXT:
        if(r->state.calibration_step==PEN_CALIBRATION_UPRIGHT || r->state.calibration_step==PEN_CALIBRATION_TURN){
            r->state.calibration_step=r->state.calibration_step==PEN_CALIBRATION_UPRIGHT?
                PEN_CALIBRATION_CAPTURE_FIRST:PEN_CALIBRATION_CAPTURE_SECOND;
            /* Ready must not discard the pose measured while holding the pen.
             * A stale/unstable pose instead gets a bounded fresh capture. */
            r->state.reason=PEN_ORIENT_OK;
            r->calibration_deadline=now_ns()+PEN_ORIENTATION_DEADLINE_NS;
            capture_calibration_pose(r,pen_orientation_filter_stable(&r->filter,&r->sample,now_ns()));
        }
        break;
    case PEN_ORIENT_CALIBRATE_CANCEL:
        if(pen_orientation_calibrating(r->state.calibration_step)) {
            r->state.calibration_step=PEN_CALIBRATION_NONE;
            pen_orientation_filter_reset(&r->filter);
            r->state.reason=r->prefs.calibrated?PEN_ORIENT_OK:PEN_ORIENT_CALIBRATION_REQUIRED;
        }
        break;
    }
    if(r->state.calibration_step!=PEN_CALIBRATION_CAPTURE_FIRST &&
       r->state.calibration_step!=PEN_CALIBRATION_CAPTURE_SECOND)r->calibration_deadline=0;
    r->state.automatic=r->prefs.automatic;publish(r);
}
static int advance(struct pen_rotation *r,unsigned changes)
{
    uint64_t now=now_ns();
    if(!r->ipc_source || !now || now>=r->rescan_ns) {
        changes=ALL_CHANGED;
        r->rescan_ns=now+UINT64_C(1000000000);
    }
    /* Notifications are hints. Revalidate the lease even without a change,
     * and read it afresh before an automatic preparation or geometry change. */
    bool auto_turn=r->pending_mode>=0 && (unsigned)r->pending_mode!=r->state.mode && !r->pending_manual;
    update_keyboard(r,(changes&KEYBOARD_CHANGED) || auto_turn ||
       (r->state.phase==PEN_ORIENT_PREPARING && !r->lock_after_present),false);
    if(r->sensor_pid>0) {
        int status;pid_t done=waitpid(r->sensor_pid,&status,WNOHANG);
        if(done==r->sensor_pid){sensor_exited(r,status);r->sensor_pid=-1;}
        else if(done<0 && errno==ECHILD)r->sensor_pid=-1;
    }
    if(!r->shell)r->shell=weston_plugin_api_get(r->output->compositor,PEN_SHELL_GEOMETRY_API,sizeof(*r->shell));
    bool active=interactive(r);
    /* Focus can return before a pending demand removal is dispatched. */
    if(((changes&WEB_CHANGED) || (active && !r->was_active)) &&
       !pen_orientation_read(r->ipc,"web-sensor-demand.v1",&r->demand,sizeof(r->demand)))
        r->demand.observed_ns=0;
    now=now_ns();
    const bool editing=r->keyboard_open;
    if(active && !r->was_active && !r->sensor_probe && !pen_orientation_sensor_available(&r->state)) {
        r->sensor_probe=true;r->sensor_attempted=false;r->state.sensor=PEN_SENSOR_CHECKING;
    }
    r->was_active=active;
    if(changes&REQUEST_CHANGED)handle_request(r);
    r->web_active=active && pen_web_sensor_request_valid(&r->demand,&r->state,now);
    if(active && (r->sensor_probe || r->prefs.automatic || pen_orientation_calibrating(r->state.calibration_step) || r->web_active))start_sensor(r);
    else {
        stop_sensor(r);r->sample.valid=0;r->sensor_attempted=false;r->sensor_probe_started=0;
        if(!active){
            /* A request can now arrive before its initiating contact lifts.
             * Never replay that deferred turn in a different focus grant. */
            if(r->pending_mode>=0) {
                r->pending_mode=-1;r->pending_manual=false;
                r->state.reason=PEN_ORIENT_INTERRUPTED;
            }
            if(r->state.calibration_step==PEN_CALIBRATION_CAPTURE_FIRST)r->state.calibration_step=PEN_CALIBRATION_UPRIGHT;
            if(r->state.calibration_step==PEN_CALIBRATION_CAPTURE_SECOND)r->state.calibration_step=PEN_CALIBRATION_TURN;
            r->calibration_deadline=0;
        }
    }
    if(r->sensor_probe && r->sensor_probe_started && now>=r->sensor_probe_started &&
       now-r->sensor_probe_started>=PEN_ORIENTATION_DEADLINE_NS) {
        sensor_status(r,PEN_SENSOR_READ_FAILED);stop_sensor(r);
    }
    if(r->calibration_deadline && now>=r->calibration_deadline) {
        if(r->state.calibration_step==PEN_CALIBRATION_CAPTURE_FIRST)r->state.calibration_step=PEN_CALIBRATION_UPRIGHT;
        if(r->state.calibration_step==PEN_CALIBRATION_CAPTURE_SECOND)r->state.calibration_step=PEN_CALIBRATION_TURN;
        r->calibration_deadline=0;r->state.reason=PEN_ORIENT_INVALID_SAMPLE;
        pen_orientation_filter_reset(&r->filter);
    }
    publish_web_sensor(r,active);
    if(r->state.phase!=PEN_ORIENT_IDLE) {
        /* A rollback keeps the last scanout while restoring its geometry.
         * Record a late recovery, but still consume this epoch's valid ack;
         * otherwise the deadline permanently blocks restoration. */
        if(r->state.phase==PEN_ORIENT_ROLLBACK && now>=r->started && now-r->started>=PEN_ORIENTATION_DEADLINE_NS)
            r->state.reason=PEN_ORIENT_TIMEOUT;
        if(r->cancel_requested) {
            if(r->idle(r->data))rollback(r,r->cancel_reason,now);
        } else if((!active || (editing && !r->lock_after_present)) && r->state.phase==PEN_ORIENT_PREPARING)
            rollback(r,PEN_ORIENT_INTERRUPTED,now);
        else if(!r->prefs.automatic && !r->lock_after_present && r->state.phase==PEN_ORIENT_PREPARING)
            rollback(r,PEN_ORIENT_UNAVAILABLE,now);
        else if(r->state.phase==PEN_ORIENT_PREPARING && now && now-r->started>=PEN_ORIENTATION_DEADLINE_NS) {
            weston_log("Pen local: event=weston stage=40 count=%u requested=%u observed=%u input=%u ready=%u presented=%u released=%u allowed=%u references=%u total_us=%llu\n",
                r->state.epoch,r->state.target,r->state.mode,r->applied,
                r->shell && r->shell->ready(r->output->compositor,r->state.epoch),r->painted,
                r->idle(r->data),r->shell && r->shell->idle(r->output->compositor),r->animation_ms,
                (unsigned long long)(r->animation_started?(now-r->animation_started)/1000:0));
            rollback(r,PEN_ORIENT_TIMEOUT,now);
        }
        else if(!r->applied && r->shell && r->idle(r->data)) {
            struct pen_orientation_ack ack;
            bool accepted=pen_orientation_read(r->ipc,"orientation-ui-ready.v1",&ack,sizeof(ack)) &&
                ack.magic==PEN_ORIENTATION_MAGIC && ack.version==PEN_ORIENTATION_ACK_VERSION &&
                (ack.animation_ms==0 || ack.animation_ms==PEN_ORIENTATION_ANIMATION_MS) && ack.generation==r->state.generation &&
                ack.epoch==r->state.epoch && !memcmp(ack.session,r->state.session,32);
            if(accepted && r->shell->idle(r->output->compositor)) {
                const unsigned transforms[]={WL_OUTPUT_TRANSFORM_NORMAL,WL_OUTPUT_TRANSFORM_270,
                    WL_OUTPUT_TRANSFORM_180,WL_OUTPUT_TRANSFORM_90};
                const struct pen_orientation_geometry *g=&r->state.geometry;
                int delta=r->state.phase==PEN_ORIENT_PREPARING && ack.animation_ms?
                    pen_rotation_delta(r->table.modes[r->state.mode].rotation,g->rotation):0;
                r->animation_ms=delta?ack.animation_ms:0;
                if(!pen_input_apply_geometry(r->input,g))rollback(r,PEN_ORIENT_INVALID_GEOMETRY,now);
                else {
                    r->applied=true;
                    weston_output_set_transform(r->output,transforms[g->rotation/90]);
                    flush_output_geometry(r->output);
                    if(r->shell->prepare(r->output->compositor,r->state.epoch,g->width,g->height,delta)) {
                        weston_output_damage(r->output);
                    } else rollback(r,PEN_ORIENT_INVALID_GEOMETRY,now);
                }
            }
        }
    } else if(r->pending_mode>=0 && r->shell && r->shell->idle(r->output->compositor) &&
              active && (r->pending_manual || !editing) && !pen_input_has_contacts(r->input)) {
        /* Accept first, then drain. Waiting for an idle gap before freezing
         * new submissions can starve indefinitely on video/WebGL pages. The
         * PREPARING branch still waits for every fence/KMS owner to drain. */
        unsigned target=(unsigned)r->pending_mode;r->pending_mode=-1;
        r->lock_after_present=r->pending_manual;r->pending_manual=false;
        if(target==r->state.mode) {
            if(r->lock_after_present){r->prefs.automatic=0;r->prefs.locked_mode=target;save(r);}
            r->lock_after_present=false;r->state.automatic=r->prefs.automatic;r->state.reason=PEN_ORIENT_OK;publish(r);
        } else if(pen_orientation_begin(&r->state,target,now)) {
            r->state.geometry=r->table.modes[target];r->started=now;
            weston_log("Pen orientation: epoch=%u mode=%u target=%u phase=prepare\n",
                r->state.epoch,r->state.mode,target);
            pen_input_set_rotating(r->input,true);publish(r);
        }
    }
    publish(r);
    bool fast=!r->ipc_source || !active || r->state.phase!=PEN_ORIENT_IDLE || r->pending_mode>=0 ||
        r->sensor_probe || r->sensor_pid>0 || r->sensor_fd>=0 || r->prefs.automatic ||
        r->web_active || pen_orientation_calibrating(r->state.calibration_step);
    wl_event_source_timer_update(r->timer,fast?50:150);return 0;
}
static int tick(void *data) {return advance(data,0);}
static void stop_watch(struct pen_rotation *r)
{
    if(r->ipc_source){wl_event_source_remove(r->ipc_source);r->ipc_source=NULL;}
    if(r->watch>=0){close(r->watch);r->watch=-1;}
}
static int ipc_ready(int fd,uint32_t mask,void *data)
{
    struct pen_rotation *r=data;
    if(mask&(WL_EVENT_ERROR|WL_EVENT_HANGUP))goto lost;
    /* Bound work per dispatch. Level triggering will deliver any remainder.
     * Ignore staging files and our own state/sample publications. */
    unsigned changes=0,leases=0;
    char bytes[4096];
    ssize_t size=read(fd,bytes,sizeof(bytes));
    if(size<0 && (errno==EAGAIN || errno==EINTR))return 0;
    if(size<=0)goto lost;
    for(size_t at=0;at<(size_t)size;) {
        struct inotify_event event;
        if((size_t)size-at<sizeof(event))goto lost;
        memcpy(&event,bytes+at,sizeof(event));at+=sizeof(event);
        if(event.len>(size_t)size-at ||
           (event.mask&(IN_IGNORED|IN_UNMOUNT|IN_MOVE_SELF|IN_DELETE_SELF|IN_Q_OVERFLOW)))goto lost;
        const char *name=bytes+at;at+=event.len;
        if(!event.len || !memchr(name,0,event.len))goto lost;
        if(!strcmp(name,PEN_ORIENTATION_KEYBOARD_FILE))++leases;
        else if(!strcmp(name,"orientation-request.v1"))changes|=REQUEST_CHANGED;
        else if(!strcmp(name,"orientation-ui-ready.v1"))changes|=ACK_CHANGED;
        else if(!strcmp(name,"web-sensor-demand.v1"))changes|=WEB_CHANGED;
    }
    /* A normal renewal must not rearm the timer or repeat authority I/O. */
    bool transition=leases && update_keyboard(r,true,leases>1);
    if(!changes && !transition)return 0;
    return advance(r,changes);
lost:
    stop_watch(r);
    return tick(r);
}
static void start_watch(struct pen_rotation *r,struct wl_event_loop *loop)
{
    r->watch=inotify_init1(IN_NONBLOCK|IN_CLOEXEC);
    if(r->watch<0)return;
    if(inotify_add_watch(r->watch,getenv("XDG_RUNTIME_DIR"),IN_ONLYDIR|IN_DONT_FOLLOW|
        IN_MOVED_TO|IN_MOVED_FROM|IN_CLOSE_WRITE|IN_DELETE|IN_ATTRIB|IN_DELETE_SELF|IN_MOVE_SELF)>=0)
        r->ipc_source=wl_event_loop_add_fd(loop,r->watch,WL_EVENT_READABLE,ipc_ready,r);
    if(!r->ipc_source)stop_watch(r);
}
struct pen_rotation *pen_rotation_create(struct weston_output *output,struct pen_input *input,
    bool (*idle)(void *),void *data)
{
    const char *session=getenv("CHROMIUM_SESSION_ID");
    int directory=pen_orientation_directory(getenv("CHROMIUM_VAR_DIR"));
    int ipc=pen_orientation_directory(getenv("XDG_RUNTIME_DIR"));
    struct pen_orientation_table table;
    if(directory<0 || ipc<0 || !pen_orientation_read(directory,"orientation-table.v1",&table,sizeof(table)) ||
       !pen_orientation_table_valid(&table,session)) {
        if(directory>=0)close(directory);
        if(ipc>=0)close(ipc);
        return NULL;
    }
    struct pen_rotation *r=calloc(1,sizeof(*r));
    if(!r){close(directory);close(ipc);return NULL;}
    r->output=output;r->input=input;r->idle=idle;r->data=data;r->table=table;
    r->directory=directory;r->ipc=ipc;r->sensor_fd=r->sensor_control=r->watch=-1;r->sensor_pid=-1;
    r->pending_mode=r->calibration_first=r->rejected_mode=-1;
    r->state.magic=PEN_ORIENTATION_MAGIC;r->state.version=1;
    const char *generation=getenv("CHROMIUM_PLATFORM_GENERATION");char *end=NULL;
    unsigned long number=generation?strtoul(generation,&end,10):0;
    if(!number || number>UINT32_MAX || !end || *end){pen_rotation_destroy(r);return NULL;}
    r->state.generation=(uint32_t)number;r->state.epoch=1;
    memcpy(r->state.session,session,32);r->state.mode=r->state.target=table.initial;
    r->state.geometry=table.modes[table.initial];
    if(!pen_orientation_read(directory,"orientation-preferences.v1",&r->prefs,sizeof(r->prefs)) ||
       !pen_orientation_preferences_valid(&r->prefs))pen_orientation_preferences_init(&r->prefs,table.initial);
    r->state.automatic=0;r->sensor_probe=true;
    r->state.reason=r->prefs.calibrated?PEN_ORIENT_OK:PEN_ORIENT_CALIBRATION_REQUIRED;
    r->state.sensor=PEN_SENSOR_CHECKING;pen_orientation_filter_reset(&r->filter);
    struct wl_event_loop *loop=wl_display_get_event_loop(output->compositor->wl_display);
    r->timer=wl_event_loop_add_timer(loop,tick,r);
    if(!r->timer){pen_rotation_destroy(r);return NULL;}
    start_watch(r,loop);
    publish(r);wl_event_source_timer_update(r->timer,50);return r;
}
bool pen_rotation_repaint(struct pen_rotation *r)
{
    if(r && r->cancel_requested)return false;
    if(!r || r->state.phase==PEN_ORIENT_IDLE)return true;
    if(!r->applied || !r->shell->ready(r->output->compositor,r->state.epoch))return false;
    r->painted=true;return true;
}
uint32_t pen_rotation_frame_epoch(const struct pen_rotation *r) {return r?r->state.epoch:0;}
bool pen_rotation_can_present(const struct pen_rotation *r,uint32_t epoch)
{return !r || (!r->cancel_requested && epoch==r->state.epoch);}
void pen_rotation_presented(struct pen_rotation *r,uint32_t epoch)
{
    if(!r || epoch!=r->state.epoch)return;
    if(r->cancel_requested){rollback(r,r->cancel_reason,now_ns());return;}
    if(r->state.phase==PEN_ORIENT_IDLE || !r->applied || !r->painted)return;
    if(r->state.phase==PEN_ORIENT_PREPARING && r->animation_ms && !r->animation_final){
        uint64_t now=now_ns();
        if(!now){rollback(r,PEN_ORIENT_INTERRUPTED,now);return;}
        if(!r->animation_started){
            int refresh=r->output->current_mode?r->output->current_mode->refresh:60000;
            uint64_t period=UINT64_C(1000000000000)/(refresh>0?refresh:60000);
            r->animation_started=now>period?now-period:now;
        }
        if(now<r->animation_started){rollback(r,PEN_ORIENT_INTERRUPTED,now);return;}
        double progress=fmin(1.,(double)(now-r->animation_started)/(r->animation_ms*1000000.));
        if(!r->shell->animate(r->output->compositor,r->state.epoch,progress)){
            rollback(r,PEN_ORIENT_INVALID_GEOMETRY,now);return;
        }
        r->animation_final=progress==1;r->painted=false;
        weston_output_damage(r->output);return;
    }
    finish(r,true);
}
void pen_rotation_destroy(struct pen_rotation *r)
{
    if(!r)return;
    stop_watch(r);
    if(r->timer)wl_event_source_remove(r->timer);
    if(r->shell && r->state.phase!=PEN_ORIENT_IDLE)r->shell->finish(r->output->compositor,r->state.epoch);
    stop_sensor(r);
    if(r->sensor_pid>0) {
        /* EOF asks the guard to restore reporting. Do not SIGKILL restoration. */
        for(unsigned i=0;i<60 && waitpid(r->sensor_pid,NULL,WNOHANG)==0;++i)usleep(10000);
    }
    close(r->directory);close(r->ipc);free(r);
}
