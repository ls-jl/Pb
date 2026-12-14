# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Run actual fault actor main under ASan/UBSan with explicit IO/checksum providers.

No private /srv fixtures, device IO, ARM build, GPU client or UAPI needed. The
checksum provider recognizes exact synthetic sealed-file bytes only; all other
bytes use real GLib SHA256. Production actor has no configurable pins/providers.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import unittest

PROJECT = Path(__file__).resolve().parents[2]
ACTOR = PROJECT/'tools/diagnostics/pen_gpu_fault_control.c'
BOOT = '414fcdfb-9beb-47b1-bbd0-3f6e3d5b3a0c'
ARGS = ['/trial','/trial/work','123','456',BOOT,'103','a'*16,'MEB0400008900794','1000']
WRAPS = ('open','openat','close','read','write','fstat','fstatfs','lstat','readlink','lseek',
         'clock_gettime','poll','geteuid','uname','g_compute_checksum_for_data')

BOUNDARY = r'''
#define _GNU_SOURCE
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <glib.h>
#include <limits.h>
#include <linux/magic.h>
#include <poll.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <sys/utsname.h>
#include <sys/vfs.h>
#include <time.h>
#include <unistd.h>

static const char *hashes[] = {@HASHES@}, *notes[] = {@NOTES@};
static const char *modules[] = {"pen_gpu_power","pen_gpu_platform","bifrost_kbase"};
static const char boot[] = "414fcdfb-9beb-47b1-bbd0-3f6e3d5b3a0c";
static const char session[] = "11111111111111111111111111111111";
static const char trial[] = "aaaaaaaaaaaaaaaa";
static struct { bool used; char path[PATH_MAX]; size_t offset; unsigned ordinal; } files[128];
static unsigned writes, polls, opens, proc_reads, fault_reads, fault_opens, status_opens, fault_closes, status_closes;
static unsigned post_journal_reads;
static bool saw_retired;
static uint64_t milliseconds = 1000;
static bool is(const char *name) { const char *p=getenv("FAULT_CASE"); return p && !strcmp(p,name); }
static bool all_closed(void) { return fault_opens && status_opens && fault_closes==fault_opens && status_closes==status_opens; }
static bool nonseekable(void) { const char *p=getenv("FAULT_CASE"); return p && !strncmp(p,"nonseekable",11); }
static void optional_io(void) { assert(!saw_retired || all_closed()); }
static bool fault_file(const char *p) { return !strcmp(p,"/sys/kernel/debug/mali0/reset_fault"); }
static bool status_file(const char *p) { return !strcmp(p,"/sys/kernel/debug/mali0/reset_status"); }
static void unexpected(const char *path) { fprintf(stderr,"UNEXPECTED path: %s\n",path);abort(); }
static unsigned slot(int fd) { assert(fd>=100 && fd<228 && files[fd-100].used); return (unsigned)(fd-100); }

static bool directory(const char *path)
{
    const char *list[] = {"/","/trial","/trial/work","/trial/libexec","/trial/share","/trial/share/licenses",
        "/trial/share/licenses/pen-gpu-kernel","/sys","/sys/module","/sys/kernel","/sys/kernel/debug","/sys/kernel/debug/mali0"};
    for (unsigned i=0;i<sizeof(list)/sizeof(list[0]);++i) if (!strcmp(path,list[i])) return true;
    for (unsigned i=0;i<3;++i) {
        char name[128];snprintf(name,sizeof(name),"/sys/module/%s",modules[i]);
        if (!strcmp(path,name)) return true;
        strcat(name,"/notes");if (!strcmp(path,name)) return true;
    }
    return false;
}

static size_t contents(const char *path, char data[8192])
{
    if (!strcmp(path,"/trial/gpu-kernel-policy")) return (size_t)sprintf(data,"%s\n",
        is("normal_policy") ? "stock-owned-development-v1" : "stock-owned-diagnostic-fault-v1");
    if (!strcmp(path,"/trial/gpu-owner-protocol")) return (size_t)sprintf(data,"%s\n",is("protocol") ? "native-v2" : "native-v1");
    if (!strcmp(path,"/trial/share/licenses/pen-gpu-kernel/SOURCE-MANIFEST.json")) return (size_t)sprintf(data,"%s",is("source_hash") ? "bad-source" : "fixture-source");
    if (!strcmp(path,"/trial/share/licenses/pen-gpu-kernel/OWNER-BUILD.json")) return (size_t)sprintf(data,"%s",is("receipt_hash") ? "bad-receipt" : "fixture-receipt");
    if (!strcmp(path,"/trial/libexec/pen-gpu-owner")) return (size_t)sprintf(data,"%s",is("owner_hash") ? "normal-owner" : "fixture-owner");
    if (!strcmp(path,"/trial/work/browser-session")) return (size_t)sprintf(data,"%s",
        is("session_file") || (is("new_session_after_close") && all_closed()) ? "22222222222222222222222222222222" : session);
    if (!strcmp(path,"/trial/work/gpu-owner-ready")) return (size_t)sprintf(data,"%s\n7\n123\n%s",session,is("ready") ? "cpu-fallback" : "gpu");
    if (!strcmp(path,"/proc/sys/kernel/random/boot_id")) return (size_t)sprintf(data,"%s\n",
        is("boot") || (is("boot_after_write") && writes) ? "00000000-0000-0000-0000-000000000000" : boot);
    if (!strcmp(path,"/proc/123/stat")) {
        size_t size=(size_t)sprintf(data,"123 (owner with ) spaces) %c",is("zombie") ? 'Z' : 'S');
        for (unsigned i=4;i<22;++i) size+=(size_t)sprintf(data+size," 0");
        return size+(size_t)sprintf(data+size," %s 0\n",is("birth") || (is("stale_before_write") && proc_reads>=2) ||
            (is("pid_reused_after_close") && all_closed()) ? "457" : "456");
    }
    if (!strcmp(path,"/trial/work/gpu-owner-state")) {
        const char *phase="ready", *operation="-1";
        if (is("retained_initial") || ((is("retained_after_write") || is("retained_pending")) && writes)) phase="retained";
        if ((is("removing") || is("removing_delayed")) && writes) { phase="removing";operation="2"; }
        if ((is("complete") || ((is("complete_race") || is("complete_race_foreign")) && post_journal_reads>=2)) && all_closed()) phase="complete";
        if (is("unknown_phase") && writes) phase="stopping";
        bool foreign=(is("foreign_owner_after_write") && writes) || (is("foreign_owner_after_close") && all_closed()) ||
            (is("complete_race_foreign") && post_journal_reads>=2);
        size_t size=(size_t)sprintf(data,
            "[owner]\nversion=1\nboot=%s\nsession=%s\ngeneration=%s\npid=123\nbirth=456\ntrial=%s\n"
            "phase=%s\noperation=%s\nborrowed=%d\nuncertain=%d\nreason=stock-admitted\n",
            boot,session,foreign ? "8" : "7",is("trial") ? "bbbbbbbbbbbbbbbb" : trial,phase,operation,
            is("borrowed"),is("uncertain_initial") || (is("uncertain_after_write") && writes));
        for (unsigned i=0;i<3;++i) {
            if (!strcmp(phase,"complete")) size+=(size_t)sprintf(data+size,"module%u=%s\n",i,hashes[i]);
            else size+=(size_t)sprintf(data+size,"module%u=%s:7:%u:%s\n",i,
                is("module_hash") ? notes[i] : hashes[i],101+i,is("journal_note") ? hashes[i] : notes[i]);
        }
        if (is("duplicate_journal")) size+=(size_t)sprintf(data+size,"phase=ready\n");
        if (is("truncated_journal")) --size;
        if (is("nul_journal")) data[size/2]=0;
        return size;
    }
    if (!strcmp(path,"/sys/bus/platform/devices/ff320000.gpu/driver_override")) return (size_t)sprintf(data,"pen-mali-%s\n",is("override") ? "bbbbbbbbbbbbbbbb" : trial);
    for (unsigned i=0;i<3;++i) {
        char name[128];snprintf(name,sizeof(name),"/sys/module/%s/initstate",modules[i]);
        if (!strcmp(path,name)) return (size_t)sprintf(data,"%s\n",is("module_going") ? "going" : "live");
        snprintf(name,sizeof(name),"/sys/module/%s/notes/.note.gnu.build-id",modules[i]);
        if (!strcmp(path,name)) return (size_t)sprintf(data,"%s-%u",is("live_note") ? "bad-note" : "fixture-note",i);
    }
    unexpected(path);return 0;
}

static int opened(const char *path, int flags)
{
    optional_io();++opens;
    assert(strncmp(path,"/dev/",5) && strcmp(path,"/sys/kernel/debug/mali0/reset"));
    assert((flags&(O_CLOEXEC|O_NOFOLLOW))==(O_CLOEXEC|O_NOFOLLOW));
    if ((is("root_symlink") && !strcmp(path,"/trial")) ||
        (is("debug_symlink") && !strcmp(path,"/sys/kernel/debug/mali0"))) { errno=ELOOP;return -1; }
    if ((is("missing_fault") && fault_file(path)) || (is("missing_status") && status_file(path)) ||
        (is("missing_receipt") && strstr(path,"OWNER-BUILD.json"))) { errno=ENOENT;return -1; }
    if (is("nonseekable_missing") && fault_file(path) && fault_opens) { errno=ENOENT;return -1; }
    if (fault_file(path)) {
        assert((flags&O_ACCMODE)==O_RDWR && fault_opens<2048);
        if (fault_opens) assert(status_opens>status_closes);
        ++fault_opens;
    } else {
        assert((flags&O_ACCMODE)==O_RDONLY);
        if (status_file(path)) { assert(status_opens<2048 && fault_opens>fault_closes);++status_opens; }
    }
    if (flags&O_DIRECTORY) assert(directory(path));
    else if (!fault_file(path) && !status_file(path)) { char data[8192];(void)contents(path,data); }
    for (unsigned i=0;i<128;++i) if (!files[i].used) {
        files[i].used=true;files[i].offset=0;
        files[i].ordinal=fault_file(path) ? fault_opens : status_file(path) ? status_opens : 0;
        assert(strlen(path)<sizeof(files[i].path));strcpy(files[i].path,path);return (int)i+100;
    }
    abort();
}
int __wrap_open(const char *path,int flags,...) { return opened(path,flags); }
int __wrap_openat(int directory_fd,const char *part,int flags,...)
{
    unsigned i=slot(directory_fd);assert(!strchr(part,'/') && strcmp(part,".") && strcmp(part,".."));
    char path[PATH_MAX];int length=snprintf(path,sizeof(path),"%s%s%s",files[i].path,!strcmp(files[i].path,"/") ? "" : "/",part);
    assert(length>0 && (size_t)length<sizeof(path));return opened(path,flags);
}
int __wrap_close(int fd)
{
    unsigned i=slot(fd);bool fault=fault_file(files[i].path),status=status_file(files[i].path);
    bool replaced=(fault && files[i].ordinal<fault_opens) || (status && files[i].ordinal<status_opens);
    if (fault) { assert(fault_closes<fault_opens);++fault_closes; }
    if (status) { assert(status_closes<status_opens);++status_closes; }
    files[i].used=false;
    if ((fault && (is("close_fault") || is("close_both") || is("close_eintr"))) ||
        (status && (is("close_status") || is("close_both"))) ||
        (replaced && fault && (is("nonseekable_close") || is("nonseekable_prewrite_close"))) ||
        (replaced && status && is("nonseekable_status_close"))) { errno=is("close_eintr") ? EINTR : EIO;return -1; }
    return 0;
}
off_t __wrap_lseek(int fd,off_t offset,int whence)
{
    unsigned i=slot(fd);assert(fault_file(files[i].path) || status_file(files[i].path));
    assert(offset==0 && whence==SEEK_SET && !saw_retired);
    assert(fault_file(files[i].path) ? status_opens>status_closes : fault_opens>fault_closes);
    if (is("seek_error")) { errno=EINVAL;return -1; }
    if (is("seek_eintr")) { errno=EINTR;return -1; }
    if (is("seek_eio")) { errno=EIO;return -1; }
    if (is("nonseekable_post_seek_error") && writes) { errno=EIO;return -1; }
    bool prewrite=fault_file(files[i].path) && fault_reads>=2 && !writes;
    if (nonseekable() && ((!is("nonseekable_prewrite") && !is("nonseekable_prewrite_close") && !is("nonseekable_initial")) ||
        ((is("nonseekable_prewrite") || is("nonseekable_prewrite_close")) && prewrite) ||
        (is("nonseekable_initial") && !writes && !fault_reads))) { errno=ESPIPE;return -1; }
    files[i].offset=0;return 0;
}
ssize_t __wrap_read(int fd,void *buffer,size_t capacity)
{
    unsigned i=slot(fd);char data[8192];size_t size;
    bool fault=fault_file(files[i].path),status=status_file(files[i].path);
    if (fault || status) {
        assert(!saw_retired && files[i].offset==0 && capacity==8);
        assert(fault ? status_opens>status_closes : fault_opens>fault_closes);
        if (is("control_read_error") || ((is("post_read_error") || is("nonseekable_post_read_error")) && writes)) { errno=EUCLEAN;return -1; }
        int value=0;
        if (fault) {
            ++fault_reads;
            value=writes ? (is("not_consumed") ? 1 : is("cancelled") ? 3 : 2) :
                is("initial_fault") || (is("arm_race") && fault_reads>=2) ? 1 : 0;
        } else {
            value=writes ? (is("status_zero") ? 0 : is("status_one") ? 1 :
                (is("timeout") || is("frozen_clock") || is("poll_error") || is("retained_pending") ||
                 is("nonseekable_timeout") || is("nonseekable_frozen")) ? 2 :
                (is("delayed") || is("poll_eintr") || is("removing_delayed") || is("nonseekable_delayed")) && polls<2 ? 2 : 3) : is("initial_status") ? 2 : 0;
        }
        size=(size_t)sprintf(data,"%d\n",value);
        if (is("control_short")) size=1;
        if (is("control_bad")) data[0]='9';
        if (is("control_eintr")) { errno=EINTR;return -1; }
        if (status && value==3 && size==2 && data[0]=='3') saw_retired=true;
    } else {
        optional_io();
        if (is("read_error")) { errno=EIO;return -1; }
        if (!files[i].offset && !strcmp(files[i].path,"/proc/123/stat")) ++proc_reads;
        if (!files[i].offset && all_closed() && !strcmp(files[i].path,"/trial/work/gpu-owner-state")) ++post_journal_reads;
        size=contents(files[i].path,data);
        assert(files[i].offset<=size);size-=files[i].offset;
        if (size>capacity) size=capacity;
        memmove(data,data+files[i].offset,size);
        if (is("dribble") && size>1) size=1;
    }
    assert(size<=capacity);memcpy(buffer,data,size);files[i].offset+=size;return (ssize_t)size;
}
ssize_t __wrap_write(int fd,const void *buffer,size_t size)
{
    unsigned i=slot(fd);assert(fault_file(files[i].path) && !writes && !saw_retired);
    assert(size==2 && !memcmp(buffer,"1\n",2) && files[i].offset==0 && status_opens>status_closes);++writes;
    if (is("write_success")) return 2;
    if (is("write_short") || is("nonseekable_short_write")) return 1;
    if (is("write_zero")) return 0;
    if (is("write_slow")) milliseconds+=1001;
    errno=(is("write_eintr") || is("nonseekable_write_eintr")) ? EINTR : is("write_eperm") ? EPERM : EIO;
    return -1;
}
int __wrap_fstat(int fd,struct stat *st)
{
    optional_io();unsigned i=slot(fd);memset(st,0,sizeof(*st));
    const char *path=files[i].path;bool fault=fault_file(path),status=status_file(path);
    st->st_mode=directory(path) ? S_IFDIR|0700 : S_IFREG|((fault || strstr(path,"/work/")) ? 0600 : 0400);
    st->st_dev=9;st->st_ino=fault ? 900 : 901;
    if (files[i].ordinal>1 && (fault || status)) {
        if (is("nonseekable_replaced") || (is("nonseekable_status_replaced") && status)) ++st->st_ino;
        if (is("nonseekable_dev")) ++st->st_dev;
        if (is("nonseekable_mode")) st->st_mode|=0020;
        if (is("nonseekable_uid")) st->st_uid=1;
    }
    if ((fault && is("fault_mode")) || (status && is("status_mode"))) st->st_mode|=0020;
    if ((fault && is("fault_type")) || (status && is("status_type"))) st->st_mode=S_IFCHR|0600;
    if ((fault || status) && is("control_uid")) st->st_uid=1;
    if (is("unsafe_work") && !strcmp(path,"/trial/work")) st->st_mode|=0002;
    if (is("unsafe_journal") && strstr(path,"gpu-owner-state")) st->st_mode|=0020;
    if (is("public_ready") && strstr(path,"gpu-owner-ready")) st->st_mode=S_IFREG|0644;
    if (is("unsafe_receipt") && strstr(path,"OWNER-BUILD.json")) st->st_mode|=0020;
    return 0;
}
int __wrap_fstatfs(int fd,struct statfs *fs)
{
    optional_io();unsigned i=slot(fd);assert(fault_file(files[i].path) || status_file(files[i].path));
    memset(fs,0,sizeof(*fs));fs->f_type=(is("wrong_fs") || (is("nonseekable_fs") && files[i].ordinal>1)) ? SYSFS_MAGIC : DEBUGFS_MAGIC;return 0;
}
int __wrap_lstat(const char *path,struct stat *st)
{
    optional_io();memset(st,0,sizeof(*st));
    if (fault_file(path) || status_file(path)) {
        st->st_mode=S_IFREG|(fault_file(path) ? 0600 : 0400);st->st_dev=9;st->st_ino=fault_file(path) ? 900 : 901;
        if (is("replaced_control")) ++st->st_ino;
        if (is("control_mode_race")) st->st_mode|=0020;
        if (is("control_owner_race")) st->st_uid=1;
        return 0;
    }
    for (unsigned i=0;i<3;++i) {
        char name[128];snprintf(name,sizeof(name),"/sys/module/%s",modules[i]);
        if (strcmp(path,name)) continue;
        if ((is("complete") || is("complete_race") || is("complete_race_foreign")) && all_closed()) { errno=ENOENT;return -1; }
        st->st_mode=S_IFDIR|0755;st->st_dev=7;st->st_ino=101+i;
        if (is("module_inode") || (is("module_replaced_after_close") && all_closed())) ++st->st_ino;
        return 0;
    }
    unexpected(path);return -1;
}
ssize_t __wrap_readlink(const char *path,char *buffer,size_t capacity)
{
    optional_io();assert(!strcmp(path,"/proc/123/exe"));
    if ((is("complete") || is("complete_race") || is("complete_race_foreign") || is("owner_missing_after_close")) && all_closed()) { errno=ENOENT;return -1; }
    const char *value=is("exe") ? "/foreign/pen-gpu-owner" : "/trial/libexec/pen-gpu-owner";
    size_t size=strlen(value);assert(size<capacity);memcpy(buffer,value,size);return (ssize_t)size;
}
int __wrap_clock_gettime(clockid_t clock,struct timespec *stamp)
{
    optional_io();assert(clock==CLOCK_MONOTONIC);
    if (is("clock_error")) { errno=EIO;return -1; }
    if (!is("frozen_clock") && !is("nonseekable_frozen")) ++milliseconds;
    stamp->tv_sec=(time_t)(milliseconds/1000);stamp->tv_nsec=(long)(milliseconds%1000)*1000000;return 0;
}
int __wrap_poll(struct pollfd *fds,nfds_t count,int timeout)
{
    optional_io();assert(!fds && !count && timeout==20);++polls;
    if (!is("frozen_clock") && !is("nonseekable_frozen")) milliseconds+=20;
    if (is("poll_error") || is("poll_eintr")) { errno=is("poll_error") ? EIO : EINTR;return -1; }
    return 0;
}
uid_t __wrap_geteuid(void) { optional_io();return is("uid") ? 1 : 0; }
int __wrap_uname(struct utsname *info)
{
    optional_io();memset(info,0,sizeof(*info));strcpy(info->machine,is("arch") ? "x86_64" : "aarch64");
    strcpy(info->release,is("kernel") ? "5.10.161" : "5.10.160");return 0;
}
gchar *__real_g_compute_checksum_for_data(GChecksumType,const guchar *,gsize);
gchar *__wrap_g_compute_checksum_for_data(GChecksumType type,const guchar *data,gsize length)
{
    optional_io();assert(type==G_CHECKSUM_SHA256);
    const char *tokens[]={"fixture-source","fixture-owner","fixture-receipt","fixture-note-0","fixture-note-1","fixture-note-2"};
    const char *digests[]={"5dd3af9cb6f33f9ff791e26709c87eb462979c8878b0e3de76d8715cd1e1127d",
        "3879820347f18f40b752fa4d1e7088cde6bf4a4780863aed60adbf9c65c0ccb0",
        "953790d3876e46b84cf4483f515f6a8908d0acc2ac4fe8e3017374357e99b97a",notes[0],notes[1],notes[2]};
    if (!is("real_hash_only")) for (unsigned i=0;i<6;++i)
        if (length==strlen(tokens[i]) && !memcmp(data,tokens[i],length)) return g_strdup(digests[i]);
    return __real_g_compute_checksum_for_data(type,data,length);
}
__attribute__((destructor)) static void trace(void)
{
    for (unsigned i=0;i<128;++i) assert(!files[i].used);
    fprintf(stderr,"BOUNDARY {\"writes\":%u,\"polls\":%u,\"opens\":%u,\"fault_opens\":%u,\"status_opens\":%u,"
        "\"fault_closes\":%u,\"status_closes\":%u,\"saw_retired\":%s}\n",
        writes,polls,opens,fault_opens,status_opens,fault_closes,status_closes,saw_retired ? "true" : "false");
}
'''


class FaultControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary=tempfile.TemporaryDirectory(prefix='pen-fault-control-')
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.root=Path(cls.temporary.name)
        profile=(PROJECT/'chromium/runtime/pen-gpu-diagnostic-profile.h').read_text()
        cls.pins=re.findall(r'\{"(?:pen_gpu_power|pen_gpu_platform|bifrost_kbase)","([0-9a-f]{64})",\s*"([0-9a-f]{64})"\}',profile)
        assert len(cls.pins)==3
        provider=BOUNDARY.replace('@HASHES@',','.join(json.dumps(row[0]) for row in cls.pins))
        provider=provider.replace('@NOTES@',','.join(json.dumps(row[1]) for row in cls.pins))
        (cls.root/'boundary.c').write_text(provider)
        cls.glib=shlex.split(subprocess.check_output(['pkg-config','--cflags','--libs','glib-2.0'],text=True))
        cls.binary=cls.root/'fault-control'
        subprocess.run(['cc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
            '-fno-pie','-no-pie',str(ACTOR),str(cls.root/'boundary.c'),*cls.glib,
            *('-Wl,--wrap='+name for name in WRAPS),'-o',str(cls.binary)],check=True,timeout=60)

    def execute(self, case='success', args=None):
        done=subprocess.run([str(self.binary),*(ARGS if args is None else args)],capture_output=True,text=True,timeout=10,
            env=dict(os.environ,FAULT_CASE=case,ASAN_OPTIONS='detect_leaks=1:abort_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
        self.assertIn(done.returncode,(0,1,2),done.stdout+done.stderr)
        self.assertNotIn('Sanitizer',done.stderr)
        trace=re.search(r'^BOUNDARY (.+)$',done.stderr,re.M)
        self.assertIsNotNone(trace,done.stderr)
        receipt=json.loads(done.stdout)
        self.assertEqual(receipt['kind'],'diagnostic-gpu-fault-control-v1')
        self.assertFalse(receipt['storage_release_authorized'])
        self.assertTrue(receipt['kernel_syscall_may_block'])
        self.assertEqual(receipt['contexts_created'],0)
        return done,receipt,json.loads(trace[1])

    def test_success_consumes_one_fault_and_closes_pair_before_any_optional_io(self):
        for case in ('success','delayed','poll_eintr','removing','removing_delayed','complete','complete_race'):
            with self.subTest(case=case):
                done,row,trace=self.execute(case)
                self.assertEqual(done.returncode,0,done.stdout+done.stderr)
                self.assertTrue(row['success']);self.assertTrue(row['retirement_observed'])
                self.assertEqual(row['phase'],'complete')
                self.assertEqual((row['initial_fault'],row['initial_status'],row['fault'],row['status']),(0,0,2,3))
                self.assertEqual((row['write_return'],row['write_errno']),(-1,5))
                self.assertTrue(row['control_fds_closed'])
                self.assertEqual((row['control_fds_opened'],row['control_fds_close_attempts']),(2,2))
                self.assertEqual(row['control_close_errno'],0)
                self.assertEqual((row['session'],row['generation']),('1'*32,'7'))
                self.assertEqual((trace['writes'],trace['fault_closes'],trace['status_closes']),(1,1,1))
                self.assertEqual(done.stderr.count('FAULT_CONTROL write-enter:'),1)
                self.assertEqual(done.stderr.count('FAULT_CONTROL close-enter:'),1)
        args=list(ARGS);args[7]='MEA2300009007113'
        self.assertEqual(self.execute(args=args)[0].returncode,0)

    def test_invalid_args_produce_bounded_json_without_io(self):
        changes=((0,'relative'),(0,'/trial/../other'),(0,'/trial//x'),(0,'/trial/'),(0,'/trial/.'),
            (0,'/trial/"bad'),(0,'/'+'x'*4096),(1,'/trial/./work'),(2,'1'),(2,'2147483648'),
            (2,'0123'),(2,'+123'),(3,'0'),(3,'18446744073709551616'),(4,'bad'),(5,'0'),
            (6,'x'*16),(7,'7G12000010905426'),(8,'0'),(8,'10001'))
        for index,value in changes:
            args=list(ARGS);args[index]=value
            with self.subTest(index=index,value=value):
                done,row,trace=self.execute(args=args)
                self.assertEqual(done.returncode,2);self.assertFalse(row['attempted'])
                self.assertEqual(trace['opens'],0);self.assertLess(len(done.stdout),2048)
        self.assertEqual(self.execute(args=[])[0].returncode,2)

    def test_preflight_source_owner_identity_and_debugfs_fail_closed(self):
        cases=('normal_policy','protocol','source_hash','receipt_hash','owner_hash','missing_receipt','unsafe_receipt',
            'real_hash_only','live_note','module_hash','journal_note','module_inode','module_going','override','ready',
            'session_file','trial','birth','boot','exe','zombie','borrowed','uncertain_initial','retained_initial',
            'duplicate_journal','truncated_journal','nul_journal','root_symlink','debug_symlink','unsafe_work',
            'unsafe_journal','public_ready','uid','arch','kernel','clock_error','read_error','dribble',
            'missing_fault','missing_status','fault_mode','status_mode','fault_type','status_type','control_uid',
            'wrong_fs','replaced_control','initial_fault','initial_status','arm_race','control_bad','control_short',
            'control_read_error','control_eintr','seek_error','stale_before_write','control_mode_race','control_owner_race')
        for case in cases:
            with self.subTest(case=case):
                done,row,trace=self.execute(case)
                self.assertEqual(done.returncode,1,done.stdout+done.stderr)
                self.assertFalse(row['attempted']);self.assertEqual(trace['writes'],0)
                self.assertEqual(trace['fault_closes'],trace['fault_opens'])
                self.assertEqual(trace['status_closes'],trace['status_opens'])

    def test_failed_or_successful_or_short_unexpected_writes_never_retry(self):
        for case,result,error in (('write_success',2,0),('write_short',1,0),('write_zero',0,0),('write_eintr',-1,4),('write_eperm',-1,1)):
            with self.subTest(case=case):
                done,row,trace=self.execute(case)
                self.assertEqual(done.returncode,1);self.assertFalse(row['success'])
                self.assertEqual((row['write_return'],row['write_errno']),(result,error))
                self.assertEqual(trace['writes'],1);self.assertEqual((trace['fault_closes'],trace['status_closes']),(1,1))

    def test_retirement_timeout_bad_consumption_and_owner_replacement_remain_failures(self):
        for case in ('timeout','frozen_clock','not_consumed','cancelled','status_zero','status_one','post_read_error',
                'boot_after_write','foreign_owner_after_write','foreign_owner_after_close','pid_reused_after_close',
                'module_replaced_after_close','new_session_after_close','retained_after_write','uncertain_after_write',
                'unknown_phase','write_slow','poll_error','retained_pending','complete_race_foreign','owner_missing_after_close'):
            with self.subTest(case=case):
                done,row,trace=self.execute(case)
                self.assertEqual(done.returncode,1,done.stdout+done.stderr);self.assertFalse(row['success'])
                self.assertEqual(trace['writes'],1);self.assertTrue(row['control_fds_closed'])
                self.assertLessEqual(row['samples'],501);self.assertLessEqual(trace['polls'],500)
                if case in ('timeout','frozen_clock','write_slow'):self.assertEqual(row['errno'],110)
                if case=='frozen_clock':self.assertEqual(row['samples'],501)
                if case=='retained_pending':
                    self.assertFalse(row['retirement_observed']);self.assertEqual(trace['polls'],0)
                if case in ('retained_after_write','uncertain_after_write','foreign_owner_after_close'):
                    self.assertTrue(row['retirement_observed'])

    def test_close_errors_do_not_retry_and_do_not_prevent_the_other_close(self):
        for case in ('close_fault','close_status','close_both','close_eintr'):
            with self.subTest(case=case):
                done,row,trace=self.execute(case)
                self.assertEqual(done.returncode,1);self.assertFalse(row['control_fds_closed'])
                self.assertTrue(row['retirement_observed']);self.assertEqual(row['phase'],'control-close-error')
                self.assertEqual((trace['fault_closes'],trace['status_closes']),(1,1))
                self.assertEqual(row['control_fds_close_attempts'],2)
                self.assertEqual(row['control_close_errno'],4 if case=='close_eintr' else 5)

    def test_nonseekable_debugfs_attributes_reopen_and_complete_without_retrying_write(self):
        for case in ('nonseekable','nonseekable_initial','nonseekable_delayed','nonseekable_prewrite'):
            with self.subTest(case=case):
                done,row,trace=self.execute(case)
                self.assertEqual(done.returncode,0,done.stdout+done.stderr)
                self.assertEqual(row['phase'],'complete')
                self.assertEqual((row['initial_fault'],row['initial_status'],row['fault'],row['status']),(0,0,2,3))
                self.assertEqual((row['write_return'],row['write_errno']),(-1,5))
                self.assertEqual(trace['writes'],1)
                self.assertGreater(row['control_fds_opened'],2)
                self.assertLessEqual(row['control_fds_opened'],2048)
                self.assertEqual(row['control_fds_close_attempts'],row['control_fds_opened'])
                self.assertTrue(row['control_fds_closed'])
                self.assertEqual(row['control_close_errno'],0)
                self.assertEqual(trace['fault_closes']+trace['status_closes'],row['control_fds_opened'])
                self.assertEqual(done.stderr.count('FAULT_CONTROL write-enter:'),1)
                if case=='nonseekable_prewrite':self.assertEqual(row['control_fds_opened'],3)
                if case=='nonseekable_delayed':self.assertGreaterEqual(row['samples'],3)

    def test_reopen_revalidates_identity_permissions_filesystem_and_all_close_results(self):
        for case in ('nonseekable_replaced','nonseekable_status_replaced','nonseekable_dev','nonseekable_mode',
                'nonseekable_uid','nonseekable_fs','nonseekable_missing','nonseekable_close',
                'nonseekable_status_close','nonseekable_prewrite_close'):
            with self.subTest(case=case):
                done,row,trace=self.execute(case)
                self.assertEqual(done.returncode,1,done.stdout+done.stderr)
                self.assertFalse(row['attempted']);self.assertEqual(trace['writes'],0)
                self.assertEqual(row['control_fds_close_attempts'],row['control_fds_opened'])
                self.assertEqual(trace['fault_closes'],trace['fault_opens'])
                self.assertEqual(trace['status_closes'],trace['status_opens'])
                failed_close=case in ('nonseekable_close','nonseekable_status_close','nonseekable_prewrite_close')
                self.assertEqual(row['control_fds_closed'],not failed_close)
                self.assertEqual(row['control_close_errno'],5 if failed_close else 0)

    def test_only_espipe_reopens_and_postwrite_failures_never_issue_another_write(self):
        for case,error in (('seek_error',22),('seek_eintr',4),('seek_eio',5)):
            with self.subTest(case=case):
                done,row,trace=self.execute(case)
                self.assertEqual(done.returncode,1);self.assertEqual(row['errno'],error)
                self.assertEqual((row['control_fds_opened'],trace['writes']),(2,0))
                self.assertTrue(row['control_fds_closed'])
        for case in ('nonseekable_post_seek_error','nonseekable_post_read_error','nonseekable_short_write',
                'nonseekable_write_eintr','nonseekable_timeout','nonseekable_frozen'):
            with self.subTest(case=case):
                done,row,trace=self.execute(case)
                self.assertEqual(done.returncode,1,done.stdout+done.stderr)
                self.assertEqual(trace['writes'],1);self.assertTrue(row['control_fds_closed'])
                self.assertEqual(row['control_fds_close_attempts'],row['control_fds_opened'])
                self.assertLessEqual(row['control_fds_opened'],2048)
                self.assertLessEqual(row['samples'],501)
                if case=='nonseekable_frozen':
                    self.assertEqual(row['samples'],501);self.assertEqual(row['control_fds_opened'],1009)
                if case in ('nonseekable_timeout','nonseekable_frozen'):self.assertEqual(row['errno'],110)

    def test_pins_and_actual_fault_source_semantics(self):
        source=ACTOR.read_text()
        for digest,note in self.pins:self.assertIn(digest,source);self.assertIn(note,source)
        patch=(PROJECT/'chromium/driver-patches/0040-g17-add-one-shot-diagnostic-init-failure.patch').read_text()
        self.assertIn('return kbase_reset_gpu_test_request(data);',patch)
        self.assertIn('+\tkbase_reset_gpu(kbdev);',patch)
        self.assertIn('+\treturn kbase_reset_gpu_wait_result(kbdev);',patch)
        self.assertIn('debugfs_create_file("reset_fault", 0600,',patch)
        status=(PROJECT/'chromium/driver-patches/0039-g17-expose-readonly-reset-retirement-status.patch').read_text()
        self.assertIn('*value = retired ? 3 : 2;',status)
        self.assertIn('debugfs_create_file("reset_status", 0400,',status)

    def test_unwrapped_binary_has_no_gpu_uapi_dependency_and_refuses_missing_arguments(self):
        binary=self.root/'unwrapped'
        subprocess.run(['cc','-std=c11','-O2','-Wall','-Wextra','-Werror',str(ACTOR),*self.glib,'-o',str(binary)],check=True,timeout=60)
        done=subprocess.run([str(binary)],capture_output=True,text=True,timeout=5)
        self.assertEqual(done.returncode,2);self.assertFalse(json.loads(done.stdout)['success'])

    def test_actual_hash_reader_uses_real_glib_digest_and_rejects_mismatch_and_overflow(self):
        source=self.root/'hash-main.c'
        source.write_text('#define main fault_actor_main\n#include '+json.dumps(str(ACTOR))+r'''
#undef main
int __real_fstat(int, struct stat *);
int __wrap_fstat(int fd, struct stat *st) {
    int result=__real_fstat(fd,st);
    if (!result) st->st_uid=0;
    return result;
}
int main(int argc, char **argv) {
    if (argc!=4) return 2;
    return hash_file(argv[1],argv[2],(size_t)strtoul(argv[3],NULL,10)) ? 0 : 1;
}
''')
        binary=self.root/'hash-reader'
        subprocess.run(['cc','-std=c11','-O1','-g','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
            '-fno-pie','-no-pie',str(source),*self.glib,'-Wl,--wrap=fstat','-o',str(binary)],check=True,timeout=60)
        data=self.root/'hash-data'
        content=bytes(range(256))*40
        data.write_bytes(content);data.chmod(0o600)
        digest=hashlib.sha256(content).hexdigest()
        for expected,limit,code in ((digest,len(content),0),('0'*64,len(content),1),(digest,len(content)-1,1)):
            done=subprocess.run([str(binary),str(data),expected,str(limit)],capture_output=True,text=True,timeout=5,
                env=dict(os.environ,ASAN_OPTIONS='detect_leaks=1:abort_on_error=1',UBSAN_OPTIONS='halt_on_error=1'))
            self.assertEqual(done.returncode,code,done.stdout+done.stderr)
            self.assertNotIn('Sanitizer',done.stderr)


if __name__=='__main__':unittest.main()
