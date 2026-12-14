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
/* Configure an explicitly selected PCM, then close; never start or read it. */
#define _GNU_SOURCE
#include <alsa/asoundlib.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/resource.h>
#include <unistd.h>

static unsigned long number(const char* text, unsigned long maximum)
{
    char* end;
    errno = 0;
    unsigned long value = strtoul(text, &end, 10);
    return errno || !*text || *end || !value || value > maximum ? 0 : value;
}

int main(int argc, char** argv)
{
    unsigned int card, device;
    int consumed = 0;
    if (argc != 5 || sscanf(argv[1], "plughw:%u,%u%n", &card, &device, &consumed) != 2 ||
        argv[1][consumed] || card > 31 || device > 31) return 2;
    snd_pcm_uframes_t buffer = number(argv[2], 65536);
    snd_pcm_uframes_t period = number(argv[3], 8192);
    if (!buffer || !period || (strcmp(argv[4], "buffer-first") && strcmp(argv[4], "period-first"))) return 2;
    struct rlimit core = {0, 0};
    if (setrlimit(RLIMIT_CORE, &core)) return 2;
    alarm(10);
    printf("library=%s device=%s buffer=%lu period=%lu order=%s no_read=1 no_start=1\n",
        snd_asoundlib_version(), argv[1], buffer, period, argv[4]);
    snd_pcm_t* pcm = NULL;
    int result = snd_pcm_open(&pcm, argv[1], SND_PCM_STREAM_CAPTURE, SND_PCM_NONBLOCK);
    if (result < 0) { printf("open=%d\n", result); return 1; }
    snd_pcm_hw_params_t* params;
    snd_pcm_hw_params_alloca(&params);
#define STEP(call) do { result = (call); printf("%s=%d buffer=%lu period=%lu\n", #call, result, buffer, period); if (result < 0) goto done; } while (0)
    STEP(snd_pcm_hw_params_any(pcm, params));
    STEP(snd_pcm_hw_params_set_rate_resample(pcm, params, 1));
    STEP(snd_pcm_hw_params_set_access(pcm, params, SND_PCM_ACCESS_RW_INTERLEAVED));
    STEP(snd_pcm_hw_params_set_format(pcm, params, SND_PCM_FORMAT_S16_LE));
    STEP(snd_pcm_hw_params_set_channels(pcm, params, 2));
    unsigned int rate = 48000;
    STEP(snd_pcm_hw_params_set_rate_near(pcm, params, &rate, NULL));
    int direction = 0;
    if (!strcmp(argv[4], "buffer-first")) {
        STEP(snd_pcm_hw_params_set_buffer_size_near(pcm, params, &buffer));
        STEP(snd_pcm_hw_params_set_period_size_near(pcm, params, &period, &direction));
    } else {
        STEP(snd_pcm_hw_params_set_period_size_near(pcm, params, &period, &direction));
        STEP(snd_pcm_hw_params_set_buffer_size_near(pcm, params, &buffer));
    }
    STEP(snd_pcm_hw_params(pcm, params));
    STEP(snd_pcm_get_params(pcm, &buffer, &period));
    printf("configured_rate=%u buffer=%lu period=%lu state=%s\n", rate, buffer, period,
        snd_pcm_state_name(snd_pcm_state(pcm)));
done:
    {
        int closed = snd_pcm_close(pcm);
        printf("close=%d\n", closed);
        return result < 0 || closed < 0 ? 1 : 0;
    }
}
