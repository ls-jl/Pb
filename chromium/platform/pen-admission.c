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
#include "pen-admission.h"
#include <glib.h>
#include <string.h>
#define MAX_ADMISSION_EVENTS 512
struct item { enum pen_touch_event kind; int id; double x,y; int64_t source; };
struct pen_admission { GQueue events; int64_t started,origin,last_delivery; bool active,timeline_valid;
    int contacts[PEN_TOUCH_SLOTS]; pen_admission_emit emit; void *data; };
static int64_t micros(const struct timespec *time) {return (int64_t)time->tv_sec*1000000+time->tv_nsec/1000;}
struct pen_admission *pen_admission_create(pen_admission_emit emit,void *data) {
    if(!emit)return NULL;
    struct pen_admission *queue=g_new0(struct pen_admission,1);
    g_queue_init(&queue->events);queue->emit=emit;queue->data=data;return queue;
}
void pen_admission_destroy(struct pen_admission *queue) {
    if(!queue)return;
    g_queue_clear_full(&queue->events,g_free);g_free(queue);
}
unsigned pen_admission_count(const struct pen_admission *queue) {return queue?queue->events.length:0;}
int64_t pen_admission_oldest_us(const struct pen_admission *queue) {
    const struct item *item=queue && queue->events.head?queue->events.head->data:NULL;
    return item?item->source:0;
}
bool pen_admission_needs_queue(const struct pen_admission *queue,const struct timespec *time) {
    return queue && (queue->active || queue->events.length || micros(time)<queue->last_delivery);
}
static bool track_contact(struct pen_admission *queue,const struct item *item) {
    if(item->kind==PEN_TOUCH_FRAME)return true;
    if(item->id<=0)return false;
    int found=-1,free=-1;
    for(int i=0;i<PEN_TOUCH_SLOTS;++i){
        if(queue->contacts[i]==item->id)found=i;
        if(!queue->contacts[i])free=i;
    }
    if(item->kind==PEN_TOUCH_DOWN){
        if(found>=0 || free<0)return false;
        queue->contacts[free]=item->id;return true;
    }
    if(found<0)return false;
    if(item->kind==PEN_TOUCH_UP){queue->contacts[found]=0;return true;}
    return item->kind==PEN_TOUCH_MOVE;
}
bool pen_admission_push(struct pen_admission *queue,enum pen_touch_event kind,int id,double x,double y,const struct timespec *time) {
    if(!queue || queue->events.length>=MAX_ADMISSION_EVENTS)return false;
    struct item *item=g_new(struct item,1);
    *item=(struct item){kind,id,x,y,micros(time)};
    g_queue_push_tail(&queue->events,item);return true;
}
static bool delivery_time(const struct pen_admission *queue,int64_t source,int64_t *due) {
    if(queue->origin<0 || queue->started<0 || source<queue->origin)return false;
    int64_t elapsed=source-queue->origin;
    if(elapsed>INT64_MAX-queue->started)return false;
    *due=queue->started+elapsed;
    return *due>=queue->last_delivery;
}
int64_t pen_admission_tick(struct pen_admission *queue,int64_t now,bool allowed) {
    if(!queue || !allowed || g_queue_is_empty(&queue->events))return 0;
    if(now<queue->last_delivery){
        struct timespec last={queue->last_delivery/1000000,queue->last_delivery%1000000*1000};
        pen_admission_cancel(queue,&last);return 0;
    }
    if(!queue->active) {
        int64_t source=((struct item *)g_queue_peek_head(&queue->events))->source;
        /* Completed contacts can be followed by unread physical events older
         * than their shifted UP. Preserve that backlog's original timeline
         * instead of adding another delay at each late reader callback. */
        if(!queue->timeline_valid || source>=queue->last_delivery){
            queue->origin=source;queue->started=now;queue->timeline_valid=true;
        }
        queue->active=true;
    }
    while(!g_queue_is_empty(&queue->events)) {
        struct item *item=g_queue_peek_head(&queue->events);
        int64_t due;
        if(!delivery_time(queue,item->source,&due)){
            struct timespec last={queue->last_delivery/1000000,queue->last_delivery%1000000*1000};
            pen_admission_cancel(queue,&last);return 0;
        }
        if(due>now)return due;
        struct timespec time={due/1000000,(due%1000000)*1000};
        struct timespec source={item->source/1000000,(item->source%1000000)*1000};
        g_queue_pop_head(&queue->events);
        if(!track_contact(queue,item)){
            g_free(item);pen_admission_cancel(queue,&time);return 0;
        }
        queue->last_delivery=due;
        queue->emit(queue->data,item->kind,item->id,item->x,item->y,&source,&time);g_free(item);
    }
    bool held=false;for(int i=0;i<PEN_TOUCH_SLOTS;++i)held|=queue->contacts[i]!=0;
    queue->active=held;return 0;
}
void pen_admission_cancel(struct pen_admission *queue,const struct timespec *time) {
    if(!queue)return;
    g_queue_clear_full(&queue->events,g_free);queue->active=queue->timeline_valid=false;
    memset(queue->contacts,0,sizeof(queue->contacts));
    queue->last_delivery=MAX(queue->last_delivery,micros(time));
    queue->emit(queue->data,PEN_TOUCH_CANCEL,0,0,0,time,time);
}
