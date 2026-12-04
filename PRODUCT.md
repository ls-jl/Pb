# Pb

<!-- impeccable:product-schema 1 -->

## Platform

Custom native Falcon/HaasUI on ARM64 dictionary pens, not Android. Vue templates
compile to Falcon widgets; the periodic table does not use a WebView or Chromium.

## Product Purpose

The installed name is 元素周期表. Its first page is a fullscreen, offline
periodic table of all 118 elements with native two-finger zoom and panning.
Five consecutive taps on either Cr or Pb open the existing Falcon browser launcher.
An optional, app-wide "Open browser directly" setting skips both pages on the
next application entry and restores the last display direction. It is off by
default. Failed sessions return to the launcher for recovery and log upload;
intentional exits from direct mode return to the system Home.

## Capabilities and Constraints

- Preserve the Chromium browser, native input, GPU/media paths and lifecycle.
- Preserve appId 8001237796221269, user-data locations and update protocol URLs.
- Preserve native OTA recovery after an already-submitted self-update.
- Scientific values need primary-source provenance. Distinguish standard atomic
  weights, natural intervals and uncertainties; do not invent an atomic weight
  for elements for which CIAAW provides none.
- Cancel gestures and entry taps when the page hides. Never start the browser
  engine merely to display the periodic table.

## Brand Commitments

Project and GitHub repository: Pb. Installed name: 元素周期表. Chromium remains
the engine name and its attribution, API names and compatibility protocols remain.
The launcher icon is a rounded lead-element tile showing only 82, Pb and 207.2.

## Evidence on Hand

The existing Falcon launcher and browser integration are the incumbent visual
and lifecycle references. CIAAW 2024 full and abridged tables supply atomic data;
source URLs and fetched-content hashes are stored with the offline dataset.
