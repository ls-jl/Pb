# Touch authority on HaasUI (dev, 2026-11-23)

Reference behavior: PenChat dev 746f1ee. No PenChat build dependency. Falcon
supplies window focus and SettingPanel visibility, not coordinates. The configured
Type-B device, calibration, Weston seat and Chromium gesture recognizer remain
the event path. No firmware name grants input.

The page publishes a session/page/sequence-bound private touch lease. Window
focus must explicitly be true; a positively visible panel overrides focus.
An unavailable panel is not evidence of coverage or a veto. Codes 11 and 13
are grants with known-hidden and unknown panel respectively; 14 is unknown
window focus, 15 lost focus, 16 unavailable previously observed power or blank
display. Codes 2/3/4 denote hidden page, official IME and visible panel.
Only the existing consent-bound diagnostic window exports these categories.
The 300ms monotonic deadline is measured from observation, not from reading the
file. A new grant carries its start time across renewals, so a missed revoke
between two reads still cancels contacts. Weston reserves the logical top
strip for the system based on the first contact only.

The ordinary touch path does not create a DRM visibility reader, wait for a
clear-frame interval or consume the strict host-scene file. Capture permissions
and the Home/IME observer still need independent strict evidence. In this
revision JSAPI still refreshes that evidence on the host heartbeat; this is
not a claim that *all* Falcon scene polling has been eliminated.

## Focused verification

Offline ordinary AMR 4b6881325d46e820d41e1bf5d1e32faf0bdf0dfc26c57fc2f5cbc84f4c7dab3b:
Orange, Y02 and Y07 all physically opened the native address editor, cancelled it,
opened the site-permission panel without changing grants, and exited via Home.
On Y07 the initial address tap at y=20 hit the 22px reserved strip. The same
control at y=29 opened. Do not count contacts in the system strip as browser taps.

Isolated bounded diagnostic AMR f1f791d9276eb24b5d90606da94e176b728e33721fe2107fc5740fface3fedd8:
`chromium/tests/device_focus_lease.py` inspected trusted DOM events while a
separate injector operated the configured physical input node. All three
devices registered a click, drag and two concurrent contacts. Y07 explicitly
reported the system panel visible; during a covered tap the complete six
counters stayed unchanged. Clicks before cover, during cover and after the
first new tap were 1/1/2. Debug forwarding and isolated data were removed.

The restored upload-capable configuration uses the same UI bundle, JSAPI,
platform and engine; report configuration is not tested by the offline trial.
Device trials used native orientation. Source regressions cover all four
rotations, stale renewals, double-contact cancellation, IME exclusion and
lease expiry. No long-battery Y02-1 device was tested. For that SKU require a
real menu/address/page tap and a non-leaking system panel before declaring a fix.
