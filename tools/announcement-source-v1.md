# Pb announcement source v1

Added in application version **1.2.1**. The feed is independent of both OTA channels.

## Locations

- Feed: `https://cdn.ls-jl.cn/pb-browser-announcements-v1-6f2b81d9a47e4c73a0d5e962b1c8470f/index.json`
- Server guide: `https://cdn.ls-jl.cn/pb-browser-announcements-v1-6f2b81d9a47e4c73a0d5e962b1c8470f/format-v1.md`
- Browser page: `pb://announcements/`, also reachable from Settings > About > Announcements.

The long directory name is public routing, not an authentication secret. This
feature does not attach diagnostics, device IDs, authorization tokens, cookies,
referrers or browsing data. The server can still observe the connection's IP.
Requests use the current Profile's proxy policy and strict HTTPS certificates;
redirects are rejected.

## Feed

UTF-8 JSON, HTTP 200, `Content-Type: application/json; charset=utf-8`.
The valid empty initial feed is:

```json
{"schema_version":1,"announcements":[]}
```

Example (not an announcement to publish automatically):

```json
{
  "schema_version": 1,
  "announcements": [
    {
      "id": "notice-20261209-01",
      "published_at": "2026-12-09T00:00:00Z",
      "title": "Announcement title",
      "body": "Plain text only.\nA second paragraph."
    }
  ]
}
```

- Maximum decoded response: 256 KiB; maximum 100 entries. No BOM or trailing commas.
- ID: 1-64 ASCII letters, digits, `_` or `-`, unique in the feed.
- Publication time: valid UTC calendar date, exactly `YYYY-MM-DDTHH:MM:SSZ`.
  No fractional seconds, local offsets or leap-second notation.
- Title: nonblank, at most 256 UTF-8 bytes, no line breaks or ASCII controls.
- Body: nonblank, at most 16 KiB UTF-8; newline, carriage return and tab are allowed.
  Other ASCII controls are rejected. HTML, Markdown and URLs are displayed as text,
  never executed or fetched. There are no attachments or image loads.
- Sort order: publication time descending, then ID descending for equal times.
  Input array order does not matter. A malformed entry rejects the complete feed;
  a failed manual refresh preserves already fetched entries.

Validate the JSON and replace `index.json` atomically on both origins. Publish the
same bytes on both, do not edit in place during serving. Use `Cache-Control:
no-cache`; no directory listing is required. Existing OTA directories, packages,
extension catalog and log service must remain unchanged.

## Browser lifecycle

Fetch once after the actual browser UI first frame has been presented and its
ready receipt committed, not on opening the periodic table or MiniApp launcher.
An empty feed is silent. A nonempty feed selects the latest entry and opens an
independent internal page when the browser can accept input. An active keyboard,
dialog, system takeover, fullscreen or open panel defers automatic presentation.
The underlying ordinary tab is not replaced or suspended. The page provides
Newer / Older, Refresh and Close; normal browser back/forward also works.

Each fetch job has at most **three total attempts, including the initial request**.
Each attempt has a 10-second deadline; transient failures back off 1 then 3
seconds. HTTP 404, malformed JSON and unsupported schema stop without retries.
Exiting, Home or destroying the browser stops requests and timers. Late callbacks
cannot reopen a page. A user-requested Refresh begins a new bounded job; there is
no background polling or persistence. Closing the notice prevents another automatic
presentation during the same browser instance. Entering the browser again fetches
and displays the latest notice again, even if it was previously viewed.

## Focused checks

```sh
python3 chromium/tests/test_announcements.py
python3 chromium/tests/test_announcement_window.py
python3 chromium/tests/test_internal_page.py
python3 chromium/tests/test_pb_pages.py
python3 chromium/tests/check_application_chromium_syntax.py \
  --only pen_announcement_model.cc --only pen_announcement_feed.cc \
  --only pen_announcements.cc --only pen_window_announcements.cc \
  --only pen_service_network.cc --only pen_window_update.cc \
  --only pen_window.cc --only pen_window_menus.cc --only pen_internal_page.cc
```

The first command runs production parsing/controller logic with real Chromium
JSON, callbacks, timers and weak pointers, adapting only HTTP transport. The pure
model also runs under ASan/UBSan. This is not device, TLS or release acceptance.
