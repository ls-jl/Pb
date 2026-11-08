"""Sanitize verbatim CaptureSessions failure methods at fake Chromium/IO boundaries.

Uses the real lease/request ledgers. No engine build, hardware access or routing
ioctls; this does not qualify Chromium ABI, binaries or device behavior.
"""
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import unittest
from test_mpp_video_encoder_rates import method

ROOT = Path(__file__).resolve().parents[1]
PINNED = Path('/srv/chromium-build/research/chromium/chromium-150')


class CaptureSessionsFailureTests(unittest.TestCase):
    def test_actual_request_and_audio_completion_under_sanitizers(self):
        source = (ROOT / 'embedder/pen_capture_sessions.cc').read_text()
        fixture = Path(__file__).with_name('capture_sessions_failure_test.cc').read_text()
        methods = '\n\n'.join(method(source, signature) for signature in (
            'void CaptureSessions::Retire(',
            'void CaptureSessions::Request(',
            'void CaptureSessions::AudioReady(',
        ))
        fixture = fixture.replace('PRODUCTION_SELECT', method(
            source, 'const blink::MediaStreamDevice* Select('))
        fixture = fixture.replace('PRODUCTION_STREAM_OWNER', '\n'.join(
            method(source, signature) for signature in (
                'StreamOwner::StreamOwner(', 'StreamOwner::~StreamOwner(')))
        fixture = fixture.replace('PRODUCTION_METHODS', methods)
        with tempfile.TemporaryDirectory(prefix='pen-capture-failure-') as directory:
            source_path = Path(directory) / 'test.cc'
            binary = Path(directory) / 'test'
            source_path.write_text(fixture)
            subprocess.run([
                *shlex.split(os.environ.get('CXX', 'c++')), '-std=c++20',
                '-O1', '-g', '-Wall', '-Wextra', '-Werror', '-UNDEBUG',
                '-fsanitize=address,undefined', '-fno-sanitize-recover=all',
                '-fno-omit-frame-pointer', '-fno-pie', '-no-pie',
                '-I' + str(ROOT / 'embedder'), str(source_path),
                str(ROOT / 'embedder/pen_capture_device_state.cc'),
                '-o', str(binary),
            ], check=True, timeout=60)
            subprocess.run([str(binary)], check=True, timeout=15,
                env=dict(os.environ, ASAN_OPTIONS='detect_leaks=1:halt_on_error=1',
                         UBSAN_OPTIONS='halt_on_error=1:print_stacktrace=1'))

    def test_pinned_audio_start_failure_maps_to_not_readable(self):
        if not PINNED.is_dir():
            self.skipTest('Fixed Chromium checkout unavailable; mapping unverified')
        mojom = (PINNED / 'third_party/blink/public/mojom/mediastream/media_stream.mojom').read_text()
        self.assertRegex(mojom, r'\bTRACK_START_FAILURE_AUDIO\s*=\s*10\s*,')
        source = (PINNED / 'third_party/blink/renderer/modules/mediastream/user_media_request.cc').read_text()
        mapping = re.search(
            r'case Result::TRACK_START_FAILURE_AUDIO:(.*?)\bbreak;', source, re.S)
        self.assertIsNotNone(mapping)
        self.assertIn('DOMExceptionCode::kNotReadableError', mapping[1])
        self.assertNotIn('kNotAllowedError', mapping[1])


if __name__ == '__main__':
    unittest.main()
