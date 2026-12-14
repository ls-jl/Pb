# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Opt-in, bounded upstream audio-clock evidence; never a playback workaround."""
import hashlib
import json
import math
import os
from memory_trace import read_trace_stream


STAGES = (
    'WebRtcAudioRenderer::Render',
    'WebRtcAudioDeviceImpl::RenderData',
    'ChannelReceive::GetAudioFrameWithInfo',
    'PeerConnectionRemoteAudioSource::OnData',
    'MediaStreamAudioSourceHandler::Process',
    'WebAudioMediaStreamAudioSink::OnData',
    'WebAudioMediaStreamAudioSink::ProvideInput',
)


def summarize_audio_clock(data):
    trace = json.loads(data)
    assert isinstance(trace, dict) and isinstance(trace.get('traceEvents'), list)
    counts = {name: {} for name in STAGES}
    for event in trace['traceEvents']:
        if not isinstance(event, dict) or event.get('name') not in counts:
            continue
        # Count starts, not both halves of a BEGIN/END pair. Perfetto JSON may
        # export a completed slice as X instead of B/E.
        if event.get('ph') not in ('B', 'X'):
            continue
        pid = event.get('pid')
        timestamp = event.get('ts')
        assert type(pid) is int and pid > 0
        assert type(timestamp) in (int, float) and math.isfinite(timestamp) and timestamp >= 0
        row = counts[event['name']]
        row[str(pid)] = row.get(str(pid), 0) + 1
    return {'stages': {name: {'starts': sum(rows.values()), 'by_pid': rows}
                       for name, rows in counts.items()},
            'limits': ['Missing slices are not independently proof of missing execution.',
                       'Compare a same-build successful graph with the same categories.',
                       'These traced functional trials are not performance samples.']}


class AudioClockTrace:
    def __init__(self, browser, path):
        self.browser = browser
        self.path = path
        self.active = False
        self.receipt = None
        try:
            assert path.parent.is_dir() and not path.exists() and not path.is_symlink()
            browser.call('Tracing.start', {
                'transferMode': 'ReturnAsStream', 'streamFormat': 'json',
                'traceConfig': {'recordMode': 'recordUntilFull', 'traceBufferSizeInKb': 4096,
                    'enableSampling': False, 'enableSystrace': False,
                    'includedCategories': ['audio', 'webrtc', 'disabled-by-default-mediastream',
                                           'disabled-by-default-webaudio.audionode'],
                    'excludedCategories': ['*']}})
            self.active = True
        except BaseException:
            browser.close()
            raise

    def finish(self):
        assert self.active and self.receipt is None
        try:
            # CDP may omit traceFormat for the default JSON stream. Validate
            # the actual JSON payload instead of requiring the optional field.
            data = read_trace_stream(self.browser, limit=16*1024*1024)
            summary = summarize_audio_clock(data)
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, 'wb') as stream:
                stream.write(data)
            self.receipt = dict(summary, file=self.path.name, bytes=len(data),
                sha256=hashlib.sha256(data).hexdigest(), buffer_kib=4096,
                data_loss=False, no_network_bodies=True, no_js_sampling=True)
            return self.receipt
        finally:
            self.active = False
            self.browser.close()

    def close(self):
        if not self.active:
            return
        try:
            self.browser.call('Tracing.end')
        finally:
            self.active = False
            self.browser.close()
