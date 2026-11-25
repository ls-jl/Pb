# Chromium platform split

This branch starts at Bluetooth audio `651c3a7` and merges 1.0.13 beta
`2342259` at `a2bb396`. The merge baseline passed the A2DP/ALSA fixture,
native supervisor and GPU owner handshakes, teardown, probe diagnostics and
boot readback tests before changing startup behavior.

## GPU and output boundary

- The supervisor owns one startup decision per session generation. It selects
  CPU off, CPU unavailable, CPU fallback or Mali, then launches Weston using
  the resolved scanout geometry. It does not allocate or ferry pixels.
- The GPU owner still decides whether to borrow system Mali or take the
  reviewed native-module route. The route receipt identifies the chosen path,
  not necessarily a loaded module. It cannot authorize a load or release.
  The existing owner journal and exit ACK remain the release authority, after
  the supervisor has joined the browser and Weston.
- Chromium continues to classify its observed renderer and report successful
  presentation. Its private receipt lives in that generation's IPC directory
  and contains session, generation and Chromium PID. The supervisor validates
  it before publishing the existing session-only `browser-ready` in the data
  directory. A successful GPU probe or a live Wayland socket is not ready.
- Only an auto-mode failure before presentation can request one CPU retry,
  and only once the prior generation's cleanup and evidence archive succeed.
  Structured owner/probe events retain the precise operation and error even if
  the new generation successfully presents on CPU. A fault after presentation
  is not a request to change renderer.

The process topology, scanout and DMA-BUF paths, Weston modules, g29p1 driver,
KO admission, native touch, Bluetooth and media policies remain unchanged.
The browser and supervisor must ship together; the private readiness receipt
replaces their previous session-only handshake without changing the JSAPI.

## Acceptance and next work

Use `test_platform_startup.py`, `test_native_supervisor.py` (including
`--native-gpu-owner-only`), `test_native_gpu_owner.py`,
`test_supervisor_finish.py`, and `test_launch_diagnostics.py` for host evidence.
Source tests do not establish physical output or kernel/driver compatibility.
For Y02-1, borrowed Mali plus a GBM creation failure still means CPU fallback,
not a newly supported GPU route.

The next phases move audio/Bluetooth discovery and routing, then media/capture
discovery, and finally host/IME/input arbitration behind platform adapters.
Chromium retains media sessions, web permissions and text editing. Weston
retains cooperative plane ownership and native touch delivery.
