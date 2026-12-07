# Device Diagnostics

These programs are optional field-diagnostics helpers. They are not part of the
MiniApp or WPE runtime build.

## Bounded KMS Argument Decoder

`strace_drm_atomic.h` and `strace-4.20-drm-atomic.patch` extend a private build
of [upstream strace 4.20](https://strace.io/files/4.20/strace-4.20.tar.xz), not
the device's installed tool. The pinned archive SHA256 is
`5bf3148dd17306a42566f7da17368fdd781afa147db05ea63a4ca2b50f58c523`.
Keep its original `COPYING` with any diagnostic binary. Copy the header into
the extracted source, apply the patch with `patch -p1 --fuzz=0`, configure with
the explicit ARM64 cross compiler and `LDFLAGS=-static --without-libunwind`,
and run the default `make -j6` target so generated headers exist. Neither
`make install` nor replacing `/usr/bin/strace` is needed.

The decoder reads the stopped caller's Linux DRM atomic UAPI arguments, capped
at 64 objects and 512 properties. It reports unavailable/oversized data without
changing requests, pointers, return values or buffers. It emits numerical KMS
object/property values, not framebuffer contents, input text or credentials.
It is never a runtime dependency or an automatic diagnostic uploader.

Run `python3 chromium/tests/test_strace_drm_atomic.py` for the actual parser's
ASan/UBSan bounds and read-only tests. First verify a newly built tool with an
owned negative ioctl fixture; do not accidentally run an old binary after a
failed build. Live attachment must be explicit, identity checked and time
bounded, with detach and target process state verified afterward. Ptrace
disturbs rendering timing: its samples are not optical or performance proof.

Build host-native binaries with `make -C tools/diagnostics`. Cross-compile for
the dictionary pen by overriding `CC`, for example:

```sh
make -C tools/diagnostics CC=aarch64-buildroot-linux-gnu-gcc
```

Touch injectors and DRM readers require device permissions. Do not run them
while the production browser owns the same input or DRM resources.

`evdev_touch_injector DEVICE info` opens the specified multitouch node read-only,
reports its actual X/Y range, slot count and held-contact count, then closes it.
It never grabs the device or emits events. Inspect the system-configured device
before adapting a new SKU; do not reuse another pen's crop or coordinates, and
do not inject while real contacts are held. Check parsed JSON, not old adbd's
exit status alone. The explicit `home` action accepts only character devices
named `adc-keys` or `gpio-keys` that advertise KEY_HOME and **not** KEY_POWER;
it sends KEY_HOME only and never guesses another event node.

`swipe-guarded GATE SESSION_FILE SESSION X1 Y1 X2 Y2 STEPS DURATION_MS`
is an explicit diagnostic single swipe, not a browser input backend. It validates
private read-only session/admission files, real MT ranges and no held contacts
inside the same native process. Admission is reread before DOWN and each MOVE;
failure, revocation or SIGINT/SIGTERM attempts release after an attempted DOWN.
It never writes admission or grabs the device. Steps are2--64 and requested
duration32--500ms; points must fit the reported device range. Inspect checked
remote exit status and `guarded_swipe_status`/`CLOCK_MONOTONIC`/`window_ns` JSON.
Native times are device-local, not directly subtractable from host timestamps.
The actual-source ASan/UBSan tests cover held/unknown contacts, stale session,
permissions, ranges, partial write, revocation and signal release. Use only
owned disposable sessions; never overlap real user input. The bounded physical
benchmark uses this one-RPC path rather than multiple ADB preflight round trips,
without changing its12-step/180ms gesture or600ms cadence gate.

`evdev_wake_key VERIFIED_POWER_KEY BACKLIGHT_BL_POWER` is a separate, explicit
idle-device diagnostic. Build with `make -C tools/diagnostics evdev_wake_key`.
On the measured X7 it uses `/dev/input/by-path/rk805-pwrkey` and
`/sys/class/backlight/backlight/bl_power`. It requires the actual character
device name `rk805 pwrkey`, KEY_POWER capability and no held power key. An awake
display is a no-op; only observed power state4 allows one60ms DOWN/UP pair.
After an attempted DOWN, signal/error paths still attempt UP; success requires
observed state0 within a bounded100-poll/20ms-delay budget. Unknown states and
timeout fail, never forcing backlight,
framework visibility or power settings. Inspect the selected serial first,
stop browser/capture, and do not press physical keys concurrently. This helper
is not a runtime dependency or a background keep-awake service. Its actual C
implementation has syscall-boundary ASan/UBSan tests in `npm test`.

The isolated `chromium/tests/build_keyboard_close_probe.py --mode textarea`
builds a public-component keyboard probe without WPE or Chromium. Its optional
`--framework-probe <so>` adds only the separately built, verified-firmware
read-only observer from `chromium/tests/framework_state_probe.cc`; never package
that observer as a production runtime dependency. The matching
`textarea_component_trial.py --framework-probe` requires the exact Y07 firmware
hash before installation, refuses existing test app/data and always restores
stock Home. Its natural-confirm failure is retained even when component-confirm
and native-window observations succeed. See `CHROMIUM_Y07_ADAPTATION_STATUS.md`.

## Passive Input Activity

`pen_evdev_activity SECONDS NAME BY_PATH [NAME BY_PATH ...]` observes at most
four explicitly named input devices for 1--600 seconds. It verifies character
devices and exact evdev names, opens read-only/nonblocking, never grabs or emits
events, and records only activity/contact/key counts, not positions or text.
It can accompany an owned browser trial without intercepting input. A valid
quiet window needs both the READY record and a final `complete=true` record with
zero meaningful events and zero dropped records. Disconnect, short read,
SYN_DROPPED, signal interruption or an unknown name is not quiet success.
Receipt timestamps use CLOCK_MONOTONIC; they are not input latency measurements.
Do not infer which physical action caused a UI transition from aggregate counts.

## Process Resource Snapshots

`pen_proc_resource_snapshot RUNTIME PID...` is an optional, read-only Linux
observer. Build the individual target with `make -C tools/diagnostics
pen_proc_resource_snapshot`, or use `chromium/tests/native_resource_snapshot.py`
to cross-build with the local ARM64 SDK and ABI check. It is not shipped as a
browser/runtime dependency. Unlike the input/DRM helpers, it may read an owned
test browser while it runs; it never stops/signals peers or opens device nodes.

It pins each selected proc directory and runtime executable, reads stat and
smaps_rollup directly, then rechecks birth, ticks, role and image identity before
publishing JSON. Only bounded memory counters, safe role names and identities
are emitted, not full command lines or URLs. Both ordinary NUL-separated argv
and the pinned Chromium Linux flattened process title are supported. Flattened
titles must start with the verified executable path; mixed or repeated type
markers fail rather than assigning a guessed role.

`complete` covers the supplied PID list, **not** an atomic whole-process census.
Foreign runtimes are counted and excluded. New processes after the caller's
`pidof` and in-place value changes between reads remain observation limits.
The internal budget is2s; the Python adapter additionally applies a3s external
deadline and refuses partial/wrong-clock/core-role snapshots without a silent
legacy fallback. Proc reads may still affect timing; this is not zero-overhead.

The explicit `miniapp_rotation_trial.py --native-process-sampler` option is
limited to `--physical-scroll-untraced` full sampling. Before the timed window,
native/legacy/native samples must have matching actors, ordered ticks and
quiescent PSS+SwapPss within5%. They remain separate from active metrics. Source,
helper, ABI and transport hashes are recorded; the legacy observer stays default.
See `tools/CHROMIUM_GPU_ALPHA_STATUS.md` for measured scope, not a browser speedup
or public-release assertion.

## Disabled Perf Capability

`make -C tools/diagnostics pen_perf_capability` builds an optional Linux helper.
It attempts only one **disabled** software CPU-clock event for itself, then
closes the FD. It never enables a counter, samples, reads/maps a ring, attaches
to another process, changes sysctls or changes the kernel. No arguments are
accepted. It is not packaged in the browser runtime.

Inspect `available`, `errno`, `closed` and `close_errno`, not just exit status.
Exit0 means the capability query finished, including unsupported/denied results;
it is not successful sampling. `ENOSYS` means unavailable in that execution
context; do not infer an exact kernel config from it or rebuild a prohibited
system kernel. Actual syscall-boundary tests cover ENOSYS, EPERM, successful
open/close, close failure and the complete disabled/self-only attribute bytes
under ASan/UBSan. Only the real target can establish its own capability.

Use an explicit verified dictionary-pen serial and `remote_shell.checked_shell`
for transport completion. Keep binary/source hashes and JSON outside Git, then
remove the owned helper. The measured Y07 result and build-space preparation
are recorded in `tools/CHROMIUM_PERF_CAPABILITY_STATUS.md`.

## Video Capability Queries

`pen_video_capabilities --device /dev/videoN` emits bounded JSON metadata using
only QUERYCAP and ENUM_FMT. It opens the explicit character device read-only,
nonblocking, close-on-exec and without following a final symlink. It does not
set formats/controls, allocate/map buffers, stream, read pixels or change modules.
Build only this optional tool with `make -C tools/diagnostics pen_video_capabilities`
or the normal cross-compiler override. It is not packaged in the browser AMR.

Check `query_only`, `complete`, per-queue errors/truncation and the queue type.
Types1/9 are single-/multi-planar capture. A complete query with empty `queues`
does not identify a camera: ISP statistics/output nodes may advertise streaming
but are not image capture queues. Enumeration stops after64 formats plus one
bounded truncation check. Exit64 is invalid arguments,1 is open/stat/query
failure,2 is incomplete format enumeration, and0 is completed metadata only;
old adbd exit status alone is insufficient. `streaming_tested` is always false.

Use only a confirmed dictionary-pen serial and retain the source/binary hashes
and JSON outputs outside Git. An Android phone being ARM64 is not permission to
deploy this Linux tool. Remove only the temporary helper you installed. Metadata
does not certify a working sensor, ISP setup, frame timing, microphone or codec.
First-SKU results and remaining native-backend work are recorded in
`tools/CHROMIUM_MEDIA_DISCOVERY_STATUS.md`.

## Owned-Plane Completion Events

`pen_kms_event_probe CARD WIDTH HEIGHT X Y FRAMES` is an explicit, mutating
diagnostic, not a read-only DRM capture. It selects an unused overlay below the
active MiniApp using the production KMS selection/ownership implementation. It
never acquires master, modesets or updates a primary/cursor/connector/CRTC object.
Stop every browser/compositor first and verify the target architecture and
display configuration. Do not run it on an arbitrary device with copied offsets.

Build the optional target with libdrm headers/library:

```sh
make -C tools/diagnostics pen_kms_event_probe \
  CC=aarch64-buildroot-linux-gnu-gcc DRM_CFLAGS="-I$SYSROOT/usr/include/libdrm"
```

It allocates two private dumb buffers, performs 3--120 blocking submissions then
the same number of nonblocking event submissions, at most one outstanding.
Only a matching, monotonic, bounded-age completion permits reuse. Event errors,
timeouts or cancellation fail the experiment; they are not successful frame
completion. Cleanup disables only a plane referencing one of these buffers,
checks fresh ownership/mode and does not free backing storage if disable fails.
The JSON `error`, frame counts and `disabled` must all be checked, because old
adbd may report status zero for a failed child. Keep a before/after DRM and host
identity snapshot. This probes kernel event support, not browser pixel content,
input latency, frame pacing, GPU fences or media buffer lifetime.

`pen-alsa-params RATE CHANNELS LATENCY_US` tests only the firmware `default`
playback PCM's parameter negotiation. It neither writes samples nor opens
capture or changes mixer controls, and disables core dumps for failed vendor
plugins. Build with `make -C tools/diagnostics pen-alsa-params` and ALSA development
headers/library; use the intended runtime `LD_LIBRARY_PATH` and firmware
`ALSA_PLUGIN_DIR` for device diagnosis. Stop browser playback first. Preserve
before/after mixer controls and PCM state. Old adbd can report status zero even
for failed children: check the printed `set_params result`, not adb status alone.

`pen-alsa-capture-params plughw:CARD,DEVICE BUFFER_FRAMES PERIOD_FRAMES
buffer-first|period-first` opens only the explicitly selected capture PCM,
negotiates stereo S16/48kHz, prints every result and the negotiated sizes, then
closes. It never starts capture, reads samples or changes mixer controls.
Build its separate Makefile target with ALSA development headers/library. Use
the intended runtime library, a verified ARM64 dictpen serial and an idle PCM;
do not run alongside browser/recorder capture. Check the printed errors, checked
remote exit status and closed PCM afterward. The ten-second alarm bounds vendor
hangs but cannot prove acoustic quality, latency or long-running capture health.

When explicitly diagnosing the production browser, retain/freeze the owned
source and scanout buffers first, and arrange an unconditional resume trap.
`dmabuf_dump PID FD WIDTH HEIGHT STRIDE OUTPUT.ppm` reads an exported ARGB
DMA-BUF with paired CPU cache synchronization. Never capture a buffer that can
be recycled concurrently. PPM files may contain private webpage content and
must remain outside Git. `evdev_touch_injector` is single-contact only; use a
disposable page and do not inject concurrently with a user's physical touches.

The explicit `swipe-reverse` command is for an owned disposable Chromium test
session only. It runs two opposite single-contact swipes with a 5ms gap, using
distinct contact IDs. Supply gate path, session-file path and the expected
32-hex session before the coordinates/steps/duration. Both files must be private
regular files; admission is reread before each DOWN and is never forced enabled.
The compositor can independently block input for an upper system plane. Use
interior points rather than triggering framework edge gestures. Steps are
bounded to 2--64 and duration to 32--500ms per swipe. Check the JSON
`reverse_swipe_status`, not only old adbd's exit status, and verify native
gesture/termination evidence and resource cleanup. These tools are not bundled
into the browser runtime.

`video_overlay_probe` is a C++11 ARM64 diagnostic for the v3 video socket. It
creates two NV12 dumb buffers, verifies the current buffer is not released
early, then checks replacement release and ordered hide/close confirmation.
Run only against a disposable test browser/workdir and stop that browser after
the probe. Override `CXX` and libdrm include/link flags when cross-compiling.

For barcode checks, deploy `frame-integrity.html` as
`frame-integrity-freeze.html`. After its title reports frame 150 and the active
FB remains unchanged, capture the retained test framebuffer and run:

```sh
node tools/diagnostics/frame_integrity_check.mjs capture.ppm 270 44
```

Rotation and inset must match that test run. Coherent owned pixels do not by
themselves prove the absence of a physical scanout artifact.
# Retained Chromium DRM Capture

`pen_drm_capture.c` captures the cooperative backend's completed scanout, including
Views toolbar. It does not use CDP or capture the MiniApp/composed panel.

Build with `bash scripts/build_chromium_platform.sh`. Outputs are under
`/srv/chromium-build/chromium-pen/platform-stage`, not tracked or bundled by default.
Set `CHROMIUM_CAPTURE_SOCKET=$CHROMIUM_VAR_DIR/capture.sock` only for a diagnostic
cooperative session. The private socket must not already exist.

```sh
LD_LIBRARY_PATH="$RUNTIME/lib" "$TOOLS/pen-drm-capture" \
  "$WORKDIR/capture.sock" /dev/dri/card0 "$WORKDIR/new-scanout.png"
```

The backend leases its current, fence-completed buffer and blocks its reuse until
release. The tool receives a DMA-BUF FD, verifies DRM FB geometry, performs paired
read cache sync, copies pixels, releases the lease and publishes a mode-0600 PNG.
Existing output files are refused. A missing ready frame fails rather than
reading an in-flight buffer. Lease expiry/connection loss resumes rendering; a
missing release ACK invalidates the capture. PNG dimensions/direction are the
raw scanout, not the panel-native logical orientation.

`drm_fb_dump.c` is an older static/dumb framebuffer diagnostic. Do not use it as
evidence of mixed-frame behavior while a producer can reuse the captured buffer.
The cooperative probe only uses it for static native corner markers and checks
that the primary FB ID did not change around that read.
