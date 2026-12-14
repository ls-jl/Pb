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
#define _GNU_SOURCE
#include "../shared/pen-parent-wire.h"
#include "../platform/pen-repaint-window.h"
#include <assert.h>
#include <fcntl.h>
#include <sys/mman.h>
#include <sys/syscall.h>

static struct pen_parent_packet hello(void)
{
    struct pen_parent_packet p={.magic=PEN_PARENT_MAGIC,.version=PEN_PARENT_VERSION,.size=sizeof(p),
        .kind=PEN_PARENT_HELLO,.generation=7,.slots=PEN_PARENT_SLOTS,
        .width=80,.height=64,.stride=320,.format=PEN_PARENT_XRGB};
    memset(p.session,'a',sizeof(p.session));return p;
}
static void rotations(void)
{
    assert(pen_parent_buffer_transform(0)==0);
    assert(pen_parent_buffer_transform(90)==1);
    assert(pen_parent_buffer_transform(180)==2);
    assert(pen_parent_buffer_transform(270)==3);
    assert(pen_parent_buffer_transform(45)==-1);
    assert(pen_parent_buffer_transform(360)==-1);
    assert(pen_parent_repaint_window(7,60662)==14);
    assert(pen_parent_repaint_window(7,120000)==7);
    assert(pen_parent_repaint_window(7,0)==7);
    assert(pen_parent_repaint_window(17,60000)==17);
    assert(!pen_repaint_trial_authorized(NULL,"900"));
    assert(!pen_repaint_trial_authorized("1","0"));
    assert(pen_repaint_trial_authorized("1","900"));
}
int main(void)
{
    rotations();struct pen_parent_packet p=hello(),r;assert(pen_parent_packet_valid(&p));
    int sockets[2],fds[PEN_PARENT_SLOTS];unsigned count=0;
    assert(!socketpair(AF_UNIX,SOCK_SEQPACKET|SOCK_CLOEXEC|SOCK_NONBLOCK,0,sockets));
    assert(!pen_parent_receive(sockets[1],&r,fds,&count));
    int fd=(int)syscall(SYS_memfd_create,"parent-test",MFD_CLOEXEC|MFD_ALLOW_SEALING);assert(fd>=0);
    assert(!pen_parent_send(sockets[0],&p,&fd,1));assert(pen_parent_receive(sockets[1],&r,fds,&count)==1);
    assert(count==1 && (fcntl(fds[0],F_GETFD)&FD_CLOEXEC));close(fds[0]);
    assert(pen_parent_same(&p,&r));r.generation++;assert(!pen_parent_same(&p,&r));
    p.slot=3;assert(!pen_parent_packet_valid(&p));
    assert(!pen_parent_send(sockets[0],&p,&fd,1));assert(pen_parent_receive(sockets[1],&r,fds,&count)==-1 && !count);
    p=hello();p.session[0]='x';assert(!pen_parent_packet_valid(&p));
    p=hello();p.width=2048;p.height=2048;p.stride=8192;assert(!pen_parent_packet_valid(&p));
    assert(send(sockets[0],"bad",3,MSG_NOSIGNAL)==3);assert(pen_parent_receive(sockets[1],&r,fds,&count)==-1);
    close(fd);close(sockets[0]);assert(pen_parent_receive(sockets[1],&r,fds,&count)==-1);close(sockets[1]);
    return 0;
}
