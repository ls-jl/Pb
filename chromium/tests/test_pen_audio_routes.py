"""Focused ASan/UBSan tests of the native output-policy and D-Bus discovery."""
import os
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path(os.environ.get(
    'CHROMIUM_SOURCE', '/srv/chromium-build/research/chromium/chromium-150'))
ENGINE_METHODS = {
    'media/audio/alsa/alsa_output.cc': (
        'bool AlsaPcmOutputStream::SetPenDevice(',
        'bool AlsaPcmOutputStream::DropPenDevice(',
        'void AlsaPcmOutputStream::WritePacket('),
    'media/audio/alsa/audio_manager_alsa.cc': (
        'bool ValidPenBluetoothAddress(', 'bool AudioManagerAlsa::ConfigurePenOutput(',
        'void AudioManagerAlsa::PenOutputFailed('),
}


def run(*args, **kwargs):
    subprocess.run(args, check=True, timeout=60, **kwargs)


def extract_engine(work):
    """Compile actual patched writer/reopen functions against a recording PCM."""
    revision = json.loads((ROOT / 'chromium/sources.json').read_text())['chromium']['revision']
    for relative in ENGINE_METHODS:
        dest = work / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(subprocess.check_output(
            ['git', '-C', str(SOURCE), 'show', revision + ':' + relative],
            env=dict(os.environ, GIT_NO_LAZY_FETCH='1')))
    patches = ROOT / 'chromium/patches'
    for patch in (patches / 'series').read_text().splitlines():
        run('git', 'apply', *('--include=' + file for file in ENGINE_METHODS),
            str(patches / patch), cwd=work)
    extracted = []
    for file, signatures in ENGINE_METHODS.items():
        text = (work / file).read_text()
        for signature in signatures:
            start = text.index(signature)
            extracted.append(text[start:text.index('\n}', start) + 2])
    (work / 'pen_audio_pcm_guard.inc').write_text('\n\n'.join(extracted))


with tempfile.TemporaryDirectory(prefix='pen-bluetooth-') as directory:
    work = Path(directory)
    cc = [os.environ.get('HOST_CXX', 'c++'), '-std=c++20', '-O1', '-g',
          '-Wall', '-Wextra', '-Werror', '-fsanitize=address,undefined',
          '-fno-pie', '-no-pie']
    clean = dict(os.environ, ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',
                 UBSAN_OPTIONS='halt_on_error=1')
    run(*cc, '-I' + str(ROOT / 'chromium/embedder'),
        str(ROOT / 'chromium/embedder/pen_audio_route_state.cc'),
        str(ROOT / 'chromium/tests/pen_audio_routes_test.cc'),
        '-o', str(work / 'route-state'))
    run(str(work / 'route-state'), env=clean)
    (work / 'pen_browser').symlink_to(ROOT / 'chromium/embedder', target_is_directory=True)
    (work / 'include').mkdir()
    for name in ('pen-capture-host.h', 'pen-host-scene-wire.h'):
        (work / 'include' / name).symlink_to(ROOT / 'chromium/shared' / name)
    # Put the two shared headers on the overlay include path without changing the checkout.
    (work / 'staged').mkdir()
    (work / 'staged/pen_browser').symlink_to(work / 'include', target_is_directory=True)
    flags = subprocess.check_output(
        ['pkg-config', '--cflags', '--libs', 'gio-2.0'], text=True).split()
    run(*cc, '-I' + str(work), '-I' + str(work / 'staged'), '-I' + str(ROOT / 'chromium/embedder'),
        str(ROOT / 'chromium/embedder/pen_bluetooth_devices.cc'),
        str(ROOT / 'chromium/tests/pen_bluetooth_devices_test.cc'),
        *flags, '-o', str(work / 'bluez'))
    run(str(work / 'bluez'), env=clean)
    if SOURCE.is_dir():
        extract_engine(work)
        run(*cc, '-I' + str(work), str(ROOT / 'chromium/tests/pen_audio_pcm_guard_test.cc'),
            '-o', str(work / 'pcm-guard'))
        run(str(work / 'pcm-guard'), env=clean)
        print('Patched ALSA write and stream-wide guard ASan/UBSan passed')
    else:
        print('SKIP patched ALSA writer fixture: set CHROMIUM_SOURCE to the pinned checkout')
print('Production A2DP policy and BlueZ/BlueALSA discovery ASan/UBSan passed')
