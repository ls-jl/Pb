# Context Close Fixture Marker Publication

2026-10-28: the devfreq-reference batch's first full suite timed out in the
existing `last-close-wake` host case. The driver/context production source was
unchanged by this fix; the failed full-suite log is retained, not relabeled green.

The fixture decremented `pen_context_closing` before acquiring its event mutex
and publishing `close_zero_entered`. Its timed waiter could observe zero and
already attempt the real final list-lock join. That attempt was not recorded
because the marker was still false. The closer subsequently paused, while the
test waited for a second join attempt that could never occur. This is an
observation-handshake race, not evidence that the kernel's final join should be
removed or its timeout increased.

Publish the fixture's counter decrement and pause marker under the same event
mutex. The kernel's original decrement, wake and list-lock join remain unchanged.
`test_context_fixture_marker.py` executes the actual fixture hook bodies and
checks that an observer cannot acquire the event mutex at zero publication.
The `f432f94` fixture fails this deterministic guard; the corrected fixture
passes ASan/UBSan. This check needs no kernel tree or device.

The complete actual-source context-drain suite passes again, including rejection
of the source mutation that removes the final signaller join. The candidate's
`last-close-wake` case additionally passes50 consecutive executions of the same
compiled binary; no timeout is extended and no failure is silently retried.
This is host-test infrastructure evidence, not GPU driver or hardware acceptance.

Private evidence: `/srv/wpe-build/chromium-pen/logs/devfreq-refs-context-*`.
Deterministic old-hook report SHA256:
`085555f0d633fa6b0f8e8fd6be779d2cb24e866c475cce43747421659d757001`.
Corrected-hook report SHA256:
`9c3c53e219f5ba946fd66de19936e0887dd82da387a9bec551f6d794fe8aa8fc`.
The old source is exported from Git to a private diagnostic fixture; no firmware
or persistent device state is altered.
