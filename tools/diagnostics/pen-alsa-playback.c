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
/* Finite synthetic output only: no capture, volume changes or firmware edits. */
#define _GNU_SOURCE
#include <alsa/asoundlib.h>
#include <errno.h>
#include <math.h>
#include <signal.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/resource.h>
#include <time.h>
#include <unistd.h>

static volatile sig_atomic_t stopped;
static void stop_output(int value) { (void)value; stopped = 1; }

static void report_route(const char *stage)
{
    snd_ctl_t *control = NULL;
    if (snd_ctl_open(&control, "hw:0", SND_CTL_NONBLOCK) < 0) return;
    snd_ctl_elem_id_t *id;
    snd_ctl_elem_value_t *value;
    snd_ctl_elem_id_alloca(&id);
    snd_ctl_elem_value_alloca(&value);
    snd_ctl_elem_id_set_interface(id, SND_CTL_ELEM_IFACE_MIXER);
    snd_ctl_elem_id_set_name(id, "Playback Path");
    snd_ctl_elem_value_set_id(value, id);
    if (snd_ctl_elem_read(control, value) >= 0)
        printf("SYNTHETIC_ROUTE stage=%s path=%u\n", stage,
            snd_ctl_elem_value_get_enumerated(value, 0));
    snd_ctl_close(control);
}

int main(int argc, char **argv)
{
    if (argc != 2 || (strcmp(argv[1], "tone") && strcmp(argv[1], "silence"))) return 2;
    struct rlimit core = {0, 0};
    if (setrlimit(RLIMIT_CORE, &core)) return 2;
    struct sigaction action;
    memset(&action, 0, sizeof(action)); action.sa_handler = stop_output;
    sigemptyset(&action.sa_mask);
    if (sigaction(SIGTERM, &action, NULL) || sigaction(SIGALRM, &action, NULL)) return 2;
    alarm(4);
    snd_pcm_t *pcm = NULL;
    int code = snd_pcm_open(&pcm, "default", SND_PCM_STREAM_PLAYBACK, SND_PCM_NONBLOCK);
    const char *stage = "open";
    snd_pcm_uframes_t buffer = 0, period = 0;
    if (code >= 0) { stage = "parameters"; code = snd_pcm_set_params(pcm,
        SND_PCM_FORMAT_S16_LE, SND_PCM_ACCESS_RW_INTERLEAVED, 2, 48000, 1, 40000); }
    if (code >= 0) { stage = "buffer"; code = snd_pcm_get_params(pcm, &buffer, &period); }
    if (code >= 0) { stage = "drop"; code = snd_pcm_drop(pcm); }
    if (code >= 0) { stage = "prepare"; code = snd_pcm_prepare(pcm); }
    if (code >= 0) report_route("prepared");
    size_t written = 0, recovered = 0;
    int16_t samples[960 * 2];
    while (code >= 0 && !stopped && written < 48000) {
        size_t count = 48000 - written;
        if (count > 960) count = 960;
        for (size_t i = 0; i < count; ++i) {
            int16_t value = !strcmp(argv[1], "tone") ?
                (int16_t)(655.0 * sin(6.283185307179586 * 660 * (written + i) / 48000)) : 0;
            samples[i * 2] = samples[i * 2 + 1] = value;
        }
        stage = "write";
        snd_pcm_sframes_t result = snd_pcm_writei(pcm, samples, count);
        if (result == -EAGAIN || result == -EINTR || !result) {
            struct timespec wait = {0, 5000000}; nanosleep(&wait, NULL); continue;
        }
        if (result < 0) {
            code = snd_pcm_recover(pcm, (int)result, 1); ++recovered; continue;
        }
        if ((size_t)result > count) { code = -EIO; break; }
        if (!written) report_route("first-write");
        written += (size_t)result;
    }
    snd_pcm_sframes_t delay = 0;
    if (code >= 0 && !stopped && written == 48000) {
        stage = "drain";
        while (!stopped) {
            code = snd_pcm_drain(pcm);
            if (code != -EAGAIN && code != -EINTR) break;
            struct timespec wait = {0, 5000000}; nanosleep(&wait, NULL);
        }
    }
    if (pcm) {
        snd_pcm_delay(pcm, &delay);
        snd_pcm_drop(pcm);
        int result = snd_pcm_close(pcm);
        if (code >= 0 && result < 0) code = result;
    }
    alarm(0);
    report_route("closed");
    printf("SYNTHETIC_ALSA library=%s frames=%zu buffer=%lu period=%lu recovered=%zu stage=%s code=%d interrupted=%d delay=%ld\n",
        snd_asoundlib_version(), written, (unsigned long)buffer, (unsigned long)period,
        recovered, stage, code, (int)stopped, (long)delay);
    return code < 0 || stopped || written != 48000;
}
