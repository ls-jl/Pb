#!/usr/bin/env python3
"""Bounded first-SKU test of the actual 8450 package and native supervisor."""
import argparse
import hashlib
import json
import ipaddress
from pathlib import Path
import shlex
import re
import subprocess
import sys
import time
import zipfile
from urllib.parse import parse_qs, urlparse
from native_session_readiness import presented_identity
from native_process_sample import device_fd_present, stat_identity
from native_app_registry import fresh_test_home
from remote_shell import checked_shell
from miniapp_rotation_trial import verify_capture_tool

APP = '8001779591038450'
PROJECT = Path(__file__).resolve().parents[2]
PKG = '/userdisk/secondary/miniapp/data/mini_app/pkg/' + APP
WORK = PKG + '/data/browser/chromium'
parser = argparse.ArgumentParser()
parser.add_argument('--serial', required=True)
parser.add_argument('--archive', type=Path, required=True)
parser.add_argument('--output', type=Path, required=True)
parser.add_argument('--capture-tool',type=Path,
    default=Path('/srv/wpe-build/chromium-pen/platform-stage/pen-drm-capture'),
    help='Capture ELF must match this AMR platform manifest before device mutation')
parser.add_argument('--touch-actions', action='store_true', help='Read-only CDP plus physical evdev trials on the first SKU')
parser.add_argument('--fresh-keyboard-probe', action='store_true', help='Temporarily move only this test app capability record; restore after trial')
parser.add_argument('--gesture-actions', action='store_true', help='Triple pair, interrupted quiet period and Web Fullscreen')
parser.add_argument('--gpu-actions', action='store_true', help='Native GPU presentation, real mappings and local WebGL; no live sites')
parser.add_argument('--gpu-restart-actions', action='store_true', help='Toggle actual Appearance GPU switch off/on in one native session')
parser.add_argument('--rounds', type=int, choices=range(1,11), default=2)
parser.add_argument('--keyboard-cycles',type=int,default=0,help='Physical cancel/confirm cycles on the focused fixture field (maximum 20)')
parser.add_argument('--iframe-actions',action='store_true',help='Require an actual cross-site OOPIF and native focused-field editing')
parser.add_argument('--keyboard-delete',action='store_true',help='Physically backspace the fixture text to empty and confirm')
parser.add_argument('--keyboard-chinese',action='store_true',help='Physical first-SKU pinyin candidate selection; requires prior empty-text check')
parser.add_argument('--media-actions',choices=('local','webrtc'),help='Read-only local media/DataChannel checks after a physical playback tap')
parser.add_argument('--hevc-actions',action='store_true',help='Explicit local Main8 WebCodecs/MP4/MSE; reject Main10 and never claim HEVC encoding')
parser.add_argument('--hevc-rtc-host-tools',type=Path,help='After HEVC decode checks, run the independent native HEVC/Opus/DataChannel sender')
parser.add_argument('--hevc-rtc-audio-graph',choices=('element','web-audio'),help='Explicit independent RTC audio graph; default is combined AV element')
parser.add_argument('--hevc-rtc-audio-trace',action='store_true',help='Explicit bounded upstream audio-clock trace; not a performance sample')
parser.add_argument('--hevc-rtc-audio-close',action='store_true',help='Retain a source node while closing the real AudioContext; measured CPU X7 or scoped Mali Y07')
parser.add_argument('--hevc-rtc-audio-cycle',action='store_true',help='Suspend/resume the retained context before closing; requires the close check')
parser.add_argument('--clean-cpu-actions',action='store_true',help='Actual clean CPU capabilities/maps and local software H264, even with GPU preference auto')
parser.add_argument('--cpu-vpu-actions',action='store_true',help='Explicit CPU composition plus independent MPP shared-memory H264, without Mali mappings')
parser.add_argument('--cpu-vpu-rtc-actions',action='store_true',help='Explicit blob-free CPU/VPU receive-only WebRTC and DataChannel trial')
parser.add_argument('--cpu-vpu-clean',action='store_true',help='Require the blob-free CPU/VPU distribution, including with GPU preference auto')
parser.add_argument('--cpu-vpu-timing',action='store_true',help='Require two completed native CPU copy timing windows')
parser.add_argument('--cpu-vpu-ram-shm',action='store_true',help='Require actual RAM-backed Chromium shared mappings in the timing trial')
parser.add_argument('--cpu-vpu-cacheable',choices=('on','off'),help='Require the declared and actual cacheable-output request for A/B')
parser.add_argument('--media-fixture-directory',type=Path,help='Own a two-file fixture HTTP server for the entire media trial')
parser.add_argument('--mpp-actions',action='store_true',help='Require real MPP local/WebRTC decode, not software fallback')
parser.add_argument('--volume-actions',action='store_true',help='Explicit low system-volume GUI trial during receive-only RTC; restore the initial mute state')
parser.add_argument('--audio-mixer-actions',action='store_true',help='Require actual shared ALSA output for simultaneous RTC and WebAudio sinks')
parser.add_argument('--media-color-actions',action='store_true',help='One bounded source/decoded pixel and VideoFrame metadata sample')
parser.add_argument('--media-transition-actions',action='store_true',help='Explicit local B-frame pause, seek, EOS, replay and source reload')
parser.add_argument('--mse-actions',action='store_true',help='Explicit local MediaSource adaptive H264 fixture, no live site')
parser.add_argument('--mse-codec',choices=('h264','hevc'),help='Explicit adaptive MSE codec; default H264')
parser.add_argument('--cpu-vpu-mse-actions',action='store_true',help='Explicit blob-free CPU/VPU MSE, including representation pixel checks')
parser.add_argument('--mse-cycles',type=int,choices=(1,10),default=1,help='Explicit ten-cycle adaptive source/seek/release resource trial')
parser.add_argument('--profile-actions',action='store_true',help='Physical native Profile/Guest controls and isolated fixture data')
parser.add_argument('--profile-input-observation',action='store_true',help='Explicit first-SKU Profile/menu and public system-keyboard screenshots; diagnostic timing only')
parser.add_argument('--profile-transition-actions',action='store_true',help='Two native Profile taps while a fresh suite-owned DB writer lock delays the first commit')
parser.add_argument('--profile-mode-failure-actions',action='store_true',help='Profile selection with an unwritable obsolete profile-mode sidecar')
parser.add_argument('--profile-home-actions',choices=('released','held'),help='Home during an actual pending Profile write, releasing or retaining the owned writer lock')
parser.add_argument('--profile-renderer-crash-actions',action='store_true',help='Owned renderer loss while a Profile write waits on the suite-owned writer lock')
parser.add_argument('--privacy-actions',action='store_true',help='Native Cookie accept/never and current-Profile site clear without touching the other Profile')
parser.add_argument('--privacy-cache-actions',action='store_true',help='Real loopback secure-context SW/CacheStorage and cross-site Cookie request checks')
parser.add_argument('--capture-denial-actions',action='store_true',help='Physical secure-context microphone/camera/screen refusals, without capture data')
parser.add_argument('--capture-consent-actions',action='store_true',help='Native consent-only probe: no physical device access even after Allow')
parser.add_argument('--capture-audio-actions',action='store_true',help='Explicit bounded MEB PDM capture and native foreground/stop lifecycle; no audio saved')
parser.add_argument('--capture-audio-browser-loss',action='store_true',help='Explicit owned browser loss with a live PCM; require supervisor route recovery, not orderly Home')
parser.add_argument('--capture-camera-actions',action='store_true',help='Bounded MEB current-format camera, native consent/Stop/foreground/Home; never save pixels')
parser.add_argument('--capture-av-actions',action='store_true',help='Joint MEB camera/PDM tracks, independent stop and service-loss ownership; no media retained')
parser.add_argument('--capture-frame-actions',action='store_true',help='Explicit MEB parent microphone/OOPIF camera ownership; real sources, no media retained')
parser.add_argument('--capture-source',choices=('diagnostic','system'),default='diagnostic',help='Require runtime discovery instead of provisioning test-only capture device files')
parser.add_argument('--capture-encode-actions',action='store_true',help='Explicit AV subtrial: bounded RAM-only recording and loopback RTC using real capture')
parser.add_argument('--capture-rtc-soak-seconds',type=int,choices=(0,60,900),default=0,help='Opt-in measured Y07 GPU H264 real-source loopback continuity/resource window')
parser.add_argument('--capture-rtc-gpu-loss-actions',action='store_true',help='Explicit single owned GPU-service loss during measured Y07 native H264 real capture; no kernel fault')
parser.add_argument('--capture-rtc-object-checks',action='store_true',help='Explicit DMA-BUF identity and released-phase evidence; does not relax the soak gate')
parser.add_argument('--capture-rtc-release-checks',action='store_true',help='Explicit v2 acceptance: sustained active floor and mandatory released-object/resource comparison')
parser.add_argument('--capture-rtc-heap-checks',action='store_true',help='Explicit read-only Renderer heap/DOM counters; no GC, heap snapshots or memory-policy change')
parser.add_argument('--capture-rtc-allocator-trace',action='store_true',help='Explicit four-point, capped native allocator counters; diagnostic overhead, no GC')
parser.add_argument('--capture-rtc-native-sampling',action='store_true',help='Explicit bounded live native allocation stacks; not a performance sample')
parser.add_argument('--capture-rtc-gc-diagnostic',action='store_true',help='One explicit collection only after native capture Stop; isolated 60s attribution, never an ordinary policy')
parser.add_argument('--capture-hw-encoder-actions',action='store_true',help='Require actual native H264 encoding plus bounded WebCodecs checks')
parser.add_argument('--capture-gpu-actions',action='store_true',help='Require Mali composition/WebGL around hardware encoding or measured Y07 system-AV lifecycle')
parser.add_argument('--capture-auto-finalize-actions',action='store_true',help='Recording must finalize on native source-end without page recorder.stop()')
parser.add_argument('--capture-paused-finalize-actions',action='store_true',help='Require native source-end finalization while the recorder is paused')
parser.add_argument('--capture-native-tests-dir',type=Path,help='Explicit native factory/delegate diagnostics, including a read-only fixed-source query')
parser.add_argument('--capture-device-profile','--device-profile',dest='capture_device_profile',choices=('meb','y07','y02'),default='meb',help='Explicit measured topology; Y02 admits isolated CPU/VPU HEVC or system joint-AV lifecycle')
parser.add_argument('--capture-host-diagnostics',action='store_true',help='Independent bounded native observer of capture authority files; does not grant capture')
parser.add_argument('--migration-actions',action='store_true',help='First-use WPE metadata import, local page only, actual Tabs and read-only post-Home audit')
parser.add_argument('--settings-actions',action='store_true',help='Native theme/language/zoom/font controls, header observation and legacy zoom re-entry')
parser.add_argument('--web-settings-actions',action='store_true',help='Observe real JavaScript, autoplay and popup behavior after native settings changes')
parser.add_argument('--startup-actions',action='store_true',help='Native startup/search editor and ordinary restore behavior; explicit terminal peer, not system IME acceptance')
parser.add_argument('--startup-fixture-url',default='',help='Owned local fixture for a package with no explicit startup navigation')
parser.add_argument('--performance-actions',action='store_true',help='Native 30Hz scroll with MiniApp active, resource and completed KMS observations')
parser.add_argument('--performance-sampling',choices=('full','edges','paired'),default='full',help='Paired uses six predetermined AB/BA/AB rounds; edges never claims active PSS/CPU')
parser.add_argument('--performance-trace',action='store_true',help='Explicit bounded native stage trace; requires edges sampling and manual fixture')
parser.add_argument('--latency-actions',action='store_true',help='Physical configured evdev taps/drags to trusted DOM listeners and RAF; not scanout latency')
parser.add_argument('--ime-controls-actions',action='store_true',help='Natural system keyboard on password, textarea, contenteditable and closed Shadow DOM')
parser.add_argument('--ime-literal-actions',action='store_true',help='Natural unchanged global confirmation of JSON-shaped field text')
parser.add_argument('--ime-home-actions',action='store_true',help='Home with the real global keyboard still active, then fresh-session input and old-session rejection')
parser.add_argument('--ime-home-key',action='store_true',help='Use the verified first-SKU adc-keys KEY_HOME instead of starting the Home app')
parser.add_argument('--ime-backend',choices=('global','textarea','auto'),default='global',help='Explicit first-SKU backend discovery; does not certify another firmware')
parser.add_argument('--ime-limits-actions',action='store_true',help='Natural IME over an HTML maxlength boundary')
parser.add_argument('--ime-limits-iframe-actions',action='store_true',help='Repeat maxlength cases in a real cross-site OOPIF')
parser.add_argument('--ime-focus-actions',action='store_true',help='Natural first-SKU/global keyboard with replaced/removed focused controls and old replies')
parser.add_argument('--renderer-crash-actions',action='store_true',help='Owned renderer loss with an active native IME, manual native Retry/Home and old-response isolation')
parser.add_argument('--renderer-abort-actions',action='store_true',help='Also pause an owned recovery navigation and physically stop it before retrying')
parser.add_argument('--ime-child-crash-actions',action='store_true',help='Terminate only the owned cross-site child renderer while the real system IME is open')
parser.add_argument('--ime-preview-cancel-actions',action='store_true',help='Explicit incremental protocol peer then natural Cancel; verify the separately selected contract')
parser.add_argument('--ime-preview-cancel-expect',choices=('restore','keep'),default='',help='Explicit cancellation contract for the diagnostic preview trial; never changes production behavior')
parser.add_argument('--stale-keyboard-actions',action='store_true',help='Negative file-protocol peer during a real focused IME request')
parser.add_argument('--library-actions',action='store_true',help='Native history/bookmark controls, pagination and eight logical tabs')
parser.add_argument('--dialog-actions',action='store_true',help='Physical native alert/confirm/prompt, natural IME, navigation and Home; no Page.enable handler')
parser.add_argument('--dialog-extended-actions',action='store_true',help='Also require native before-unload and actual cross-site iframe dialog ownership')
parser.add_argument('--tab-departure-actions',action='store_true',help='Native logical-tab create/select/close before-unload decisions and Home cancellation')
parser.add_argument('--library-fixture-url',default='',help='Local library fixture, without an explicit browser startup navigation')
parser.add_argument('--storage-actions',action='store_true',help='Trusted Cookie/LocalStorage/IndexedDB writes and immediate Home re-entry (up to 10 rounds)')
parser.add_argument('--host-resource-actions',action='store_true',help='Read-only MiniApp smaps/FDs after ten Home exits and passive cleanup waits')
parser.add_argument('--require-orderly-stop',action='store_true',help='Require native normal-exit and storage-callback receipts rather than termination fallback')
parser.add_argument('--power-actions',action='store_true',help='Native overflow power, controlled exit 74 and storage callbacks')
parser.add_argument('--flush-timeout-actions',action='store_true',help='Pause only the owned NetworkService during final power exit to verify bounded flush failure 76')
args = parser.parse_args()
if args.capture_device_profile=='y02':
    assert args.serial=='MEA2300009007113','Y02 requires the recorded physical serial'
    y02_playback=args.hevc_actions and not args.hevc_rtc_host_tools
    y02_av=args.capture_av_actions and args.capture_source=='system' and not any((
        args.capture_encode_actions,args.capture_frame_actions,args.capture_gpu_actions,args.capture_native_tests_dir,
        args.capture_host_diagnostics))
    assert args.touch_actions and args.rounds==1 and args.require_orderly_stop and not args.gpu_actions and \
        (y02_playback or y02_av), 'Y02 admits only isolated CPU/VPU HEVC playback or system AV lifecycle'
assert not args.profile_input_observation or (args.profile_actions and args.touch_actions and args.rounds==2 and
    not args.gpu_actions and args.capture_device_profile=='meb'), 'Profile input observation requires the isolated first-SKU CPU Profile trial'
assert not args.ime_literal_actions or (args.ime_controls_actions and args.ime_backend=='global' and args.rounds==1 and
    not any((args.ime_home_actions,args.renderer_crash_actions,args.ime_child_crash_actions,args.ime_focus_actions,
             args.ime_limits_actions,args.ime_preview_cancel_actions,args.stale_keyboard_actions)))
assert not args.ime_home_key or args.ime_home_actions
assert not args.ime_home_actions or (args.ime_controls_actions and args.ime_backend=='global' and args.rounds==2 and
    not any((args.renderer_crash_actions,args.ime_child_crash_actions,args.ime_focus_actions,args.ime_limits_actions,
        args.ime_preview_cancel_actions,args.stale_keyboard_actions)))
assert not args.renderer_abort_actions or args.renderer_crash_actions
assert not args.ime_child_crash_actions or (args.ime_controls_actions and args.ime_backend=='global' and args.rounds==1 and
    not any((args.renderer_crash_actions,args.ime_focus_actions,args.ime_limits_actions,args.ime_preview_cancel_actions,args.stale_keyboard_actions)))
assert not args.renderer_crash_actions or (args.ime_controls_actions and args.ime_backend=='global' and args.rounds==1 and
    not any((args.ime_focus_actions,args.ime_limits_actions,args.ime_preview_cancel_actions,args.stale_keyboard_actions)))
assert not args.dialog_extended_actions or args.dialog_actions
assert not args.tab_departure_actions or (args.dialog_actions and not args.dialog_extended_actions)
assert not args.dialog_actions or (args.touch_actions and args.rounds==1 and args.media_fixture_directory and not any((
    args.profile_actions,args.migration_actions,args.settings_actions,args.storage_actions,args.startup_actions,args.media_actions,
    args.gpu_actions,args.gesture_actions,args.keyboard_cycles,args.fresh_keyboard_probe,args.gpu_restart_actions,args.latency_actions,
    args.performance_actions,args.ime_controls_actions,args.library_actions,args.capture_denial_actions,args.profile_transition_actions)))
assert not args.cpu_vpu_mse_actions or (args.mse_actions and args.touch_actions and
    not any((args.gpu_actions,args.cpu_vpu_actions,args.cpu_vpu_rtc_actions,args.clean_cpu_actions)))
assert not args.audio_mixer_actions or ((args.cpu_vpu_rtc_actions or args.gpu_actions) and args.volume_actions and args.media_actions=='webrtc')
assert not args.cpu_vpu_rtc_actions or (args.media_actions=='webrtc' and args.mpp_actions and args.media_color_actions and
    args.touch_actions and args.rounds==1 and args.media_fixture_directory and
    not any((args.gpu_actions,args.cpu_vpu_actions,args.clean_cpu_actions)))
assert not args.cpu_vpu_clean or (args.cpu_vpu_actions and args.cpu_vpu_timing and args.cpu_vpu_ram_shm)
assert not args.cpu_vpu_timing or args.cpu_vpu_actions
assert not args.cpu_vpu_ram_shm or args.cpu_vpu_timing
assert not args.cpu_vpu_cacheable or (args.cpu_vpu_timing and args.cpu_vpu_ram_shm)
assert not args.cpu_vpu_actions or (args.media_actions=='local' and args.mpp_actions and not args.gpu_actions and
    not args.clean_cpu_actions and args.media_color_actions and args.rounds==1 and args.media_fixture_directory)
assert args.mse_cycles==1 or args.mse_actions
assert not args.mse_codec or args.mse_actions,'MSE codec requires the isolated adaptive playback trial'
assert not args.media_transition_actions or (args.media_actions=='local' and args.mpp_actions and args.gpu_actions and
    args.media_fixture_directory and args.rounds==1 and not args.media_color_actions and not args.volume_actions)
assert not args.mse_actions or (args.media_actions=='local' and args.mpp_actions and (args.gpu_actions or args.cpu_vpu_mse_actions) and
    args.media_fixture_directory and args.rounds==1 and not any((args.media_color_actions,args.volume_actions,args.media_transition_actions)))
assert not args.profile_mode_failure_actions or args.profile_transition_actions
assert not args.profile_renderer_crash_actions or (args.profile_transition_actions and not args.profile_mode_failure_actions and not args.profile_home_actions)
assert not args.profile_home_actions or (args.profile_transition_actions and not args.profile_mode_failure_actions)
assert not args.profile_transition_actions or (args.touch_actions and args.media_fixture_directory and args.rounds==1 and
    (not args.gpu_actions or args.profile_renderer_crash_actions) and
    not any((args.profile_actions,args.migration_actions,args.settings_actions,args.storage_actions,args.startup_actions,args.media_actions,args.gesture_actions,args.keyboard_cycles,args.fresh_keyboard_probe,args.gpu_restart_actions,args.latency_actions,args.performance_actions,args.ime_controls_actions,args.library_actions,args.capture_denial_actions)))
assert not args.clean_cpu_actions or (args.media_actions=='local' and not args.gpu_actions and not args.mpp_actions and args.rounds==1)
assert not args.host_resource_actions or (args.storage_actions and args.rounds==10 and not args.power_actions and not args.flush_timeout_actions)
assert not args.stale_keyboard_actions or args.ime_controls_actions
assert args.ime_backend=='global' or (args.ime_controls_actions and not any((
    args.gpu_actions,args.ime_limits_actions,args.ime_focus_actions,args.stale_keyboard_actions)))
assert not args.ime_limits_actions or (args.ime_controls_actions and not args.stale_keyboard_actions)
assert not args.ime_limits_iframe_actions or args.ime_limits_actions
assert not args.ime_focus_actions or (args.ime_controls_actions and not (args.ime_limits_actions or args.stale_keyboard_actions))
assert not args.ime_preview_cancel_actions or (args.ime_controls_actions and args.ime_backend=='global' and
    not any((args.ime_limits_actions,args.ime_focus_actions,args.stale_keyboard_actions,args.ime_limits_iframe_actions)))
assert bool(args.ime_preview_cancel_expect)==args.ime_preview_cancel_actions,'Preview cancellation requires an explicit restore/keep contract'
assert 0<=args.keyboard_cycles<=20
assert not args.keyboard_cycles or args.touch_actions
assert not (args.iframe_actions or args.keyboard_delete) or (args.touch_actions and args.keyboard_cycles)
assert not args.keyboard_chinese or args.keyboard_delete
assert not args.media_actions or (args.touch_actions and not args.keyboard_cycles and not args.gesture_actions and not args.gpu_restart_actions)
assert args.rounds<=2 or args.storage_actions or args.performance_actions or args.latency_actions
assert not args.require_orderly_stop or args.storage_actions or args.media_actions or args.hevc_actions or args.gpu_actions or args.profile_actions or args.migration_actions or args.settings_actions or args.startup_actions or args.performance_actions or args.latency_actions or args.ime_controls_actions or args.library_actions or args.capture_denial_actions or args.capture_consent_actions or args.capture_audio_actions or args.capture_camera_actions or args.capture_av_actions or args.profile_transition_actions or args.dialog_actions
assert not args.power_actions or (args.touch_actions and args.storage_actions and args.rounds==2)
assert not args.flush_timeout_actions or args.power_actions
assert not args.storage_actions or (args.touch_actions and args.media_fixture_directory and args.rounds>=2 and
    not any((args.profile_actions,args.migration_actions,args.settings_actions,args.media_actions,args.gpu_actions,args.gesture_actions,args.keyboard_cycles,args.fresh_keyboard_probe)))
assert not args.media_fixture_directory or (args.media_actions or args.hevc_actions or args.profile_actions or args.migration_actions or args.settings_actions or args.storage_actions or args.startup_actions or args.performance_actions or args.latency_actions or args.ime_controls_actions or args.library_actions or args.capture_denial_actions or args.capture_consent_actions or args.capture_audio_actions or args.capture_camera_actions or args.capture_av_actions or args.profile_transition_actions or args.gpu_actions or args.dialog_actions or args.iframe_actions)
assert not args.hevc_actions or (args.touch_actions and args.media_fixture_directory and args.rounds==1 and args.require_orderly_stop and not any((
    args.media_actions,args.capture_av_actions,args.capture_audio_actions,args.capture_camera_actions,args.capture_consent_actions,args.capture_denial_actions,
    args.profile_actions,args.profile_transition_actions,args.migration_actions,args.settings_actions,args.storage_actions,args.startup_actions,
    args.performance_actions,args.latency_actions,args.ime_controls_actions,args.library_actions,args.dialog_actions,args.keyboard_cycles,args.gesture_actions,args.gpu_restart_actions)))
assert not args.mpp_actions or ((args.gpu_actions or args.cpu_vpu_actions or args.cpu_vpu_rtc_actions or args.cpu_vpu_mse_actions) and args.media_actions)
assert not args.volume_actions or (args.media_actions=='webrtc' and args.touch_actions and args.rounds==1)
assert not args.media_color_actions or args.media_actions=='webrtc' or args.cpu_vpu_actions
assert not args.profile_actions or (args.touch_actions and not args.media_actions and not args.gpu_actions and not args.keyboard_cycles and args.rounds==2)
assert not args.privacy_actions or args.profile_actions
assert not args.privacy_cache_actions or (args.privacy_actions and args.media_fixture_directory)
assert not args.capture_denial_actions or (args.touch_actions and args.media_fixture_directory and args.rounds==1 and
    not any((args.profile_actions,args.migration_actions,args.settings_actions,args.storage_actions,args.startup_actions,args.media_actions,args.gpu_actions,args.gesture_actions,args.keyboard_cycles,args.fresh_keyboard_probe,args.gpu_restart_actions,args.latency_actions,args.performance_actions,args.ime_controls_actions,args.library_actions)))
assert not args.capture_consent_actions or (args.touch_actions and args.media_fixture_directory and args.rounds==1 and args.require_orderly_stop and
    not any((args.capture_denial_actions,args.profile_actions,args.migration_actions,args.settings_actions,args.storage_actions,args.startup_actions,
        args.media_actions,args.gpu_actions,args.gesture_actions,args.keyboard_cycles,args.fresh_keyboard_probe,args.gpu_restart_actions,
        args.latency_actions,args.performance_actions,args.ime_controls_actions,args.library_actions,args.dialog_actions,args.profile_transition_actions)))
assert not args.capture_audio_browser_loss or args.capture_audio_actions
assert not args.capture_encode_actions or args.capture_av_actions,'Encoding requires explicit joint-capture ownership guards'
assert not args.capture_rtc_gpu_loss_actions or (args.capture_encode_actions and args.capture_hw_encoder_actions and
    args.capture_gpu_actions and args.capture_device_profile=='y07' and args.capture_source=='system' and
    args.serial=='7G12000010905426' and not args.capture_rtc_soak_seconds and not args.capture_native_tests_dir and
    not args.capture_host_diagnostics),'Capture GPU loss requires isolated measured Y07 system/GPU/native encoding'
assert not args.capture_rtc_object_checks or args.capture_rtc_soak_seconds,'Object checks require explicit RTC soak'
assert not args.capture_rtc_release_checks or args.capture_rtc_object_checks,'Release acceptance requires object-level evidence'
assert not args.capture_rtc_heap_checks or args.capture_rtc_object_checks,'Heap diagnostics require isolated RTC object checks'
assert not args.capture_rtc_allocator_trace or args.capture_rtc_heap_checks,'Allocator trace requires explicit heap diagnostics'
assert not args.capture_rtc_native_sampling or (args.capture_rtc_heap_checks and not args.capture_rtc_allocator_trace), \
    'Native allocation sampling requires isolated heap diagnostics without overlapping allocator tracing'
assert not args.capture_rtc_gc_diagnostic or (args.capture_rtc_native_sampling and args.capture_rtc_release_checks and
    args.capture_rtc_soak_seconds==60),'Explicit stopped collection requires the isolated short native diagnostic'
assert not args.capture_rtc_soak_seconds or (args.capture_encode_actions and args.capture_hw_encoder_actions and
    args.capture_gpu_actions and args.capture_device_profile=='y07' and args.capture_source=='system'), \
    'Capture RTC soak requires the isolated measured Y07 system/GPU/native-encoder path'
assert not args.capture_frame_actions or (args.capture_av_actions and args.capture_device_profile=='meb' and
    not args.capture_encode_actions and args.capture_source=='system'),'Frame capture requires the isolated measured system AV path'
assert not args.capture_auto_finalize_actions or args.capture_encode_actions,'Automatic finalization requires the capture encoding matrix'
assert not args.capture_paused_finalize_actions or args.capture_auto_finalize_actions,'Paused finalization requires automatic finalization'
assert not args.capture_hw_encoder_actions or args.capture_encode_actions,'Hardware encoder checks require owned capture encoding'
assert not args.capture_gpu_actions or (not args.gpu_actions and (args.capture_hw_encoder_actions or
    (args.capture_av_actions and not args.capture_encode_actions and not args.capture_frame_actions and
     args.capture_device_profile=='y07' and args.capture_source=='system'))), 'Capture GPU needs hardware encoding or measured Y07 system-AV lifecycle'
assert not args.capture_native_tests_dir or args.capture_av_actions,'Native capture diagnostics need measured capture guards'
assert not args.capture_host_diagnostics or ((args.capture_audio_actions or args.capture_camera_actions or args.capture_av_actions) and args.rounds==1)
assert not args.capture_av_actions or (args.touch_actions and args.media_fixture_directory and args.rounds==1 and
    args.require_orderly_stop and not any((args.capture_camera_actions,args.capture_audio_actions,args.capture_consent_actions,
        args.capture_denial_actions,args.profile_actions,args.migration_actions,args.settings_actions,args.storage_actions,args.startup_actions,
        args.media_actions,args.gpu_actions,args.gesture_actions,args.keyboard_cycles,args.fresh_keyboard_probe,args.gpu_restart_actions,
        args.latency_actions,args.performance_actions,args.ime_controls_actions,args.library_actions,args.dialog_actions,args.profile_transition_actions)))
assert not args.capture_camera_actions or (args.touch_actions and args.media_fixture_directory and args.rounds==1 and
    args.require_orderly_stop and not any((args.capture_audio_actions,args.capture_consent_actions,args.capture_denial_actions,
        args.profile_actions,args.migration_actions,args.settings_actions,args.storage_actions,args.startup_actions,args.media_actions,
        args.gpu_actions,args.gesture_actions,args.keyboard_cycles,args.fresh_keyboard_probe,args.gpu_restart_actions,args.latency_actions,
        args.performance_actions,args.ime_controls_actions,args.library_actions,args.dialog_actions,args.profile_transition_actions)))
assert not args.capture_audio_actions or (args.touch_actions and args.media_fixture_directory and args.rounds==1 and
    (args.require_orderly_stop != args.capture_audio_browser_loss) and
    not any((args.capture_consent_actions,args.capture_denial_actions,args.profile_actions,args.migration_actions,args.settings_actions,args.storage_actions,
        args.startup_actions,args.media_actions,args.gpu_actions,args.gesture_actions,args.keyboard_cycles,args.fresh_keyboard_probe,
        args.gpu_restart_actions,args.latency_actions,args.performance_actions,args.ime_controls_actions,args.library_actions,args.dialog_actions,args.profile_transition_actions)))
assert not args.web_settings_actions or args.settings_actions
assert bool(args.startup_fixture_url)==args.startup_actions
assert not args.startup_actions or (args.touch_actions and args.media_fixture_directory and args.rounds==2 and
    not any((args.profile_actions,args.migration_actions,args.settings_actions,args.storage_actions,args.media_actions,args.gpu_actions,args.gesture_actions,args.keyboard_cycles,args.fresh_keyboard_probe)))
assert args.performance_sampling=='full' or args.performance_actions
assert not args.performance_trace or (args.performance_actions and args.performance_sampling=='edges')
assert not args.performance_actions or (args.touch_actions and args.media_fixture_directory and
    not any((args.profile_actions,args.migration_actions,args.settings_actions,args.storage_actions,args.startup_actions,args.media_actions,args.gesture_actions,args.keyboard_cycles,args.fresh_keyboard_probe)))
if args.performance_actions:
    from native_performance_checks import sampling_plan
    performance_sampling_plan=sampling_plan(args.performance_sampling,args.rounds,args.gpu_actions)
assert not args.latency_actions or (args.touch_actions and args.media_fixture_directory and
    args.rounds in ((1,3) if args.gpu_actions else (3,)) and
    not any((args.performance_actions,args.profile_actions,args.migration_actions,args.settings_actions,args.storage_actions,args.startup_actions,args.media_actions,args.gesture_actions,args.keyboard_cycles,args.fresh_keyboard_probe,args.gpu_restart_actions)))
assert not args.ime_controls_actions or (args.touch_actions and args.media_fixture_directory and
    (args.rounds==1 or (args.ime_backend=='auto' and args.rounds==2) or args.ime_home_actions) and
    not any((args.latency_actions,args.performance_actions,args.profile_actions,args.migration_actions,args.settings_actions,args.storage_actions,args.startup_actions,args.media_actions,args.gesture_actions,args.keyboard_cycles,args.fresh_keyboard_probe,args.gpu_restart_actions)))
assert bool(args.library_fixture_url)==args.library_actions
assert not args.library_actions or (args.touch_actions and args.media_fixture_directory and args.rounds==2 and
    not any((args.ime_controls_actions,args.latency_actions,args.performance_actions,args.profile_actions,args.migration_actions,args.settings_actions,args.storage_actions,args.startup_actions,args.media_actions,args.gpu_actions,args.gesture_actions,args.keyboard_cycles,args.fresh_keyboard_probe,args.gpu_restart_actions)))
assert not args.migration_actions or (args.touch_actions and args.media_fixture_directory and args.rounds==2 and
    not any((args.profile_actions,args.media_actions,args.gpu_actions,args.gesture_actions,args.keyboard_cycles,args.fresh_keyboard_probe)))
assert not args.settings_actions or (args.touch_actions and args.media_fixture_directory and args.rounds==2 and
    not any((args.profile_actions,args.migration_actions,args.media_actions,args.gpu_actions,args.gesture_actions,args.keyboard_cycles,args.fresh_keyboard_probe)))
receipt = json.loads((args.archive.parent / 'package-receipt.json').read_text())
assert not args.capture_rtc_soak_seconds or receipt.get('diagnostic_timeout_seconds',0)>=args.capture_rtc_soak_seconds+120, \
    'Capture RTC soak requires an explicitly sufficient session deadline'
if args.capture_source=='system':
    assert args.capture_av_actions or args.capture_audio_actions or args.capture_camera_actions
    assert receipt.get('capture_policy')=='system-ask','System capture needs the native discovery policy'
elif args.capture_consent_actions or args.capture_av_actions or args.capture_audio_actions or args.capture_camera_actions:
    assert receipt.get('capture_policy','deny')=='deny','Diagnostic provisioning must not be mistaken for system discovery'
assert not args.hevc_rtc_host_tools or args.hevc_actions,'Native HEVC sender requires the isolated HEVC matrix'
assert not args.hevc_rtc_audio_graph or args.hevc_rtc_host_tools,'Audio graph requires the independent native sender'
assert not args.hevc_rtc_audio_trace or args.hevc_rtc_host_tools,'Audio trace requires the isolated independent sender'
assert not args.hevc_rtc_audio_close or (args.hevc_rtc_audio_trace and args.hevc_rtc_audio_graph=='web-audio' and
    ((args.capture_device_profile=='meb' and not args.gpu_actions) or
     (args.capture_device_profile=='y07' and args.gpu_actions))), 'Context close needs the measured CPU X7 or scoped Mali Y07 WebAudio trace path'
assert not args.hevc_rtc_audio_cycle or args.hevc_rtc_audio_close,'Context cycle requires the explicit close path'
if args.hevc_rtc_host_tools:
    from host_rtc_tools import verify_host_tools
    verify_host_tools(args.hevc_rtc_host_tools)
assert receipt['appid'] == APP and receipt['archive_sha256'] == hashlib.sha256(args.archive.read_bytes()).hexdigest()
assert bool(receipt.get('import_wpe_data', False)) == args.migration_actions, 'Only the dedicated migration trial may restore WPE metadata'
assert not args.migration_actions or receipt.get('gpu_startup_override')=='off', 'CPU migration trial requires an explicit diagnostic startup override, not a saved GPU preference change'
assert receipt['diagnostic_capture']
assert not args.hevc_actions or receipt.get('mpp_hevc') is True,'HEVC trial needs the declared native decoder capability'
hevc_input_bytes={};hevc_fixture_bytes={}
if args.hevc_actions:
    from native_hevc_checks import verify_fixture
    record=verify_fixture(args.media_fixture_directory)
    names=('miniapp_session_trial.py','native_hevc_checks.py','native_mse_checks.py','native_hevc_rtc.py',
        'capture_trial_profile.py','collect_gpu_scope.py','native_capture_encode_checks.py',
        'native_process_sample.py','native_session_readiness.py','miniapp_rotation_trial.py','cdp_client.py','remote_shell.py',
        'device_privacy_fixture.py','privacy_http.c','generate_hevc_browser_fixture.py','generate_hevc_codec_fixture.py')
    if args.hevc_rtc_host_tools:names+=('gst_hevc_sender.py','host_rtc_tools.py','prepare_host_rtc.py')
    hevc_input_bytes={name:Path(__file__).with_name(name).read_bytes() for name in names}
    hevc_fixture_bytes={name:(args.media_fixture_directory/name).read_bytes()
        for name in (*record['files'],'fixture-manifest.json')}
    parsed=urlparse(receipt['test_url'])
    assert (parsed.scheme,parsed.netloc,parsed.path)==('http','127.0.0.1:49153','/hevc-seat.html') and not parsed.query
assert not args.capture_hw_encoder_actions or receipt.get('mpp_encoder') is True,'Missing declared native encoder capability'
assert not args.capture_gpu_actions or (receipt.get('distribution_variant')=='gpu-private' and receipt['gpu_mode']=='auto'), 'GPU capture requires an explicit GPU package'
assert not args.audio_mixer_actions or receipt.get('audio_mixer_policy')=='single'
assert not args.cpu_vpu_actions or (receipt.get('mpp_cpu_output') is True and receipt.get('mpp_backend')=='direct')
assert not args.cpu_vpu_rtc_actions or (receipt.get('mpp_cpu_output') is True and receipt.get('mpp_backend')=='direct')
assert not args.cpu_vpu_mse_actions or (receipt.get('mpp_cpu_output') is True and receipt.get('mpp_backend')=='direct')
assert not args.cpu_vpu_ram_shm or receipt.get('shared_memory_backend')=='tmpfs'
assert not args.cpu_vpu_cacheable or receipt.get('mpp_cpu_cacheable',False)==(args.cpu_vpu_cacheable=='on')
if args.clean_cpu_actions or args.cpu_vpu_clean or args.cpu_vpu_rtc_actions or args.cpu_vpu_mse_actions:
    assert receipt.get('distribution_variant')=='cpu-clean' and receipt['gpu_mode'] in ('off','auto')
else:assert receipt['gpu_mode'] == ('auto' if args.gpu_actions or args.capture_gpu_actions else 'off')
assert not args.ime_controls_actions or receipt['keyboard_backend']==args.ime_backend, 'Natural control trial requires its explicit backend override'
assert not args.gpu_actions or args.touch_actions, 'GPU evidence requires explicit local-fixture diagnostics'
assert not args.gpu_restart_actions or (args.gpu_actions and args.gesture_actions)
fixture_url=args.library_fixture_url if args.library_actions else args.startup_fixture_url if args.startup_actions else receipt['test_url']
startup_loopback=args.startup_actions and (urlparse(fixture_url).scheme,urlparse(fixture_url).netloc)==('http','127.0.0.1:49153')
iframe_loopback=args.iframe_actions and urlparse(fixture_url).hostname=='127.0.0.1'
assert not iframe_loopback or (args.media_fixture_directory and (urlparse(fixture_url).scheme,urlparse(fixture_url).netloc)==('http','127.0.0.1:49153') and
    urlparse(fixture_url).path=='/input-seat.html' and not urlparse(fixture_url).fragment and
    parse_qs(urlparse(fixture_url).query)==({'iframe':['1'],'gpu':['1']} if args.gpu_actions else {'iframe':['1']})), 'Isolated loopback IME fixture required'
if args.profile_renderer_crash_actions:
    parsed=urlparse(fixture_url);expected={'marker':['base']}
    if args.gpu_actions:expected['gpu']=['1']
    assert parsed.scheme=='http' and parsed.path=='/data-seat.html' and parse_qs(parsed.query)==expected
if args.renderer_crash_actions:
    parsed=urlparse(fixture_url);expected={'crash':['1']}
    if args.gpu_actions:expected['gpu']=['1']
    assert parsed.path=='/ime-controls.html' and parse_qs(parsed.query)==expected
if args.tab_departure_actions:
    parsed=urlparse(fixture_url)
    assert parsed.scheme=='http' and parsed.hostname and ipaddress.ip_address(parsed.hostname).is_private and parsed.path=='/dialog-seat.html'
    assert parsed.port and not parsed.username and not parsed.password and not parsed.fragment
    assert parse_qs(parsed.query)=={'leave':['1']} and not receipt.get('import_wpe_data',False)
if args.dialog_extended_actions:
    parsed=urlparse(fixture_url)
    assert parsed.scheme=='http' and parsed.netloc=='127.0.0.1:49153' and parsed.path=='/dialog-seat.html' and not parsed.query
if args.audio_mixer_actions:assert parse_qs(urlparse(fixture_url).query)=={'mode':['webrtc'],'color':['1'],'audio':['mix']}
if args.cpu_vpu_actions:assert parse_qs(urlparse(fixture_url).query)=={'mode':['local'],'color':['1']}
if args.media_transition_actions:
    assert receipt.get('mpp_backend')=='direct'
    assert parse_qs(urlparse(fixture_url).query)=={'mode':['local'],'transitions':['1']}
if args.mse_actions:
    assert receipt.get('mpp_backend')=='direct' and urlparse(fixture_url).path=='/mse-seat.html'
    expected={'mse':['1']}
    if args.mse_codec=='hevc':
        assert receipt.get('mpp_hevc') is True,'HEVC MSE requires the explicitly queried Main8 runtime'
        expected['codec']=['hevc']
    if args.mse_cycles==10:expected['cycles']=['10']
    assert parse_qs(urlparse(fixture_url).query)==expected
if args.ime_focus_actions:
    parsed=urlparse(fixture_url)
    expected={'focus':['1']}
    if args.gpu_actions:expected['gpu']=['1']
    assert parsed.path=='/ime-controls.html' and parse_qs(parsed.query)==expected
if args.ime_literal_actions:
    parsed=urlparse(fixture_url);expected={'literal':['1']}
    if args.gpu_actions:expected['gpu']=['1']
    assert parsed.path=='/ime-controls.html' and parse_qs(parsed.query)==expected
if args.ime_preview_cancel_actions:
    parsed=urlparse(fixture_url);expected={'preview':['1']}
    if args.gpu_actions:expected['gpu']=['1']
    assert parsed.path=='/ime-controls.html' and parse_qs(parsed.query)==expected
if args.ime_limits_iframe_actions:
    parsed=urlparse(fixture_url)
    assert parsed.scheme=='http' and parsed.netloc=='127.0.0.1:49153' and parsed.path=='/ime-controls.html'
    expected={'limits':['1'],'frame':['1']}
    if args.gpu_actions:expected['gpu']=['1']
    assert parse_qs(parsed.query)==expected
if args.ime_child_crash_actions:
    parsed=urlparse(fixture_url);expected={'childcrash':['1']}
    if args.gpu_actions:expected['gpu']=['1']
    assert parsed.scheme=='http' and parsed.netloc=='127.0.0.1:49153' and parsed.path=='/ime-controls.html'
    assert parse_qs(parsed.query)==expected
if args.ime_controls_actions and args.gpu_actions:
    assert parse_qs(urlparse(fixture_url).query).get('gpu')==['1'], 'GPU IME trial requires the explicit WebGL fixture'
if args.privacy_cache_actions or args.capture_denial_actions:
    parsed=urlparse(fixture_url)
    assert parsed.scheme=='http' and parsed.netloc=='127.0.0.1:49153' and parsed.path=='/data-seat.html'
    expected={'marker':['base'],'extended':['1']}
    if args.capture_denial_actions:expected['capture']=['1']
    assert parse_qs(parsed.query)==expected, 'Explicit isolated loopback privacy fixture required'
if args.capture_consent_actions or args.capture_audio_actions or args.capture_camera_actions or args.capture_av_actions:
    assert receipt.get('diagnostic_timeout_seconds',0)>=90, 'Consent timeout needs a bounded 90s+ diagnostic lease'
    parsed=urlparse(fixture_url)
    assert parsed.scheme=='http' and parsed.netloc=='127.0.0.1:49153' and parsed.path==('/capture-frame.html' if args.capture_frame_actions else '/capture-av.html' if args.capture_av_actions else '/capture-camera.html' if args.capture_camera_actions else '/capture-audio.html' if args.capture_audio_actions else '/capture-consent.html') and not parsed.query
if args.startup_actions or args.library_actions:
    parsed=urlparse(fixture_url)
    assert not receipt['test_url'] and receipt['keyboard_backend']=='global','Startup trial requires no explicit navigation and a single global backend'
    assert parsed.scheme=='http' and parsed.hostname and ipaddress.ip_address(parsed.hostname).is_private
    assert parsed.path==('/library-seat.html' if args.library_actions else '/settings-seat.html') and parsed.port and not parsed.query and not parsed.fragment and not parsed.username and not parsed.password
if args.touch_actions:
    fixture_path='/capture-audio.html' if args.capture_audio_actions else '/capture-consent.html' if args.capture_consent_actions else '/dialog-seat.html' if args.dialog_actions else '/library-seat.html' if args.library_actions else '/ime-controls.html' if args.ime_controls_actions else '/touch-latency.html' if args.latency_actions else '/compare-scroll.html' if args.performance_actions else '/settings-seat.html' if args.settings_actions or args.startup_actions else '/data-seat.html' if args.profile_actions or args.profile_transition_actions or args.migration_actions or args.storage_actions or args.capture_denial_actions else '/media-seat.html' if args.media_actions else '/input-seat.html'
    if args.capture_camera_actions:fixture_path='/capture-camera.html'
    if args.capture_av_actions:fixture_path='/capture-av.html'
    if args.capture_frame_actions:fixture_path='/capture-frame.html'
    if args.mse_actions:fixture_path='/mse-seat.html'
    if args.hevc_actions:fixture_path='/hevc-seat.html'
    assert receipt['touch_trial'] and receipt['diagnostics'] and urlparse(fixture_url).path.endswith(fixture_path)
assert not args.performance_actions or parse_qs(urlparse(fixture_url).query).get('native')==['1']
assert args.performance_sampling=='full' or parse_qs(urlparse(fixture_url).query).get('manual')==['1']
assert not args.iframe_actions or parse_qs(urlparse(receipt['test_url']).query).get('iframe')==['1']
args.output.mkdir(parents=True, exist_ok=False, mode=0o700)
if hevc_input_bytes:
    snapshot=args.output/'hevc-source';snapshot.mkdir(mode=0o700)
    for name,payload in hevc_input_bytes.items():
        with (snapshot/name).open('xb') as stream:stream.write(payload)
def adb(*command,timeout=90):
    return subprocess.check_output(['adb', '-s', args.serial, *map(str, command)], stdin=subprocess.DEVNULL,
        text=True, encoding='utf-8', errors='surrogateescape', timeout=timeout).replace('\r', '')
def shell(command,timeout=90):
    return checked_shell(command,lambda wrapped:adb('shell',wrapped,timeout=timeout))
q = shlex.quote
architecture = shell('uname -m').strip()
hostname = shell('hostname').strip()
assert architecture == 'aarch64' and 'YoudaoDictionaryPen' in hostname
from capture_trial_profile import capture_trial_profile
capture_profile=capture_trial_profile(args.capture_device_profile)
assert args.capture_device_profile=='meb' or args.capture_av_actions or args.hevc_actions or args.mse_actions,'Other profiles are not first-SKU UI/IME acceptance'
if args.capture_camera_actions or args.capture_av_actions:
    assert args.serial==capture_profile.serial,'This camera source belongs to another measured device'
    with zipfile.ZipFile(args.archive) as archive:
        required=args.archive.stat().st_size+sum(entry.file_size for entry in archive.infolist())+512*1024**2
    available=int(shell('df -k /userdisk').splitlines()[-1].split()[3])*1024
    assert available>required,'Camera trial must retain at least 512MiB flash reserve'
assert not shell('pidof pen_browser weston browser-supervisor pen-vis-copy wpe-drm-minimal WPEWebProcess WPENetworkProcess || true').strip()
assert shell(f'if [ -e {q(PKG + "/a")} ] || [ -e {q(PKG + "/b")} ]; then echo occupied; else echo free; fi').strip() == 'free', '8450 package occupied; do not replace it'
data=q(WORK+'/chromium')
assert shell(f'test -e {data} -o -L {data} && echo existing || echo fresh').strip()=='fresh', 'Trial requires unoccupied, fresh test data; preserve existing data'
if args.tab_departure_actions:
    data=q(PKG+'/data')
    assert shell(f'test -e {data} -o -L {data} && echo existing || echo fresh').strip()=='fresh','Tab departure requires entirely fresh app data; preserve existing data'
if args.ime_backend=='auto':
    data=q(WORK)
    assert shell(f'test -e {data} -o -L {data} && echo existing || echo fresh').strip()=='fresh', 'Auto discovery requires an entirely fresh workdir; preserve existing data'
miniapp = shell('pidof miniapp').strip()
assert miniapp.isdecimal()
birth = shell(f"awk '{{print $22}}' /proc/{miniapp}/stat").strip()
system_config = json.loads(shell('cat /etc/miniapp/resources/cfg.json'))
config = system_config['screen']
if args.capture_device_profile!='meb':capture_profile.validate(args.serial,config)
else:assert (config['width'], config['height'], config['direction']) == (960, 266, 270), 'Other SKU needs separate geometry acceptance'
capture_source_format=None
if args.capture_source=='system' and (args.capture_camera_actions or args.capture_av_actions):
    from capture_trial_profile import current_camera_profile
    capture_profile,capture_source_format=current_camera_profile(shell,capture_profile)
touch_device = system_config['device']['tp']
assert isinstance(touch_device, str) and touch_device.startswith('/dev/input/'), 'Missing configured touch device'
if args.capture_device_profile=='y02':
    assert touch_device=='/dev/input/by-path/sitronix_ts_spi','Y02 requires its measured touch device'
if args.touch_actions and args.capture_device_profile=='meb':
    assert (config['tp_direction'],config['tp_xoffset'],config['tp_yoffset'])==(270,113,0),'This physical UI collector is first-SKU only'
for package_path in (PKG,PKG.replace('/secondary/','/'),'/userdata/miniapp/data/mini_app/pkg/'+APP):
    quoted=q(package_path)
    assert shell(f'test -e {quoted} -o -L {quoted} && echo existing || echo fresh').strip()=='fresh', \
        'Trial requires fresh app/data; preserve existing data'
home=fresh_test_home(json.loads(shell('cat /etc/miniapp/resources/local_packages.json')),APP)
initial_taint=shell('cat /proc/sys/kernel/tainted').strip()
assert initial_taint.isdecimal(),'Missing initial kernel health evidence'
capture_tool_evidence=verify_capture_tool(args.archive,receipt,args.capture_tool)
if args.touch_actions:
    from cdp_client import Client, get_json
tag = str(time.time_ns())
remote = '/userdisk/pen-native-session-' + tag
installed = False
identity = None
forwarded = False
backend_backup = ''
fixture_server=fixture_thread=None
device_fixture=None
hevc_sender=None
mic_route=None
camera_format=None
capture_host_probe=None
evidence = {'kind':'native_miniapp_session_trial','archive_sha256':receipt['archive_sha256'],
    'device':{'serial':args.serial,'architecture':architecture,'hostname':hostname,
              'screen':config,'touch_device':touch_device},
    'miniapp_pid':int(miniapp),'miniapp_birth':birth,'rounds':[],'restored':False,'input_accepted':False,'outcome':'preflight'}
if args.startup_actions:
    names=('chromium/tests/miniapp_session_trial.py','chromium/tests/native_startup_checks.py',
        'chromium/tests/device_privacy_fixture.py','chromium/tests/privacy_http.c',
        'chromium/tests/browser_startup_fixture.cc','chromium/embedder/pen_browser_store.cc',
        'chromium/embedder/pen_browser_store.h','chromium/tests/cdp_client.py','chromium/tests/remote_shell.py')
    snapshot=args.output/'startup-source';snapshot.mkdir(mode=0o700)
    evidence['startup_source_inputs']={}
    for name in names:
        data=(PROJECT/name).read_bytes();target=snapshot/name;target.parent.mkdir(parents=True,exist_ok=True)
        with target.open('xb') as stream:stream.write(data)
        target.chmod(0o600)
        evidence['startup_source_inputs'][name]=hashlib.sha256(data).hexdigest()
    evidence['startup_fixture_inputs']={'settings-seat.html':hashlib.sha256((args.media_fixture_directory/'settings-seat.html').read_bytes()).hexdigest()}
    evidence['startup_loopback']=startup_loopback
evidence['kernel_taint_before']=initial_taint
evidence['capture_tool']=capture_tool_evidence
if args.hevc_actions:
    evidence['hevc_source_inputs']={name:hashlib.sha256(payload).hexdigest() for name,payload in hevc_input_bytes.items()}
    evidence['hevc_fixture_inputs']={name:hashlib.sha256(payload).hexdigest() for name,payload in hevc_fixture_bytes.items()}
if args.capture_source=='system':evidence['capture_source']='system'
if capture_source_format:evidence['capture_source_format']=capture_source_format
if args.capture_rtc_gpu_loss_actions:
    evidence['capture_gpu_loss_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        for name in ('miniapp_session_trial.py','native_capture_gpu_loss.py','native_capture_encode_checks.py',
            'native_renderer_evidence.py','capture_trial_profile.py','native_media_resources.py','native_process_sample.py',
            'collect_gpu_scope.py','native_session_readiness.py','cdp_client.py','remote_shell.py','device_privacy_fixture.py','privacy_http.c')}
    evidence['capture_gpu_loss_fixture_inputs']={name:hashlib.sha256((args.media_fixture_directory/name).read_bytes()).hexdigest()
        for name in ('capture-av.html','capture-encode.js')}
if args.capture_rtc_soak_seconds:
    evidence['capture_soak_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        for name in ('miniapp_session_trial.py','capture_trial_profile.py','native_capture_encode_checks.py',
            'native_media_resources.py','native_process_sample.py','native_fd_snapshot.py')}
    if args.capture_rtc_allocator_trace:
        evidence['capture_soak_inputs'].update({name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ('capture_allocator_trace.py','memory_trace.py')})
    if args.capture_rtc_native_sampling:
        source=Path(__file__).with_name('capture_native_samples.py')
        evidence['capture_soak_inputs'][source.name]=hashlib.sha256(source.read_bytes()).hexdigest()
if args.capture_frame_actions:
    evidence['capture_frame_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        for name in ('native_capture_frame_checks.py','miniapp_session_trial.py','native_capture_audio_checks.py',
            'native_capture_camera_checks.py','capture_trial_profile.py','device_privacy_fixture.py','privacy_http.c',
            'cdp_client.py','remote_shell.py','native_session_readiness.py','native_app_registry.py')}
    evidence['capture_frame_fixture_sha256']=hashlib.sha256((args.media_fixture_directory/'capture-frame.html').read_bytes()).hexdigest()
if args.capture_audio_actions:
    evidence['capture_permission_observer_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        for name in ('miniapp_session_trial.py','native_capture_audio_checks.py','capture_trial_profile.py',
            'cdp_client.py','remote_shell.py','native_session_readiness.py','native_app_registry.py')}
    evidence['capture_permission_observer_fixture_sha256']=hashlib.sha256(
        (args.media_fixture_directory/'capture-audio.html').read_bytes()).hexdigest()
evidence['registry_guard_sha256']=hashlib.sha256(Path(__file__).with_name('native_app_registry.py').read_bytes()).hexdigest()
if args.capture_av_actions and args.capture_device_profile=='y02':
    names=('miniapp_session_trial.py','capture_trial_profile.py','native_capture_av_checks.py',
        'native_capture_audio_checks.py','native_capture_camera_checks.py','native_session_readiness.py',
        'native_process_sample.py','cdp_client.py','remote_shell.py','device_privacy_fixture.py','privacy_http.c')
    evidence['y02_capture_inputs']={name:hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() for name in names}
    evidence['y02_capture_fixture_inputs']={name:hashlib.sha256((args.media_fixture_directory/name).read_bytes()).hexdigest()
        for name in ('capture-av.html','capture-encode.js')}
if args.ime_controls_actions:evidence['ime_backend']=receipt['keyboard_backend']
if args.renderer_crash_actions:
    evidence['renderer_failure_fixture_sha256']=hashlib.sha256((args.media_fixture_directory/'ime-controls.html').read_bytes()).hexdigest()
if args.media_transition_actions:
    from native_media_transitions import describe_transition_sample
    evidence['media_transition_sample']=describe_transition_sample(args.media_fixture_directory)
if args.mse_actions:
    from native_mse_checks import describe_mse_samples
    evidence['mse_samples']=describe_mse_samples(args.media_fixture_directory,args.mse_codec or 'h264')
fd_probe=None
if args.mse_cycles==10 or args.capture_rtc_soak_seconds:
    from native_fd_snapshot import build_probe,snapshot_fds
    assert shell('test -x /bin/timeout && echo supported').strip()=='supported','Finite FD observer requires the system timeout utility'
    fd_probe,evidence['fd_probe']=build_probe(PROJECT,args.output)
if args.cpu_vpu_actions:
    from native_cpu_vpu_checks import describe_cpu_vpu_fixture
    evidence['cpu_vpu_source']=describe_cpu_vpu_fixture(args.media_fixture_directory)
if args.host_resource_actions:
    from native_host_resources import sample_host,summarize_host_samples
    evidence['host_resources']=[sample_host(shell,miniapp,birth,PKG)]
if args.migration_actions:
    from native_migration_checks import snapshot, source_hashes, run_migration_ui, audit_import
    migration_source=PKG.rsplit('/',1)[0]+'/8001779591038449/data/browser/browser.sqlite3'
    migration_hashes=source_hashes(migration_source,shell)
    migration_before=snapshot(migration_source,shell)
    evidence['migration_source_before']=migration_hashes
def owned_stop():
    if not identity: return
    pid = int(identity['pid'])
    actual = shell(f"awk '{{print $22}}' /proc/{pid}/stat 2>/dev/null || true").strip()
    if actual == identity['starttime']:
        shell(f'kill -TERM {pid}')
def stopped():
    return not shell('pidof pen_browser weston browser-supervisor pen-vis-copy || true').strip()
def observe():
    target=next(target for target in get_json('http://127.0.0.1:19381/json/list') if target.get('type')=='page')
    client=Client(target['webSocketDebuggerUrl'])
    try:
        result=client.call('Runtime.evaluate',{'expression':'({events:window.inputResult,value:window.iframeIme?.value??document.querySelector("#textInput")?.value,iframe:window.iframeIme,scroll:scrollY})','returnByValue':True})
        return result['result'].get('value')
    finally: client.close()
def geometry():
    target=next(target for target in get_json('http://127.0.0.1:19381/json/list') if target.get('type')=='page')
    client=Client(target['webSocketDebuggerUrl'])
    try:
        return client.call('Runtime.evaluate',{'expression':'({height:innerHeight,fullscreen:!!document.fullscreenElement,keys:window.gestureResult.keys})','returnByValue':True})['result']['value']
    finally:client.close()
def keyboard_cycles():
    checks=evidence.setdefault('keyboard_cycles',[])
    parent=int(identity['pid'])
    for index in range(args.keyboard_cycles):
        before=observe()['value']
        log=shell(f'cat {q(WORK+"/chromium.log")}')
        initial=log.count('Pen keyboard request id=')
        inject('tap 257 510')
        deadline=time.monotonic()+5;request=None
        while time.monotonic()<deadline:
            raw=shell(f'cat {q(WORK+"/keyboard/requests/current.json")} 2>/dev/null || true').strip()
            if raw:
                request=json.loads(raw)
                if request.get('session')==session and request.get('kind')=='web_input':break
            time.sleep(.1)
        assert request and request['session']==session and request['kind']=='web_input',request
        assert request['text']==before,'Native request did not read the focused field'
        actor=first_sku_keyboard_actor(request,'cancel' if index%2==0 else 'confirm').wait()
        cancelled=index%2==0
        if cancelled:actor.key((148,925))
        else:actor.key((225,912));actor.image('edited');actor.key((339,64))
        expected=before if cancelled else before+'q'
        terminal='cancelled' if cancelled else 'confirmed'
        deadline=time.monotonic()+12;returned=False
        while time.monotonic()<deadline:
            log=shell(f'cat {q(WORK+"/chromium.log")}')
            permission=shell(f'cat {q(WORK+"/input-enabled")}').strip()
            returned=('Pen keyboard completion id='+request['id']+' status='+terminal) in log and permission=='1'
            if returned:break
            time.sleep(.1)
        assert returned,(index,terminal,permission)
        assert observe()['value']==expected,(index,observe()['value'],expected)
        assert log.count('Pen keyboard request id=')==initial+1,'One physical activation opened multiple requests'
        assert shell(f"awk '{{print $22}}' /proc/{parent}/stat").strip()==identity['starttime'],'IME restarted browser'
        assert shell(f'test -e {q(WORK+"/keyboard/requests/current.json")} && echo stale || echo clear').strip()=='clear'
        checks.append({'cycle':index,'id':request['id'],'terminal':terminal,'value_units':len(expected),'returned':returned})
def iframe_actions():
    deadline=time.monotonic()+10
    while time.monotonic()<deadline:
        value=observe()
        if value.get('iframe'):break
        time.sleep(.1)
    assert value.get('iframe') and value['iframe']['value']=='测试',value
    browser=get_json('http://127.0.0.1:19381/json/version')
    client=Client(browser['webSocketDebuggerUrl'])
    try:targets=client.call('Target.getTargets')['targetInfos']
    finally:client.close()
    frames=[target for target in targets if target['type']=='iframe' and
            urlparse(target['url']).path=='/native-ime-seat-frame.html']
    assert len(frames)==1,'Expected isolated cross-site iframe, not merely another origin'
    evidence['iframe_target']={'target_id':frames[0]['targetId'],'url':frames[0]['url'],
                              'initial_units':len(value['value'])}
def keyboard_delete():
    before=observe()['value']
    assert 0<len(before)<=32,'Bounded nonempty fixture text required'
    initial=shell(f'cat {q(WORK+"/chromium.log")}').count('Pen keyboard request id=')
    inject('tap 257 510')
    request=None;deadline=time.monotonic()+5
    while time.monotonic()<deadline:
        raw=shell(f'cat {q(WORK+"/keyboard/requests/current.json")} 2>/dev/null || true').strip()
        if raw:
            request=json.loads(raw)
            if request.get('session')==session and request.get('kind')=='web_input':break
        time.sleep(.1)
    assert request and request.get('session')==session and request.get('text')==before,request
    actor=first_sku_keyboard_actor(request,'delete').wait()
    for _ in before:actor.key((225,56))
    actor.image('deleted');actor.key((339,64))
    deadline=time.monotonic()+12;returned=False
    while time.monotonic()<deadline:
        log=shell(f'cat {q(WORK+"/chromium.log")}')
        permission=shell(f'cat {q(WORK+"/input-enabled")}').strip()
        returned=('Pen keyboard completion id='+request['id']+' status=confirmed') in log and permission=='1'
        if returned:break
        time.sleep(.1)
    assert returned,'Empty-text confirmation did not return host input'
    value=observe()
    assert value['value']=='',value
    assert log.count('Pen keyboard request id=')==initial+1
    assert shell(f'test -e {q(WORK+"/keyboard/requests/current.json")} && echo stale || echo clear').strip()=='clear'
    if args.iframe_actions:assert value['iframe']['trusted'] and value['iframe']['input']>=2,value
    evidence['keyboard_delete']={'request_id':request['id'],'before_units':len(before),'final_units':0,
                                 'returned':returned,'iframe':bool(args.iframe_actions)}
def keyboard_chinese():
    assert observe()['value']=='','Chinese composition starts from verified empty text'
    initial=shell(f'cat {q(WORK+"/chromium.log")}').count('Pen keyboard request id=')
    inject('tap 257 510')
    deadline=time.monotonic()+5;request=None
    while time.monotonic()<deadline:
        raw=shell(f'cat {q(WORK+"/keyboard/requests/current.json")} 2>/dev/null || true').strip()
        if raw:
            request=json.loads(raw)
            if request.get('session')==session and request.get('kind')=='web_input':break
        time.sleep(.1)
    assert request and request.get('session')==session and request.get('text')=='',request
    first_sku_chinese_entry(request)
    deadline=time.monotonic()+12;returned=False
    while time.monotonic()<deadline:
        log=shell(f'cat {q(WORK+"/chromium.log")}')
        permission=shell(f'cat {q(WORK+"/input-enabled")}').strip()
        returned=('Pen keyboard completion id='+request['id']+' status=confirmed') in log and permission=='1'
        if returned:break
        time.sleep(.1)
    value=observe()
    assert returned and value['value']=='你好',(returned,value)
    assert log.count('Pen keyboard request id=')==initial+1
    if args.iframe_actions:assert value['iframe']['trusted'],value
    evidence['keyboard_chinese']={'request_id':request['id'],'final_units':2,
                                  'returned':returned,'iframe':bool(args.iframe_actions),'physical_pinyin':True}
def gpu_actions():
    assert shell(f'cat {q(WORK+"/gpu-profile")}').strip()=='gpu', 'GPU probe did not select Mali'
    target=get_json('http://127.0.0.1:19381/json/version')
    client=Client(target['webSocketDebuggerUrl'])
    try: information=client.call('SystemInfo.getInfo')
    finally:client.close()
    assert information['gpu']['featureStatus']['gpu_compositing']=='enabled', information['gpu']
    target=next(target for target in get_json('http://127.0.0.1:19381/json/list') if target.get('type')=='page')
    client=Client(target['webSocketDebuggerUrl'])
    try:
        deadline=time.monotonic()+5
        before=None
        while time.monotonic()<deadline:
            before=client.call('Runtime.evaluate',{'expression':'window.gpuResult','returnByValue':True})['result'].get('value')
            if before and before.get('verified'):break
            time.sleep(.1)
        assert before and before.get('verified') and 'Mali' in before['renderer'],before
        time.sleep(1)
        after=client.call('Runtime.evaluate',{'expression':'window.gpuResult','returnByValue':True})['result']['value']
        assert after['frames']>before['frames']+10,after
    finally:client.close()
    scope=json.loads(subprocess.check_output([sys.executable,str(Path(__file__).with_name('collect_gpu_scope.py')),
        '--serial',args.serial,'--runtime',PKG+'/a/assets/browser-runtime','--scope','scoped'],
        stdin=subprocess.DEVNULL,text=True,timeout=45))
    evidence.setdefault('gpu_checks',[]).append({'information':information['gpu'],
        'webgl_before':before,'webgl_after':after,'scope':scope})
def gpu_restart_actions(started):
    # Exercise the expired-initial-deadline case, not merely an immediate toggle.
    time.sleep(max(0,started+31-time.monotonic()))
    parent=int(identity['pid'])
    checks=[]
    for preference,profile in (('off','cpu-off'),('auto','gpu')):
        assert geometry()['height']==222, 'Expected visible toolbar before opening native settings'
        inject('tap 135 40');inject('tap 308 107');inject('tap 221 480')
        inject('drag 346 480 190 480 12 500')
        time.sleep(.2)
        endpoint=shell(f'cat {q(WORK+"/capture-endpoint")}').strip()
        capture=remote+'/appearance-'+preference+'.png'
        shell(f'LD_LIBRARY_PATH={q(PKG+"/a/assets/browser-runtime/lib")} {q(remote+"/capture")} '
              f'{q(endpoint)} /dev/dri/card0 {q(capture)}')
        adb('pull',capture,args.output/('appearance-'+preference+'.png'))
        inject('tap 231 40')
        deadline=time.monotonic()+25
        while time.monotonic()<deadline:
            current=shell(f'cat {q(WORK+"/gpu-mode")} 2>/dev/null || true').strip()
            actual=shell(f'cat {q(WORK+"/gpu-profile")} 2>/dev/null || true').strip()
            presented=shell(f'cat {q(WORK+"/browser-ready")} 2>/dev/null || true').strip()
            if current==preference and actual==profile and presented==session:break
            time.sleep(.1)
        assert current==preference and actual==profile and presented==session,(current,actual,presented)
        assert shell(f"awk '{{print $22}}' /proc/{parent}/stat").strip()==identity['starttime'], 'Restart replaced supervisor identity'
        deadline=time.monotonic()+5
        while time.monotonic()<deadline:
            permission=shell(f'cat {q(WORK+"/input-enabled")}').strip()
            if permission=='1':break
            time.sleep(.1)
        assert permission=='1','Presented restart did not restore host input permission'
        deadline=time.monotonic()+5
        pages=[]
        while time.monotonic()<deadline:
            try:
                pages=get_json('http://127.0.0.1:19381/json/list')
                if any(page.get('type')=='page' and page.get('url')==receipt['test_url'] for page in pages):break
            except Exception:pass
            time.sleep(.1)
        assert any(page.get('type')=='page' and page.get('url')==receipt['test_url'] for page in pages),pages
        checks.append({'preference':preference,'profile':profile,'supervisor_pid':parent,'session':presented})
    evidence['gpu_restart_checks']=checks
    gpu_actions()
def gesture_actions():
    assert args.touch_actions
    # Starts together at stable positions. The injector has a 100ms hold;
    # successive calls add 300ms gap, safely within the production 800ms bound.
    before=geometry();clicks=observe()['events']['clicks']
    for _ in range(3):inject('pair 210 560 250 410')
    time.sleep(.6)
    after=geometry()
    assert after['height']!=before['height'] and after['keys']==before['keys'], 'Gesture did not toggle, or F9 escaped to webpage'
    assert observe()['events']['clicks']==clicks, 'Successful candidate clicked webpage'
    for _ in range(3):inject('pair 210 560 250 410')
    time.sleep(.6)
    assert geometry()['height']==before['height'], 'Second toggle did not restore content inset'
    for _ in range(3):inject('pair 210 560 250 410')
    inject('tap 300 750')  # before the third pair's 500ms quiet deadline
    time.sleep(2.5)
    assert geometry()['height']==before['height'], 'Interrupted quiet period still toggled'
    # Show toolbar if scroll auto-hide changed it, without changing fullscreen.
    if geometry()['height']==266:
        for _ in range(3):inject('pair 210 560 250 410')
        time.sleep(.6)
    inject('tap 257 230')
    time.sleep(.5)
    assert geometry()['fullscreen'] and geometry()['height']==266, 'Trusted Fullscreen did not hide toolbar'
    for _ in range(3):inject('pair 210 560 250 410')
    time.sleep(.6)
    assert geometry()['fullscreen'] and geometry()['height']==222, 'Immersive gesture exited fullscreen or failed to show toolbar'
    # Change the actual Appearance toggle, not SQLite/CDP DOM state.
    inject('tap 135 40');inject('tap 308 107');inject('tap 221 480');inject('tap 329 40')
    deadline=time.monotonic()+3
    while time.monotonic()<deadline and shell(f'cat {q(WORK+"/toolbar-gesture.enabled")}').strip()!='0':time.sleep(.1)
    assert shell(f'cat {q(WORK+"/toolbar-gesture.enabled")}').strip()=='0', 'Immersive gesture setting did not reach recognizer'
    inject('tap 135 40')  # Close overflow stack; keep fullscreen and toolbar.
    for _ in range(3):inject('pair 210 560 250 410')
    time.sleep(1.5)
    assert geometry()['fullscreen'] and geometry()['height']==222, 'Disabled immersive gesture still toggled'
    # Re-enable through the same native UI and prove policy propagation.
    inject('tap 135 40');inject('tap 308 107');inject('tap 221 480');inject('tap 329 40')
    deadline=time.monotonic()+3
    while time.monotonic()<deadline and shell(f'cat {q(WORK+"/toolbar-gesture.enabled")}').strip()!='1':time.sleep(.1)
    assert shell(f'cat {q(WORK+"/toolbar-gesture.enabled")}').strip()=='1'
    inject('tap 135 40')
    for _ in range(3):inject('pair 210 560 250 410')
    time.sleep(.6)
    assert geometry()['fullscreen'] and geometry()['height']==266, 'Fullscreen toolbar hide failed'
    inject('tap 213 230')
    time.sleep(.5)
    assert not geometry()['fullscreen'], 'Trusted Fullscreen exit failed'
    evidence['gesture_checks']={'passed':True,'successful_clicks':0,'geometry_before':before,'first_toggle':after,'final':geometry()}
def inject(command):
    if args.capture_device_profile=='y02':
        framework_commands=()
        if args.capture_av_actions:
            from native_capture_av_checks import control_center_command
            framework_commands=tuple(control_center_command(capture_profile,opened) for opened in (True,False))
        assert command.startswith('tap ') or command in framework_commands,'Y02 does not admit other input actions'
        assert shell('cat '+q(WORK+'/browser-session')).strip()==session,'Playback session changed before input'
        assert identity and shell('readlink /proc/'+identity['pid']+'/exe').strip()==PKG+'/a/assets/browser-runtime/browser-supervisor'
        actual=stat_identity(shell('cat /proc/'+identity['pid']+'/stat'))
        assert actual['birth']==identity['starttime'] and actual['state'] not in ('T','t','Z','X'),'Playback owner changed before input'
        info=json.loads(shell(q(remote+'/touch-injector')+' '+q(touch_device)+' info'))
        assert (info['name'],info['x_min'],info['x_max'],info['y_min'],info['y_max'],info['slots'],info['active_contacts'])== \
            ('sitronix_ts_spi',0,279,0,935,2,0),'Unmeasured or active Y02 touch input; do not overlap physical input'
        evidence.setdefault('playback_input_checks',[]).append(info)
    shell(q(remote+'/touch-injector')+' '+q(touch_device)+' '+command)
    time.sleep(.3)
def native_frame_stats():
    endpoint=shell('cat '+q(WORK+'/capture-endpoint')).strip()
    assert endpoint.startswith('/run/pen-browser-'+session+'-') and endpoint.endswith('/capture.sock')
    raw=shell('LD_LIBRARY_PATH='+q(PKG+'/a/assets/browser-runtime/lib')+' '+q(remote+'/capture')+' '+q(endpoint)+' --stats; echo STATS_STATUS:$?').strip().splitlines()
    assert len(raw)==2 and raw[-1]=='STATS_STATUS:0','Frame statistics unavailable; do not substitute RAF'
    return json.loads(raw[0])
def native_frame_trace(operation):
    assert operation in ('start','stop','read')
    endpoint=shell('cat '+q(WORK+'/capture-endpoint')).strip()
    assert endpoint.startswith('/run/pen-browser-'+session+'-') and endpoint.endswith('/capture.sock')
    flag='--trace' if operation=='read' else '--trace-'+operation
    raw=shell('LD_LIBRARY_PATH='+q(PKG+'/a/assets/browser-runtime/lib')+' '+q(remote+'/capture')+' '+q(endpoint)+' '+flag+'; echo TRACE_STATUS:$?').strip().splitlines()
    assert len(raw)==2 and raw[-1]=='TRACE_STATUS:0','Native frame trace unavailable'
    return json.loads(raw[0])
media_cpu_samples=0
def media_native_sample():
    global media_cpu_samples
    # Kernel playback state is evidence, not a promise of audible output or
    # system-volume integration. Do not change mixer controls during this trial.
    sample={'alsa':shell('cat /proc/asound/card*/pcm*p/sub*/status 2>/dev/null || true'),
            'mem_available_kb':shell("awk '/^MemAvailable:/ {print $2}' /proc/meminfo").strip()}
    if args.gpu_actions or args.mpp_actions:
        rows=[]
        runtime=PKG+'/a/assets/browser-runtime'
        for pid in shell('pidof pen_browser || true').split():
            assert pid.isdecimal()
            if shell(f'readlink /proc/{pid}/exe').strip()!=runtime+'/pen_browser':continue
            command=shell(f"tr '\\000' ' ' < /proc/{pid}/cmdline")
            if '--type=gpu-process' not in command.split():continue
            birth=stat_identity(shell(f'cat /proc/{pid}/stat'))['birth']
            maps=shell(f'cat /proc/{pid}/maps').splitlines()
            libraries=sorted({line.split()[-1] for line in maps if '/libv4l-rkmpp.so' in line or '/librockchip_mpp.so' in line or '/libpen_mpp.so' in line})
            fd_snapshot=snapshot_fds(shell,remote+'/proc-fds',pid,birth,runtime+'/pen_browser') if fd_probe else None
            has_mpp=fd_snapshot['mpp_fds']>0 if fd_snapshot else device_fd_present(shell,pid,birth,'/dev/mpp_service')
            nodes=['/dev/mpp_service'] if has_mpp else []
            final=shell(f'cat /proc/{pid}/stat')
            identity=stat_identity(final)
            assert identity['birth']==birth and identity['state'] not in ('Z','T','t'),'GPU exited or changed identity during decode sampling'
            row={'pid':int(pid),'birth':birth,'libraries':libraries,'nodes':nodes}
            if fd_snapshot:row['fd_snapshot']=fd_snapshot
            rows.append(row)
        sample['gpu_decode']=rows
    if args.cpu_vpu_actions:
        if media_cpu_samples in (0,11):
            from native_media_cpu import sample_cpu
            profile=sample_cpu(shell,PKG+'/a/assets/browser-runtime')
            profile['kms']=native_frame_stats()
            evidence.setdefault('cpu_vpu_profile',[]).append(profile)
        media_cpu_samples+=1
    if args.volume_actions:
        audio=[];runtime=PKG+'/a/assets/browser-runtime'
        for candidate in shell('pidof pen_browser || true').split():
            assert candidate.isdecimal()
            command=shell("tr '\\000' ' ' < /proc/"+candidate+'/cmdline')
            if '--utility-sub-type=audio.mojom.AudioService' not in command:continue
            if shell('readlink /proc/'+candidate+'/exe').strip()!=runtime+'/pen_browser':continue
            birth=stat_identity(shell('cat /proc/'+candidate+'/stat'))['birth']
            maps=shell('cat /proc/'+candidate+'/maps').splitlines()
            libraries=sorted({line.split()[-1] for line in maps if '/libasound.so' in line or '/libasound_module_pcm_rockaa.so' in line})
            playback_fds=[line for line in shell('ls -l /proc/'+candidate+'/fd').splitlines() if ' -> /dev/snd/pcmC0D0p' in line]
            nodes=sorted({line.split(' -> ',1)[-1] for line in playback_fds})
            final=shell('cat /proc/'+candidate+'/stat')
            identity=stat_identity(final)
            assert identity['birth']==birth and identity['state'] not in ('Z','T','t'),'Audio process exited or changed identity during observation'
            audio.append({'pid':int(candidate),'birth':birth,'libraries':libraries,'playback_nodes':nodes,'playback_fd_count':len(playback_fds)})
        sample['audio_output']=audio
    return sample
def profile_capture(name):
    endpoint=shell(f'cat {q(WORK+"/capture-endpoint")}').strip()
    assert endpoint.startswith('/run/pen-browser-'+session+'-') and endpoint.endswith('/capture.sock')
    path=remote+'/'+name+'.png'
    shell(f'LD_LIBRARY_PATH={q(PKG+"/a/assets/browser-runtime/lib")} {q(remote+"/capture")} {q(endpoint)} /dev/dri/card0 {q(path)}')
    adb('pull',path,args.output/(name+'.png'))
def first_sku_keyboard_capture(stage,request):
    assert args.profile_actions or args.keyboard_cycles
    assert re.fullmatch(r'ready-[0-9]{1,2}|pinyin|selected|deleted|edited',stage)
    current=json.loads(shell('cat '+q(WORK+'/keyboard/requests/current.json')))
    assert current.get('id')==request['id'] and current.get('session')==session
    assert current.get('kind')==('new_profile' if args.profile_actions else 'web_input') and current.get('text')==request.get('text')
    assert shell('cat '+q(WORK+'/input-enabled')).strip()=='0','The system keyboard must own input'
    tag=hashlib.sha256(request['id'].encode()).hexdigest()[:16]
    name=('profile-keyboard-' if args.profile_actions else 'web-keyboard-')+tag+'-'+stage+'.png';path=remote+'/'+name
    shell('miniapp_cli capture '+q(path));adb('pull',path,args.output/name)
    return args.output/name
def first_sku_keyboard_actor(request,purpose):
    from native_first_sku_chinese_keyboard import MeasuredChineseKeyboard
    progress=dict(purpose=purpose);evidence.setdefault('first_sku_chinese_keyboard',[]).append(progress)
    def current():
        raw=shell('cat '+q(WORK+'/keyboard/requests/current.json')+' 2>/dev/null || true').strip()
        return json.loads(raw) if raw else None
    return MeasuredChineseKeyboard(request,session,current,lambda:shell('cat '+q(WORK+'/input-enabled')).strip()=='0',
        lambda x,y:inject(f'tap {x} {y}'),lambda stage:first_sku_keyboard_capture(stage,request),progress)
def first_sku_chinese_entry(request):
    return first_sku_keyboard_actor(request,'chinese').type_nihao()
def touch_actions(round_number):
    deadline=time.monotonic()+10
    value=None
    while time.monotonic()<deadline:
        try: value=observe()
        except Exception: pass
        if value and value.get('events') and shell(f'cat {q(WORK+"/input-enabled")}').strip()=='1': break
        time.sleep(.2)
    assert value and value.get('events'), 'Expected local input fixture'
    initial=value['events']['clicks']
    inject('tap 257 760')
    clicked=observe()
    assert clicked['events']['clicks']==initial+1 and clicked['events']['trusted'], clicked
    if round_number==0:
        admission_clicks=clicked['events']['clicks']
        # Isolate the real pending-clearance window: only this test app's gate
        # is changed, visibility checks remain active, and no DOM is modified.
        for _ in range(3):
            shell(f'printf 0 > {q(WORK+"/input-enabled")}')
            time.sleep(.35)
            inject('admit-tap '+q(WORK+'/input-enabled')+' 257 760')
            time.sleep(.15)
            admission_clicks+=1
            assert observe()['events']['clicks']==admission_clicks,'Tap was dropped during verified visibility clearance'
        evidence['admission_checks']={'immediate_gate_taps':3,'passed':True}
    if round_number==0:
        inject('swipe 293 359 173 359 16 400')
        assert observe()['scroll']>50, 'Physical drag did not scroll'
        inject('pair 210 560 250 410')
        # A single pair is a failed triple candidate; wait for timed replay.
        time.sleep(1.2)
        assert observe()['events']['maxTouches']==2, 'Missing native multitouch'
        keyboard_before=shell(f'grep -c "Pen keyboard request id=" {q(WORK+"/chromium.log")} || true').strip()
        # Open/close the real framework control center, without clicking its settings.
        for points in ([114,144,184,224,264,304],[376,350,304,254,204,154,114]):
            before=observe()['events']['clicks']
            try:
                shell(f'send_event touch press {points[0]} 480')
                for point in points[1:]: time.sleep(.06); shell(f'send_event touch slip {point} 480')
            finally: shell('send_event touch release')
            time.sleep(.6)
            if points[0]==114:
                down_before=observe()['events']['down']
                inject('tap 363 535')
                assert observe()['events']['down']==down_before and observe()['events']['clicks']==before, 'Covered control-center tap leaked to web'
                shell(f'miniapp_cli capture {q(remote+"/control-center.png")}')
                adb('pull',remote+'/control-center.png',args.output/'control-center.png')
        inject('tap 257 760')
        assert observe()['events']['clicks']==before+1, 'Input did not recover after control center'
        keyboard_after=shell(f'grep -c "Pen keyboard request id=" {q(WORK+"/chromium.log")} || true').strip()
        assert keyboard_after==keyboard_before, 'Dragging/opening control center unexpectedly opened keyboard'
        if args.gesture_actions:gesture_actions()
    else:
        inject('tap 257 510')
        deadline=time.monotonic()+6
        while time.monotonic()<deadline:
            if shell(f'cat {q(WORK+"/input-enabled")}').strip()=='0': break
            time.sleep(.1)
        assert shell(f'cat {q(WORK+"/input-enabled")}').strip()=='0','IME did not revoke host input'
        time.sleep(2)
        shell(f'miniapp_cli capture {q(remote+"/keyboard.png")}')
        adb('pull',remote+'/keyboard.png',args.output/'keyboard.png')
        inject('tap 225 912')
        inject('tap 339 64')
        deadline=time.monotonic()+8
        while time.monotonic()<deadline:
            if observe()['value']=='q': break
            time.sleep(.2)
        assert observe()['value']=='q','Physical keyboard text did not reach native focused input'
    evidence.setdefault('touch_checks',[]).append({'round':round_number,'observed':observe(),'verified':True})
try:
    if args.capture_audio_actions or args.capture_av_actions:
        from native_capture_audio_checks import owned_mic_route,run_capture_audio_checks
        candidate=owned_mic_route(shell,evidence,capture_profile)
        candidate.__enter__();mic_route=candidate
    if args.capture_camera_actions or args.capture_av_actions:
        from native_capture_camera_checks import owned_camera_format,run_capture_camera_checks
        candidate=owned_camera_format(shell,evidence,capture_profile)
        candidate.__enter__();camera_format=candidate
    shell(f'mkdir -m 700 {q(remote)}')
    if args.privacy_cache_actions or args.capture_denial_actions or args.capture_consent_actions or args.capture_audio_actions or args.capture_camera_actions or args.capture_av_actions or args.ime_limits_iframe_actions or args.ime_child_crash_actions or args.dialog_extended_actions or args.hevc_actions or startup_loopback or iframe_loopback:
        from device_privacy_fixture import DevicePrivacyFixture
        device_fixture=DevicePrivacyFixture(args.serial,adb,shell,args.media_fixture_directory.resolve(strict=True),remote,args.output,
            ('hevc-seat.html','hevc-main8.mp4','hevc-fragmented.mp4','hevc-packets.json') if args.hevc_actions else ('capture-frame.html',) if args.capture_frame_actions else ('capture-av.html','capture-encode.js') if args.capture_av_actions else ('capture-camera.html',) if args.capture_camera_actions else ('capture-audio.html',) if args.capture_audio_actions else ('capture-consent.html',) if args.capture_consent_actions else ('ime-controls.html',) if args.ime_limits_iframe_actions or args.ime_child_crash_actions else ('dialog-seat.html',) if args.dialog_extended_actions else ('settings-seat.html',) if startup_loopback else ('input-seat.html','native-ime-seat-frame.html') if iframe_loopback else None,
            deadline_seconds=1800 if args.capture_rtc_soak_seconds else 600)
        evidence['device_fixture']=device_fixture.start()
    elif args.media_fixture_directory:
        from native_media_checks import start_fixture_server
        files=('dialog-seat.html',) if args.dialog_actions else ('library-seat.html',) if args.library_actions else ('ime-controls.html',) if args.ime_controls_actions else ('touch-latency.html',) if args.latency_actions else ('compare-scroll.html',) if args.performance_actions else ('settings-seat.html',) if args.settings_actions or args.startup_actions else ('data-seat.html',) if args.profile_actions or args.profile_transition_actions or args.migration_actions or args.storage_actions else ('media-seat.html','test-720p30.mp4') if args.media_actions else ('input-seat.html',)
        if args.mse_actions:
            from native_mse_checks import MSE_FILES
            files=MSE_FILES
        if args.iframe_actions:files=('input-seat.html','native-ime-seat-frame.html')
        fixture_server,fixture_thread=start_fixture_server(args.media_fixture_directory.resolve(strict=True),fixture_url,files)
        if args.profile_renderer_crash_actions:
            evidence['profile_renderer_fixture_sha256']=hashlib.sha256((args.media_fixture_directory/'data-seat.html').read_bytes()).hexdigest()
        if args.latency_actions:
            evidence['latency_fixture_sha256']=hashlib.sha256((args.media_fixture_directory/'touch-latency.html').read_bytes()).hexdigest()
        if args.ime_controls_actions:
            evidence['ime_controls_fixture_sha256']=hashlib.sha256((args.media_fixture_directory/'ime-controls.html').read_bytes()).hexdigest()
    adb('push', args.archive, remote + '/test.amr')
    installed = True  # Own this fresh installation even if its CLI reply times out.
    result = shell(f'miniapp_cli install {q(remote + "/test.amr")}',timeout=180)
    assert '"ret": 0' in result, result
    evidence['install_response_confirmed']=True
    if args.capture_native_tests_dir:
        from native_capture_backend_checks import run_capture_backend_checks
        run_capture_backend_checks(args.capture_native_tests_dir,adb,shell,remote,
            PKG+'/a/assets/browser-runtime',args.output,capture_profile,evidence)
    if args.fresh_keyboard_probe:
        assert args.touch_actions and receipt.get('keyboard_backend')=='auto'
        original=WORK+'/keyboard/backend.json'
        backend_backup=original+'.trial-'+tag
        if shell(f'test -f {q(original)} && echo present || true').strip():
            adb('pull',original,args.output/'backend-before.json')
            shell(f'mv {q(original)} {q(backend_backup)}')
    if args.touch_actions:
        assert not any('tcp:19381' in line for line in adb('forward','--list').splitlines()), 'CDP port already owned'
        adb('forward','tcp:19381','tcp:9222'); forwarded=True
        project=PROJECT
        injector=args.output/'touch-injector'
        subprocess.run(['clang-18','--target=aarch64-linux-gnu','--sysroot=/srv/wpe-build/sdk/debian12-arm64',
            '-fuse-ld=lld-18','-O2','-std=c11','-Wall','-Wextra','-Werror',
            str(project/'tools/diagnostics/evdev_touch_injector.c'),'-o',str(injector)],check=True)
        subprocess.run(['node',str(project/'scripts/verify_elf_abi.mjs'),str(injector)],cwd=project,check=True)
        evidence['injector_sha256']=hashlib.sha256(injector.read_bytes()).hexdigest()
        adb('push',injector,remote+'/touch-injector')
        shell(f'chmod 755 {q(remote+"/touch-injector")}')
    if fd_probe:
        adb('push',fd_probe,remote+'/proc-fds')
        shell('chmod 700 '+q(remote+'/proc-fds'))
        assert shell('sha256sum '+q(remote+'/proc-fds')).split()[0]==evidence['fd_probe']['binary_sha256']
    adb('push', args.capture_tool, remote + '/capture')
    assert shell('sha256sum '+q(remote+'/capture')).split()[0]==capture_tool_evidence['sha256'], \
        'Capture helper transport differs from the sealed platform build'
    shell(f'chmod 755 {q(remote + "/capture")}')
    shell(f'miniapp_cli start {APP} index')
    time.sleep(1)
    assert stopped(), 'Launcher must not start browser'
    if args.capture_consent_actions:
        shell('mkdir -p '+q(WORK)+'; chmod 700 '+q(WORK)+'; printf "consent-only\\n" > '+
            q(WORK+'/capture-consent-probe')+'; chmod 600 '+q(WORK+'/capture-consent-probe'))
    if args.capture_source=='diagnostic' and (args.capture_audio_actions or args.capture_av_actions):
        shell('mkdir -p '+q(WORK)+'; chmod 700 '+q(WORK)+'; printf "'+capture_profile.endpoint+'\\n" > '+
            q(WORK+'/capture-audio-device')+'; chmod 600 '+q(WORK+'/capture-audio-device'))
    if args.capture_source=='diagnostic' and (args.capture_camera_actions or args.capture_av_actions):
        shell('mkdir -p '+q(WORK)+'; chmod 700 '+q(WORK)+'; printf "'+capture_profile.camera+'\\n" > '+
            q(WORK+'/capture-camera-device')+'; chmod 600 '+q(WORK+'/capture-camera-device'))
    if args.profile_transition_actions:
        from native_profile_transition_checks import prepare_transition_fixture
        transition_helper=prepare_transition_fixture(project,args.output,remote,WORK,PKG+'/a/assets/browser-runtime',fixture_url,adb,shell,evidence,args.profile_mode_failure_actions)
    if args.startup_actions or args.library_actions or args.tab_departure_actions or args.renderer_crash_actions:
        helper=args.output/'startup-fixture'
        sdk=Path('/srv/wpe-build/sdk/debian12-arm64')
        subprocess.run(['clang++-18','--target=aarch64-buildroot-linux-gnu',
            '--gcc-toolchain=/srv/wpe-build/sdk/toolchains/aarch64--glibc--stable-2018.11-1',
            '--sysroot='+str(sdk),'-fuse-ld=lld-18','-std=c++17','-O2','-Wall','-Wextra','-Werror',
            '-I'+str(project/'chromium/embedder'),'-I'+str(sdk/'usr/include/glib-2.0'),
            '-I'+str(sdk/'usr/lib/aarch64-linux-gnu/glib-2.0/include'),
            str(project/'chromium/tests/browser_startup_fixture.cc'),str(project/'chromium/embedder/pen_browser_store.cc'),
            '-lsqlite3','-lglib-2.0','-o',str(helper)],check=True)
        subprocess.run(['node',str(project/'scripts/verify_elf_abi.mjs'),str(helper)],cwd=project,check=True)
        adb('push',helper,remote+'/startup-fixture');shell('chmod 755 '+q(remote+'/startup-fixture'))
        shell('mkdir -p '+q(WORK)+'; chmod 700 '+q(WORK))
        created=shell('LD_LIBRARY_PATH='+q(PKG+'/a/assets/browser-runtime/lib')+' '+q(remote+'/startup-fixture')+' '+q(WORK+'/chromium')+' '+q(fixture_url)+(' crash' if args.renderer_crash_actions else ' departure' if args.tab_departure_actions else ' library' if args.library_actions else '')+'; echo FIXTURE_STATUS:$?').strip()
        assert created=='STARTUP_FIXTURE_CREATED\nFIXTURE_STATUS:0',created
        evidence['startup_fixture']={'helper_sha256':hashlib.sha256(helper.read_bytes()).hexdigest(),
            'fresh_production_store_seed':True,'explicit_navigation':args.tab_departure_actions,'not_ui_persistence_evidence':True}
        if args.library_actions:
            source=args.media_fixture_directory/'library-seat.html'
            adb('push',source,remote+'/history-file.html')
            evidence['history_file_fixture_sha256']=hashlib.sha256(source.read_bytes()).hexdigest()
    for round_number in range(args.rounds):
        previous_session=evidence['rounds'][-1]['session'] if evidence['rounds'] else ''
        if args.ime_home_actions and round_number:
            shell(f'miniapp_cli start {APP} index')
            time.sleep(.5)
            assert stopped(),'Launcher must not restart the preceding Home session'
        started = time.monotonic()
        shell(f'miniapp_cli start {APP} frame')
        deadline = time.monotonic() + 30
        session = ready = ''
        identity=None
        while time.monotonic() < deadline:
            session = shell(f'cat {q(WORK + "/browser-session")} 2>/dev/null || true').strip()
            ready = shell(f'cat {q(WORK + "/browser-ready")} 2>/dev/null || true').strip()
            payload=shell(f'cat {q(WORK+"/browser.pid")} 2>/dev/null || true')
            candidate=presented_identity(session,ready,payload,previous_session,PKG+'/a/assets/browser-runtime',WORK)
            if candidate:
                pid=int(candidate['pid'])
                if (shell(f'readlink /proc/{pid}/exe 2>/dev/null || true').strip()==PKG+'/a/assets/browser-runtime/browser-supervisor' and
                    shell(f"awk '{{print $22}}' /proc/{pid}/stat 2>/dev/null || true").strip()==candidate['starttime']):
                    identity=candidate;break
            time.sleep(.25)
        assert identity, 'No newly presented UI with a complete live native identity'
        ready_seconds = time.monotonic() - started
        if args.capture_source=='system':
            for name in ('capture-consent-probe','capture-camera-device','capture-audio-device'):
                shell('test ! -e '+q(WORK+'/'+name)+' -a ! -L '+q(WORK+'/'+name))
            assert 'Pen capture discovery: supported=1 audio=1 camera=1 ambiguous_audio=0 ambiguous_camera=0' in shell('cat '+q(WORK+'/chromium.log'))
        pid = int(identity['pid'])
        executable = shell(f'readlink /proc/{pid}/exe').strip()
        assert executable == PKG + '/a/assets/browser-runtime/browser-supervisor', executable
        assert int(identity['pgid']) == pid
        assert shell(f"awk '{{print $22}}' /proc/{pid}/stat").strip() == identity['starttime']
        assert shell('pidof miniapp').strip() == miniapp
        assert shell(f"awk '{{print $3}}' /proc/{miniapp}/stat").strip() not in ('T', 't')
        if args.capture_host_diagnostics:
            from capture_host_probe import CaptureHostProbe
            capture_host_probe=CaptureHostProbe(args.serial,shell,adb,remote,WORK,session,args.output)
            evidence['capture_host_probe']={}
            evidence['capture_host_probe'].update(capture_host_probe.start())
        if args.gpu_actions and not (args.media_actions or args.performance_actions or args.latency_actions or args.hevc_actions): gpu_actions()
        # Touch events in a cross-site frame do not bubble to the parent's
        # counters. Keep that keyboard trial separate from parent touch checks.
        if args.touch_actions and not (args.iframe_actions or args.media_actions or args.hevc_actions or args.profile_actions or args.profile_transition_actions or args.migration_actions or args.settings_actions or args.storage_actions or args.startup_actions or args.performance_actions or args.latency_actions or args.ime_controls_actions or args.library_actions or args.capture_denial_actions or args.capture_consent_actions or args.capture_audio_actions or args.capture_camera_actions or args.capture_av_actions or args.dialog_actions): touch_actions(round_number)
        if args.hevc_actions:
            from native_hevc_checks import run_hevc_checks
            hevc_sender=run_hevc_checks('http://127.0.0.1:19381',shell,inject,WORK,PKG+'/a/assets/browser-runtime',args.serial,evidence,capture_profile,args.gpu_actions,
                rtc_tools=args.hevc_rtc_host_tools,fixture_directory=args.media_fixture_directory,output=args.output,
                audio_graph=args.hevc_rtc_audio_graph or 'element',audio_trace=args.hevc_rtc_audio_trace,
                audio_close=args.hevc_rtc_audio_close,audio_cycle=args.hevc_rtc_audio_cycle)
        if args.tab_departure_actions:
            from native_tab_departure_checks import run_tab_departure_checks
            run_tab_departure_checks('http://127.0.0.1:19381',shell,inject,WORK,evidence,profile_capture)
        elif args.dialog_actions:
            from native_dialog_checks import run_dialog_checks
            run_dialog_checks('http://127.0.0.1:19381',shell,inject,WORK,session,evidence,profile_capture,args.dialog_extended_actions)
        if args.profile_transition_actions:
            from native_profile_transition_checks import run_profile_transition_checks,run_profile_mode_failure_checks
            if args.profile_home_actions:
                pass  # The common pre-Home capture must precede the blocked transition.
            elif args.profile_renderer_crash_actions:
                from native_profile_crash_checks import run_profile_crash_checks
                run_profile_crash_checks('http://127.0.0.1:19381',shell,inject,WORK,PKG+'/a/assets/browser-runtime',
                    remote,transition_helper,session,evidence,args.serial,args.output,profile_capture)
                if args.gpu_actions:gpu_actions()
            elif args.profile_mode_failure_actions:
                run_profile_mode_failure_checks(shell,inject,WORK,session,evidence)
            else:
                run_profile_transition_checks(shell,inject,WORK,PKG+'/a/assets/browser-runtime',remote,transition_helper,identity,session,evidence,args.serial,args.output)
        if args.capture_denial_actions:
            from native_capture_denial_checks import run_capture_denial_checks
            run_capture_denial_checks('http://127.0.0.1:19381',shell,inject,WORK,evidence)
        if args.capture_consent_actions:
            from native_capture_consent_checks import run_capture_consent_checks,validate_capture_consent_cleanup
            run_capture_consent_checks('http://127.0.0.1:19381',shell,inject,WORK,evidence,profile_capture)
        if args.capture_audio_actions:
            run_capture_audio_checks('http://127.0.0.1:19381',shell,inject,WORK,evidence,profile_capture)
        if args.capture_camera_actions:
            run_capture_camera_checks('http://127.0.0.1:19381',shell,inject,WORK,PKG+'/a/assets/browser-runtime',session,evidence)
        if args.capture_av_actions:
            if args.capture_gpu_actions:
                from native_capture_encode_checks import check_capture_gpu
                def capture_gpu_scope():
                    return json.loads(subprocess.check_output([sys.executable,str(Path(__file__).with_name('collect_gpu_scope.py')),
                        '--serial',args.serial,'--runtime',PKG+'/a/assets/browser-runtime','--scope','scoped'],
                        stdin=subprocess.DEVNULL,text=True,timeout=45))
                def capture_gpu_sample():
                    return check_capture_gpu('http://127.0.0.1:19381',capture_gpu_scope())
                assert shell(f'cat {q(WORK+"/gpu-profile")}').strip()=='gpu','Capture must not silently fall back to CPU'
                evidence['capture_gpu_checks']=[capture_gpu_sample()]
            if args.capture_frame_actions:
                from native_capture_frame_checks import run_capture_frame_checks
                run_capture_frame_checks('http://127.0.0.1:19381',shell,inject,WORK,evidence)
            elif args.capture_encode_actions:
                from native_capture_encode_checks import run_capture_encode_checks
                gpu_loss_check=None
                if args.capture_rtc_gpu_loss_actions:
                    from native_capture_gpu_loss import run_capture_gpu_loss
                    def gpu_loss_check(client,read,before,result):
                        run_capture_gpu_loss('http://127.0.0.1:19381',client,read,before,shell,WORK,
                            PKG+'/a/assets/browser-runtime',session,identity,capture_gpu_scope,result)
                resource_sampler=None
                if args.capture_rtc_soak_seconds:
                    from native_media_resources import sample_media_resources
                    def resource_sampler():
                        value=sample_media_resources(shell,PKG+'/a/assets/browser-runtime',
                            lambda pid,birth,exe:snapshot_fds(shell,remote+'/proc-fds',pid,birth,exe))
                        if args.capture_rtc_object_checks:
                            from native_fd_snapshot import snapshot_dma_objects,dma_object_summary
                            gpu=value['gpu']
                            details=snapshot_dma_objects(shell,remote+'/proc-fds',gpu['pid'],gpu['birth'],PKG+'/a/assets/browser-runtime/pen_browser')
                            gpu['dma_object_snapshot']=details
                            gpu['dma_object_summary']=dma_object_summary(details)
                        return value
                run_capture_encode_checks('http://127.0.0.1:19381',shell,inject,WORK,evidence,capture_profile,
                    require_hardware=args.capture_hw_encoder_actions,automatic_finalization=args.capture_auto_finalize_actions,
                    paused_finalization=args.capture_paused_finalize_actions,rtc_soak_seconds=args.capture_rtc_soak_seconds,
                    resource_sampler=resource_sampler,object_checks=args.capture_rtc_object_checks,release_checks=args.capture_rtc_release_checks,
                    heap_checks=args.capture_rtc_heap_checks,
                    allocator_trace_path=args.output/'capture-allocators.json' if args.capture_rtc_allocator_trace else None,
                    native_samples_output=args.output if args.capture_rtc_native_sampling else None,
                    gpu_loss_check=gpu_loss_check,native_gc_diagnostic=args.capture_rtc_gc_diagnostic)
            else:
                from native_capture_av_checks import run_capture_av_checks
                run_capture_av_checks('http://127.0.0.1:19381',shell,inject,WORK,PKG+'/a/assets/browser-runtime',session,evidence,capture_profile)
            if args.capture_gpu_actions:evidence['capture_gpu_checks'].append(capture_gpu_sample())
        if args.library_actions:
            from native_library_checks import run_library_checks
            run_library_checks('http://127.0.0.1:19381',round_number,fixture_url,shell,inject,WORK,evidence,profile_capture,
                               'file://'+remote+'/history-file.html')
        if args.ime_controls_actions:
            from native_ime_controls_checks import run_ime_controls_checks
            def publish_keyboard_peer(request,suffix,payload):
                assert re.fullmatch(r'[a-zA-Z0-9_-]{1,96}',request['id']) and suffix in ('.cancel','.ok','.update')
                response=args.output/(('negative-' if args.stale_keyboard_actions else 'limit-peer-')+request['id']+suffix)
                response.write_text(json.dumps(payload));response.chmod(0o600)
                pending=WORK+'/keyboard/responses/'+request['id']+suffix+'.pending'
                adb('push',response,pending);shell('chmod 600 '+q(pending)+'; mv '+q(pending)+' '+q(pending.removesuffix('.pending')))
            if args.ime_literal_actions:
                from native_ime_literal_checks import run_ime_literal_checks
                run_ime_literal_checks('http://127.0.0.1:19381',shell,inject,WORK,session,evidence)
            elif args.ime_child_crash_actions:
                from native_child_crash_checks import run_child_crash_checks
                run_child_crash_checks('http://127.0.0.1:19381',shell,inject,WORK,PKG+'/a/assets/browser-runtime',
                    session,evidence,profile_capture,publish_keyboard_peer)
            elif args.renderer_crash_actions:
                from native_renderer_failure_checks import run_renderer_failure_checks
                run_renderer_failure_checks('http://127.0.0.1:19381',shell,inject,WORK,PKG+'/a/assets/browser-runtime',
                    session,evidence,profile_capture,publish_keyboard_peer,abort_recovery=args.renderer_abort_actions)
            elif args.ime_focus_actions:
                from native_ime_focus_checks import run_ime_focus_checks
                run_ime_focus_checks('http://127.0.0.1:19381',shell,inject,WORK,session,evidence,publish_keyboard_peer)
            elif args.ime_limits_actions:
                from native_ime_limit_checks import run_ime_limit_checks
                run_ime_limit_checks('http://127.0.0.1:19381',shell,inject,WORK,session,evidence,args.ime_limits_iframe_actions,publish_keyboard_peer)
            else:
                run_ime_controls_checks('http://127.0.0.1:19381',shell,inject,WORK,session,evidence,
                    publish_keyboard_peer if args.stale_keyboard_actions or args.ime_preview_cancel_actions or (args.ime_home_actions and round_number) else None,
                    backend=args.ime_backend,preview_cancel=args.ime_preview_cancel_expect,
                    stale_session=evidence['ime_home'][-1]['session'] if args.ime_home_actions and round_number else '')
            if args.gpu_actions:gpu_actions()
        if args.latency_actions:
            from native_latency_checks import run_latency_checks
            run_latency_checks('http://127.0.0.1:19381',inject,evidence,round_number,
                args.gpu_actions,PKG+'/a/assets/browser-runtime',args.serial)
        if args.performance_actions:
            from native_performance_checks import run_performance_checks
            run_performance_checks('http://127.0.0.1:19381',shell,PKG+'/a/assets/browser-runtime',native_frame_stats,evidence,round_number,miniapp,birth,args.gpu_actions,args.serial,performance_sampling_plan[round_number],args.output,native_frame_trace if args.performance_trace else None)
        if args.startup_actions:
            from native_startup_checks import run_startup_checks
            def publish_editor(request,payload):
                response=args.output/('editor-'+request['id']+'.json');response.write_text(json.dumps(payload))
                pending=WORK+'/keyboard/responses/'+request['id']+'.ok.pending'
                adb('push',response,pending);shell('chmod 600 '+q(pending)+'; mv '+q(pending)+' '+q(pending.removesuffix('.pending')))
            run_startup_checks('http://127.0.0.1:19381',round_number,shell,inject,WORK,session,fixture_url,evidence,profile_capture,publish_editor)
        if args.storage_actions:
            from native_storage_checks import storage_write
            storage_started=storage_write('http://127.0.0.1:19381',round_number,receipt['test_url'],inject,evidence,round_number+1==args.rounds)
        if args.settings_actions:
            from native_settings_checks import run_settings_checks
            run_settings_checks('http://127.0.0.1:19381',round_number,shell,inject,WORK,evidence,profile_capture,args.web_settings_actions)
        if args.migration_actions:
            run_migration_ui('http://127.0.0.1:19381',round_number,receipt['test_url'],shell,inject,WORK,migration_source,migration_before,evidence,profile_capture)
        if args.profile_actions:
            from native_profile_checks import run_profile_checks
            run_profile_checks('http://127.0.0.1:19381',round_number,receipt['test_url'],shell,inject,WORK,identity,session,evidence,profile_capture,args.privacy_actions,args.privacy_cache_actions,
                enter_name=first_sku_chinese_entry,capture_before_create=args.profile_input_observation)
        if args.media_actions:
            from native_media_checks import run_media_checks
            volume=None
            if args.volume_actions:
                from native_volume_checks import system_volume_trial
                volume=lambda observe:system_volume_trial(shell,observe,evidence)
            if args.mse_actions:
                from native_mse_checks import run_mse_checks,verify_mse_header,mse_touch_point
                from native_media_resources import sample_media_resources
                def mse_tap(rect):
                    x,y=mse_touch_point(rect,capture_profile);inject(f'tap {x} {y}')
                run_mse_checks('http://127.0.0.1:19381',mse_tap,media_native_sample,evidence,args.mse_cycles,
                    lambda:sample_media_resources(shell,PKG+'/a/assets/browser-runtime',
                        (lambda pid,birth,exe:snapshot_fds(shell,remote+'/proc-fds',pid,birth,exe)) if fd_probe else None),
                    accelerated=args.gpu_actions,frame_verify=(lambda frame:verify_mse_header(args.media_fixture_directory,
                        frame,evidence['mse_samples'],args.mse_codec or 'h264')) if args.cpu_vpu_mse_actions or args.mse_codec=='hevc' else None,
                    codec=args.mse_codec or 'h264',decoder_log=lambda:shell('cat '+q(WORK+'/chromium.log')))
            else:
                run_media_checks('http://127.0.0.1:19381',args.media_actions,args.gpu_actions,
                    lambda:inject('tap 257 760'),media_native_sample,evidence,args.media_color_actions,volume,args.media_transition_actions)
            if args.clean_cpu_actions:
                from native_distribution_checks import check_clean_cpu
                check_clean_cpu('http://127.0.0.1:19381',shell,args.serial,PKG+'/a/assets/browser-runtime',WORK,evidence)
            if args.volume_actions:
                rows=evidence['media_checks']['samples'][-1]['native']['audio_output']
                from native_media_checks import validate_audio_route
                evidence['system_volume']['audio_route_pids']=validate_audio_route(rows,PKG+'/a/assets/browser-runtime')
                if args.audio_mixer_actions:
                    from native_audio_mixer_checks import validate_audio_mixer
                    evidence['audio_mixer_checks']=validate_audio_mixer(shell('cat '+q(WORK+'/chromium.log')),
                        evidence['media_checks'],evidence['system_volume'],PKG+'/a/assets/browser-runtime')
            if args.gpu_actions or args.cpu_vpu_actions or args.cpu_vpu_rtc_actions or args.cpu_vpu_mse_actions:
                scope_mode='cpu-vpu' if args.cpu_vpu_actions or args.cpu_vpu_rtc_actions or args.cpu_vpu_mse_actions else 'scoped'
                if args.cpu_vpu_mse_actions and args.mse_cycles==10:
                    assert evidence['media_checks']['resource_summary']['verified']
                    released=evidence['media_checks']['resource_cycles'][-1]['released_page']
                    assert released['readyState']=='none' and released['paused']
                    scope_mode='cpu-vpu-released'
                scope=json.loads(subprocess.check_output([sys.executable,str(Path(__file__).with_name('collect_gpu_scope.py')),
                    '--serial',args.serial,'--runtime',PKG+'/a/assets/browser-runtime','--scope',scope_mode],
                    stdin=subprocess.DEVNULL,text=True,timeout=45))
                evidence['media_gpu_scope']=scope
            if args.mpp_actions:
                from native_media_checks import validate_mpp
                evidence['mpp_checks']=validate_mpp(evidence['media_checks']['media_events'],
                    evidence['media_checks']['samples'],shell(f'cat {q(WORK+"/chromium.log")}'),PKG+'/a/assets/browser-runtime',
                    'mse' if args.mse_actions else args.media_actions,receipt.get('mpp_backend','legacy'))
                if args.gpu_actions and receipt.get('mpp_backend')=='direct':
                    from native_media_checks import validate_gpu_mpp_output
                    evidence['gpu_mpp_output']=validate_gpu_mpp_output(shell('cat '+q(WORK+'/chromium.log')),args.mse_codec or 'h264')
                if args.cpu_vpu_rtc_actions:
                    from native_distribution_checks import check_clean_vpu
                    check_clean_vpu(shell,PKG+'/a/assets/browser-runtime',WORK,evidence)
                    log=shell('cat '+q(WORK+'/chromium.log'))
                    initializations=re.findall(r'PenMppVideoDecoder initialized[^\n]*low_delay=1 output=(\w+)',log)
                    assert initializations and set(initializations)=={'shm'},'RTC did not use low-delay shared-memory VPU output'
                    assert 'GPU process exited unexpectedly' not in log and 'PenMppVideoDecoder failed stage=' not in log
                    evidence['cpu_vpu_rtc_verified']=True
                if args.cpu_vpu_actions:
                    from native_cpu_vpu_checks import validate_cpu_vpu
                    evidence['cpu_vpu_checks']=validate_cpu_vpu(shell(f'cat {q(WORK+"/chromium.log")}'),evidence['media_checks'])
                    if args.cpu_vpu_clean:
                        from native_distribution_checks import check_clean_vpu
                        check_clean_vpu(shell,PKG+'/a/assets/browser-runtime',WORK,evidence)
                    if args.cpu_vpu_cacheable:
                        requests=re.findall(r'PenMppVideoDecoder initialized[^\n]*output=shm cacheable_requested=([01])',shell(f'cat {q(WORK+"/chromium.log")}'))
                        assert requests and set(requests)=={'1' if args.cpu_vpu_cacheable=='on' else '0'},'Cache request did not reach the actual native decoder'
                        evidence['cpu_vpu_cacheable_requested']=args.cpu_vpu_cacheable=='on'
                    actual=evidence['cpu_vpu_checks']['center_nv12'];expected=evidence['cpu_vpu_source']['center']['nv12']
                    error=max(abs(a-b) for a,b in zip(actual,expected))
                    evidence['cpu_vpu_checks']['reference_nv12_error']=error
                    assert error<=2,'Shared-memory NV12 differs from independent source decode'
                    from native_media_cpu import summarize_cpu
                    profile=evidence['cpu_vpu_profile']
                    if args.cpu_vpu_ram_shm:
                        for point in profile:
                            regions=list(point['shared_backing'].values())
                            assert sum(row['tmpfs_regions'] for row in regions)>0 and not any(row['other_regions'] for row in regions),'Shared regions are missing or remain flash-backed'
                        evidence['cpu_vpu_ram_shm_verified']=True
                    assert profile[0]['kms']['clock_ticks']==profile[1]['kms']['clock_ticks']
                    evidence['cpu_vpu_profile_summary']=summarize_cpu(profile,profile[0]['kms']['clock_ticks'])
                    if args.cpu_vpu_timing:
                        from native_cpu_vpu_checks import cpu_copy_timings,verify_header
                        evidence['cpu_vpu_copy_timings']=cpu_copy_timings(shell(f'cat {q(WORK+"/chromium.log")}'))
                        evidence['cpu_vpu_header_check']=verify_header(args.media_fixture_directory,evidence['media_checks']['color']['frame'])
                if args.mse_actions:
                    from native_mse_checks import validate_mse_decode
                    evidence['mse_decode']=validate_mse_decode(shell(f'cat {q(WORK+"/chromium.log")}'),evidence['media_checks'],args.mse_codec or 'h264')
                    if args.cpu_vpu_mse_actions:
                        from native_mse_checks import validate_cpu_mse
                        from native_distribution_checks import check_clean_vpu
                        check_clean_vpu(shell,PKG+'/a/assets/browser-runtime',WORK,evidence)
                        evidence['cpu_vpu_mse_checks']=validate_cpu_mse(shell('cat '+q(WORK+'/chromium.log')),evidence['media_checks'],args.mse_codec or 'h264')
                        evidence['mse_pixel_checks']={name:row['pixel_check']
                            for name,row in evidence['media_checks']['phases'].items() if 'decoded_header' in row}
                if args.media_transition_actions:
                    from native_media_transitions import validate_transition_decode
                    evidence['media_transition_decode']=validate_transition_decode(shell(f'cat {q(WORK+"/chromium.log")}'),
                        evidence['media_checks']['transitions'])
                    with fixture_server.range_lock:
                        evidence['media_http_ranges']={'count':fixture_server.range_count,'requests':list(fixture_server.range_requests)}
                    assert any(row['method']=='GET' for row in evidence['media_http_ranges']['requests']),'No actual HTTP partial-content GET'
        if args.iframe_actions:iframe_actions()
        if args.keyboard_cycles:keyboard_cycles()
        if args.keyboard_delete:keyboard_delete()
        if args.keyboard_chinese:keyboard_chinese()
        if args.gpu_restart_actions:
            gpu_restart_actions(started)
            touch_actions(1)
        home_keyboard=None
        if args.ime_home_actions:
            from native_ime_home_checks import arm_home_keyboard
            home_keyboard=arm_home_keyboard(shell,inject,WORK,session,evidence)
        capture = remote + f'/round-{round_number}.png'
        endpoint = shell(f'cat {q(WORK + "/capture-endpoint")}').strip()
        assert endpoint.startswith('/run/pen-browser-' + session + '-') and endpoint.endswith('/capture.sock')
        shell(f'LD_LIBRARY_PATH={q(PKG + "/a/assets/browser-runtime/lib")} {q(remote + "/capture")} '
              f'{q(endpoint)} /dev/dri/card0 {q(capture)}')
        adb('pull', capture, args.output / f'round-{round_number}.png')
        if args.media_color_actions:
            from PIL import Image
            image=Image.open(args.output/f'round-{round_number}.png').convert('RGB')
            assert image.size==(266,960),'Native first-SKU color capture geometry required'
            pixel=image.getpixel((155,479));source=evidence['media_checks']['color']['source'][:3]
            error=max(abs(a-b) for a,b in zip(pixel,source))
            evidence['media_checks']['color']['scanout']={'pixel':pixel,'point':[155,479],'max_channel_error':error,'verified':error<=8}
            assert error<=8,'Decoded color and owned scanout disagree with source: '+str(evidence['media_checks']['color'])
        (args.output / f'drm-{round_number}.txt').write_text(shell('cat /sys/kernel/debug/dri/0/state'))
        stop_started = time.monotonic()
        if args.storage_actions and storage_started is not None:
            latency=round(stop_started-storage_started,3)
            evidence['storage_writes'][-1]['write_to_home_seconds']=latency
            assert latency<2.5,'Trial waited too long to distinguish the five-second delayed LocalStorage commit'
        if args.capture_audio_browser_loss:
            from native_capture_audio_checks import crash_browser_with_live_route
            crash_browser_with_live_route(shell,WORK,PKG+'/a/assets/browser-runtime',session,evidence)
        elif args.profile_home_actions:
            from native_profile_transition_checks import run_profile_home_checks
            run_profile_home_checks(shell,inject,WORK,PKG+'/a/assets/browser-runtime',remote,transition_helper,
                identity,session,evidence,args.serial,args.output,args.profile_home_actions)
        elif args.power_actions:
            # Native menu then power; no kill/JS simulation of the UI command.
            from miniapp_rotation_trial import raw_point
            paused=None
            fault=args.flush_timeout_actions and round_number+1==args.rounds
            if fault:
                for candidate in shell('pidof pen_browser').split():
                    command=shell("tr '\\000' ' ' < /proc/"+candidate+'/cmdline')
                    network_executable=shell('readlink /proc/'+candidate+'/exe').strip()
                    if network_executable==PKG+'/a/assets/browser-runtime/pen_browser' and '--utility-sub-type=network.mojom.NetworkService' in command:
                        assert paused is None,'Multiple owned network services'
                        stat=shell('cat /proc/'+candidate+'/stat');paused=(candidate,stat[stat.rfind(')')+2:].split()[19])
                assert paused,'Owned network service not found for reversible pause'
                shell('kill -STOP '+paused[0])
            try:
                for x,y in ((920,22),(840,22)):
                    px,py=raw_point(x,y,960,266,270,(113,378,0,960));inject(f'tap {px} {py}')
                if fault:
                    deadline=time.monotonic()+4
                    while time.monotonic()<deadline:
                        log=shell('cat '+q(WORK+'/chromium.log')).rsplit('Pen native supervisor: security',1)[-1]
                        if 'storage save/flush incomplete; bounded failure' in log:break
                        time.sleep(.05)
                    assert 'storage save/flush incomplete; bounded failure' in log,'Paused flush did not reach bounded failure'
                    evidence['flush_timeout']={'only_owned_network_paused':True,'failure_observed':True}
            finally:
                if paused:
                    stat=shell('cat /proc/'+paused[0]+'/stat 2>/dev/null || true')
                    if stat and stat[stat.rfind(')')+2:].split()[19]==paused[1]:shell('kill -CONT '+paused[0])
        elif args.ime_home_key:
            result=shell(q(remote+'/touch-injector')+' /dev/input/by-path/adc-keys home; echo HOME_KEY_STATUS:$?').strip()
            assert result=='HOME_KEY_STATUS:0',result
            home_keyboard['exit_action']='evdev_home_key'
            home_keyboard['verified_key_device']='/dev/input/by-path/adc-keys'
        else:
            if home_keyboard:home_keyboard['exit_action']='start_home_app'
            shell('miniapp_cli start '+home+' index')
        deadline = time.monotonic() + 15
        while not stopped() and time.monotonic() < deadline: time.sleep(.1)
        assert stopped(), 'Home did not release owned children'
        if args.ime_home_actions:
            from native_ime_home_checks import check_home_keyboard
            home_keyboard['native_exit_seconds']=round(time.monotonic()-stop_started,3)
            check_home_keyboard(shell,WORK,home_keyboard)
            shell('miniapp_cli capture '+q(remote+f'/ime-home-{round_number}.png'))
            adb('pull',remote+f'/ime-home-{round_number}.png',args.output/f'ime-home-{round_number}.png')
            deadline=time.monotonic()+5
            while time.monotonic()<deadline:
                assert stopped(),'Old keyboard/page callback restarted the stopped browser'
                time.sleep(.25)
            home_keyboard['passive_no_restart_seconds']=5
        assert shell(f'test -e {q(endpoint)} && echo stale || echo cleared').strip() == 'cleared'
        raw=shell(f'cat {q(WORK + "/browser-exit.json")} 2>/dev/null || true').strip()
        if not raw:
            # Power/failed exit is normally consumed by the MiniApp watchdog.
            # The producer logs the same receipt only after atomic publication.
            receipts=re.findall(r'^Pen exit receipt: (\{[^\n]+\})$',shell('cat '+q(WORK+'/chromium.log')),re.MULTILINE)
            raw=next((item for item in reversed(receipts) if json.loads(item).get('session')==session),'')
        assert raw,'No published exit receipt for this session'
        status = json.loads(raw)
        fault=(args.flush_timeout_actions and round_number+1==args.rounds) or args.profile_home_actions=='held' or args.capture_audio_browser_loss
        assert status['reason'] == ('crash' if fault else 'user_shutdown' if args.power_actions else 'host_stop') and status['session'] == session, status
        if args.capture_audio_browser_loss:
            assert status['code']==137 and status['shutdown']=='not_requested',status
            log=shell('cat '+q(WORK+'/chromium.log'))
            assert 'Pen capture route cleanup: cleared=1 generation=1' in log
            assert shell('test ! -e '+q(WORK+'/capture-route.journal')+' && echo absent').strip()=='absent'
            evidence['capture_audio']['browser_loss']['supervisor_recovery_verified']=True
        if args.power_actions:assert status['code']==(76 if fault else 74),status
        if args.profile_home_actions=='held':assert status['code']==76,status
        if args.require_orderly_stop:
            assert status.get('shutdown')==('exited_with_error' if args.profile_home_actions=='held' else 'not_requested' if args.power_actions else 'orderly'),status
            log=shell('cat '+q(WORK+'/chromium.log'))
            if not fault:assert 'storage callbacks completed' in log and (args.power_actions or 'orderly host shutdown' in log),'Native ordered shutdown path not observed'
        if args.capture_consent_actions:
            validate_capture_consent_cleanup(evidence['capture_consent'],shell('cat '+q(WORK+'/chromium.log')))
        if args.tab_departure_actions:
            rows=shell('sqlite3 -readonly '+q(WORK+'/chromium/browser.sqlite3')+' '+q('SELECT logical_id,active FROM tabs WHERE profile_id=1 ORDER BY position;')).strip().splitlines()
            observed=[list(map(int,row.split('|'))) for row in rows]
            assert observed==[list(row) for row in evidence['tab_departure_home_tabs']],'Home executed its cancelled pending tab action'
            evidence['tab_departure_home_cancelled']=True
        if args.profile_actions:
            from native_profile_checks import audit_profile_files
            evidence.setdefault('profile_file_audits',[]).append(audit_profile_files(WORK,shell))
        if args.settings_actions:
            from native_settings_checks import audit_settings
            evidence.setdefault('settings_file_audits',[]).append(audit_settings(WORK,shell,round_number>0))
        if args.migration_actions:
            assert source_hashes(migration_source,shell)==migration_hashes,'Original WPE DB/WAL changed'
            evidence.setdefault('migration_audits',[]).append(audit_import(migration_before,
                snapshot(WORK+'/chromium/browser.sqlite3',shell),receipt['test_url']))
        round_evidence={'session':session,'supervisor_pid':pid,'supervisor_exe':executable,
            'ready_seconds':round(ready_seconds, 3),
            'status':status, 'capture_sha256':hashlib.sha256((args.output / f'round-{round_number}.png').read_bytes()).hexdigest()}
        round_evidence['browser_loss_cleanup_seconds' if args.capture_audio_browser_loss else 'home_cleanup_seconds']=round(time.monotonic() - stop_started, 3)
        evidence['rounds'].append(round_evidence)
        if args.host_resource_actions:
            evidence['host_resources'].append(sample_host(shell,miniapp,birth,PKG))
        identity = None
    if args.host_resource_actions:
        for delay in (10,20):
            time.sleep(delay)
            assert stopped(),'Owned browser restarted during passive host observation'
            evidence['host_resources'].append(sample_host(shell,miniapp,birth,PKG))
        evidence['host_resource_summary']=summarize_host_samples(evidence['host_resources'])
    if args.hevc_actions:
        for name,payload in hevc_input_bytes.items():
            assert Path(__file__).with_name(name).read_bytes()==payload,'HEVC collector changed: '+name
        for name,payload in hevc_fixture_bytes.items():
            assert (args.media_fixture_directory/name).read_bytes()==payload,'HEVC fixture changed: '+name
        evidence['hevc_inputs_unchanged']=True
    if args.capture_rtc_gpu_loss_actions:
        assert all(hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()==expected
            for name,expected in evidence['capture_gpu_loss_inputs'].items()),'GPU-loss collector changed'
        assert all(hashlib.sha256((args.media_fixture_directory/name).read_bytes()).hexdigest()==expected
            for name,expected in evidence['capture_gpu_loss_fixture_inputs'].items()),'GPU-loss fixture changed'
        evidence['capture_gpu_loss_inputs_unchanged']=True
    if args.capture_audio_actions:
        assert all(hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()==expected
            for name,expected in evidence['capture_permission_observer_inputs'].items()),'Capture permission reader changed'
        assert hashlib.sha256((args.media_fixture_directory/'capture-audio.html').read_bytes()).hexdigest()== \
            evidence['capture_permission_observer_fixture_sha256'],'Capture permission fixture changed'
        evidence['capture_permission_observer_inputs_unchanged']=True
    if args.capture_av_actions and args.capture_device_profile=='y02':
        assert all(hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()==expected
            for name,expected in evidence['y02_capture_inputs'].items()),'Y02 capture reader changed'
        assert all(hashlib.sha256((args.media_fixture_directory/name).read_bytes()).hexdigest()==expected
            for name,expected in evidence['y02_capture_fixture_inputs'].items()),'Y02 capture fixture changed'
        evidence['y02_capture_inputs_unchanged']=True
    if args.capture_frame_actions:
        assert all(hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()==expected
            for name,expected in evidence['capture_frame_inputs'].items()),'Capture frame reader changed'
        assert hashlib.sha256((args.media_fixture_directory/'capture-frame.html').read_bytes()).hexdigest()== \
            evidence['capture_frame_fixture_sha256'],'Capture frame fixture changed'
        evidence['capture_frame_inputs_unchanged']=True
    evidence['outcome'] = 'verified-native-gpu-lifecycle' if args.gpu_actions or args.capture_gpu_actions else 'verified-native-cpu-lifecycle'
except BaseException as error:
    evidence['outcome'] = 'failed'
    evidence['error'] = str(error)
    raise
finally:
    fixture_error=None
    if device_fixture:
        try:
            device_fixture.close();evidence['device_fixture_stopped']=True
        except Exception as error:
            fixture_error=error;evidence['device_fixture_error']=str(error)
    if fixture_server:
        fixture_server.shutdown();fixture_server.server_close();fixture_thread.join(timeout=3)
    if installed:
        for name in ('chromium.log', 'weston.log', 'host-scene-diagnostics.json'):
            subprocess.run(['adb', '-s', args.serial, 'pull', WORK + '/' + name, str(args.output / name)],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
        (args.output / 'drm-final-before-cleanup.txt').write_text(shell('cat /sys/kernel/debug/dri/0/state'))
    shell('miniapp_cli start '+home+' index')
    owned_stop()
    deadline = time.monotonic() + 15
    while not stopped() and time.monotonic() < deadline: time.sleep(.1)
    if hevc_sender:
        try:
            try:
                evidence['hevc_rtc']['host_alive_after_home']=hevc_sender.process.poll() is None
                assert evidence['hevc_rtc']['host_alive_after_home'],'Native source exited before Home cleanup'
            finally:hevc_sender.close()
            evidence['hevc_rtc']['host_closed']=hevc_sender.identity.get('exit_code')==0
            assert evidence['hevc_rtc']['host_closed'],'Native host sender did not stop normally'
            evidence['hevc_rtc']['pending_home']=False
            evidence['hevc_rtc']['home_cleanup_completed']=stopped()
        except Exception as error:
            fixture_error=error;evidence['hevc_rtc_host_cleanup_error']=str(error)
    if capture_host_probe:
        try:
            capture_host_probe.close();evidence['capture_host_probe']['stopped']=True
        except Exception as error:
            fixture_error=error;evidence['capture_host_probe_error']=str(error)
    if fd_probe:
        remaining=shell('for p in $(pidof proc-fds || true); do '
            'if [ "$(readlink /proc/$p/exe)" = '+q(remote+'/proc-fds')+' ]; then echo "$p"; fi; done').strip()
        evidence['fd_probe']['stopped']=not remaining
        if remaining:
            fixture_error=RuntimeError('Owned FD probe still alive; preserve its directory')
            evidence['fd_probe_cleanup_error']=str(fixture_error)
    if stopped():
        if backend_backup:
            original=WORK+'/keyboard/backend.json'
            shell(f'if [ -f {q(backend_backup)} ]; then mv {q(backend_backup)} {q(original)}; fi')
        if installed: shell(f'miniapp_cli uninstall {APP}')
        if not fixture_error:shell(f'rm -rf {q(remote)}')
    if forwarded: adb('forward','--remove','tcp:19381')
    if mic_route:
        try:mic_route.__exit__(None,None,None)
        except Exception as error:
            fixture_error=error;evidence['microphone_restore_error']=str(error)
    if camera_format:
        try:camera_format.__exit__(None,None,None)
        except Exception as error:
            fixture_error=error;evidence['camera_restore_error']=str(error)
    absent=shell(f'test ! -e {q(PKG+"/a")} -a ! -e {q(PKG+"/b")} && echo absent').strip()=='absent'
    evidence['test_package_absent']=absent
    settled=not installed or evidence.get('install_response_confirmed',False)
    evidence['restored'] = settled and absent and not fixture_error and stopped() and shell('pidof miniapp').strip() == miniapp and shell(f"awk '{{print $22}}' /proc/{miniapp}/stat").strip() == birth
    evidence['kernel_taint'] = shell('cat /proc/sys/kernel/tainted').strip()
    evidence['kernel_health_unchanged']=evidence['kernel_taint']==initial_taint
    evidence['owned_modules_remaining'] = shell("grep -E '^(bifrost_kbase|x7_gpu_dt_enable) ' /proc/modules || true").strip()
    if args.migration_actions:
        evidence['migration_source_after']=source_hashes(migration_source,shell)
    (args.output / 'receipt.json').write_text(json.dumps(evidence, indent=2) + '\n')
    if args.migration_actions:
        assert evidence['migration_source_after']==migration_hashes,'Original WPE DB/WAL changed'
    assert evidence['restored'] and not evidence['owned_modules_remaining'], 'Resource cleanup incomplete'
    assert evidence['kernel_health_unchanged'],'Kernel taint changed during a no-module-load browser trial'
if args.host_resource_actions:
    print(json.dumps({'outcome':evidence['outcome'],'receipt':str(args.output/'receipt.json'),
        'host_resources':evidence.get('host_resource_summary'),'restored':evidence['restored']},indent=2))
elif args.latency_actions:
    print(json.dumps({'outcome':evidence['outcome'],'receipt':str(args.output/'receipt.json'),
        'latency':[{'round':trial['round'],'result':trial.get('result')} for trial in evidence.get('latency_checks',[])],
        'restored':evidence['restored']},indent=2))
elif args.performance_actions:
    print(json.dumps({'outcome':evidence['outcome'],'receipt':str(args.output/'receipt.json'),
        'performance':[{'round':trial['round'],'sampling':trial['sampling'],'memory':trial.get('memory'),
            'edge_memory':trial.get('edge_memory'),'presentation':trial.get('presentation')}
            for trial in evidence.get('performance_checks',[])],'restored':evidence['restored']},indent=2))
else:print(json.dumps(evidence, indent=2))
