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
/* Diagnose playback negotiation only; never capture, play or change volume. */
#define _GNU_SOURCE
#include <alsa/asoundlib.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <sys/resource.h>

static unsigned int number(const char* text, unsigned int maximum)
{
    char* end;
    errno = 0;
    unsigned long value = strtoul(text, &end, 10);
    if (errno || !*text || *end || !value || value > maximum) return 0;
    return (unsigned int)value;
}

int main(int argc, char** argv)
{
    if (argc != 4) return 2;
    unsigned int rate = number(argv[1], 192000);
    unsigned int channels = number(argv[2], 8);
    unsigned int latency = number(argv[3], 500000);
    if (!rate || !channels || !latency) return 2;
    struct rlimit core = {0, 0};
    if (setrlimit(RLIMIT_CORE, &core)) return 2;
    printf("probe rate=%u channels=%u latency_us=%u library=%s\n",
        rate, channels, latency, snd_asoundlib_version());
    fflush(stdout);
    snd_pcm_t* pcm = NULL;
    int result = snd_pcm_open(&pcm, "default", SND_PCM_STREAM_PLAYBACK, SND_PCM_NONBLOCK);
    if (result >= 0) {
        result = snd_pcm_set_params(pcm, SND_PCM_FORMAT_S16_LE,
            SND_PCM_ACCESS_RW_INTERLEAVED, channels, rate, 1, latency);
        printf("set_params result=%d error=%s state=%s\n", result,
            snd_strerror(result), snd_pcm_state_name(snd_pcm_state(pcm)));
        snd_pcm_close(pcm);
    } else printf("open result=%d error=%s\n", result, snd_strerror(result));
    return result < 0 ? 1 : 0;
}
