# Copyright (c) 2026 ls-jl.
# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
#
# 本文件是 Pb 项目的一部分。
# 可选择 GNU Affero 通用公共许可证第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权。单独授权仅限明确授予的范围。
#
# This file is part of Pb.
# Choose GNU AGPL version 3 only, or separate written authorization
# from the applicable rightsholder(s), limited to the rights expressly granted.
#
# 第三方材料仍适用其原有许可。
# Third-party materials remain under their respective licenses.
"""Replay the frozen Pb BSD attribution survey. No checkout, index or output writes."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]
BASE = '6c520c6dfeff059269447c5cb7bc07758c0e7f6e'
HISTORICAL = '07dbb437d54f304f1d8e59c30565064835eb4411'
REPORT = ROOT / 'docs/licensing/chromium-attribution.json'
GROUPS = {'chromium-bsd-review', 'chromium-bsd-retained', 'pb-bsd-review'}
SNAPSHOTS = ('964eaccc', '47c59426', '82ff1134')
MIN_WORDS = 14
AREAS = """
content/shell content/public/browser content/public/renderer content/browser/renderer_host
content/browser/web_contents content/browser/download
extensions/browser extensions/common extensions/renderer extensions/utility
chrome/browser/extensions chrome/renderer/extensions chrome/common/extensions chrome/browser/badging
chrome/browser/download chrome/browser/net chrome/browser/sessions chrome/browser/profiles
chrome/browser/prefs chrome/browser/ui/startup chrome/browser/updates
chrome/browser/ui/views/download chrome/browser/ui/views/tabs chrome/browser/ui/views/toolbar
chrome/browser/ui/views/extensions
chrome/browser/ui/views/frame chrome/browser/ui/views/permissions
chrome/browser/permissions chrome/browser/media/webrtc chrome/browser/ui/webui/new_tab_page
chrome/browser/ash/login chrome/common/pref_names.h chrome/android/java/src/org/chromium/chrome/browser/announcement
components/captive_portal components/neterror components/error_page components/prefs
components/download components/sessions components/update_client components/permissions
components/content_settings components/proxy_config components/embedder_support components/crx_file
components/omnibox/browser components/guest_view
services/device/generic_sensor services/network/public/cpp net/proxy_resolution net/cookies
net/base net/http ui/base/ime ui/events/gesture_detection ui/ozone/platform/wayland/host
ui/views/controls/textfield ui/views/controls/button gpu/command_buffer/service/gr_shader_cache.cc
third_party/blink/renderer/modules/badging third_party/blink/renderer/modules/sensor
third_party/blink/renderer/core/editing/ime
""".split()
SUFFIXES = ('.h', '.cc', '.c', '.mm', '.mojom', '.ts', '.js', '.py', '.gn', '.java')

# Review pointers into the pinned bodies, not authorship or license classifiers.
ANCHORS = dict(row.split(' ', 1) for row in """
BUILD.gn pen_browser
build_dino_resources.py neterror.html
pen_announcement_feed.cc ValidateAndSort
pen_announcement_model.cc published_at >
pen_announcement_model.h kFeedPath
pen_announcements.cc BrowserReady
pen_announcements.h BrowserReady
pen_badging.cc fenced frame
pen_badging.h BindFrameBadgeService
pen_browser_client.cc CameraStreamMirrorSource
pen_browser_client.h BrowserMainParts
pen_browser_client_extensions.cc DetermineAddressSpaceFromURL
pen_browser_context.cc BrowserContext::
pen_browser_context.h CreateZoomLevelDelegate
pen_browser_main_parts.cc StartupResult
pen_browser_main_parts.h BrowserMainParts
pen_browser_store.cc ParseProfileDeletionIntent
pen_browser_store.h BrowserStore
pen_camera_orientation.h CameraOrientationProfile
pen_capsule.h PageHeadPull
pen_capture_grant.h CaptureGrant
pen_capture_permissions.cc Permission
pen_capture_permissions.h Permission
pen_capture_prompt.cc CapturePrompt
pen_capture_prompt.h CapturePrompt
pen_catalog.cc MakeSource
pen_catalog.h struct Source
pen_catalog_network.cc ResourceRequest
pen_catalog_network.h Network
pen_catalog_transfer.cc Transfer::Start
pen_catalog_transfer.h Transfer
pen_centered_ime.mojom InternalPageHost
pen_chrome_controls.cc views::
pen_chrome_controls.h views::
pen_cookie_key.h CookieKey
pen_diagnostics.cc SanitizeDiagnosticsLog
pen_diagnostics.h DiagnosticsGeometry
pen_dino.cc kDinoResource
pen_dino.h DinoPage
pen_download_database.cc CloseDatabase
pen_download_database.h sqlite3
pen_download_file.cc Lease
pen_download_file.h struct Lease
pen_download_files.cc kReserve
pen_download_files.h FileIdentity
pen_download_policy.h StrongEtag
pen_downloads.cc DownloadRow
pen_downloads.h DownloadRow
pen_exit.cc exit_code
pen_exit.h RequestExitCode
pen_extension_catalog.cc schema_version
pen_extension_catalog.h struct Detail
pen_extension_management_delegate.cc GetLaunchType
pen_extension_management_delegate.h ManagementAPIDelegate
pen_extension_package.cc Fingerprints
pen_extension_package.h LocalExtensionPackage
pen_extension_permission_prompt.cc ValidWarnings
pen_extension_permission_prompt.h Permission
pen_extension_surface.cc IsWebContentsCreationOverridden
pen_extension_surface.h Surface
pen_extension_sync_store.cc ValueStoreCache
pen_extension_sync_store.h ValueStoreCache
pen_extension_value_store.cc StoreRecord
pen_extension_value_store.h ValueStore
pen_extensions.cc Known
pen_extensions.h InstallPickerPathAllowed
pen_extensions_api.cc usbDevices
pen_extensions_api.h Action
pen_extensions_browser_client.cc ExtensionsBrowserClient
pen_extensions_browser_client.h ExtensionsBrowserClient
pen_extensions_clients.cc messaging_service_->Connect
pen_extensions_clients.h WillSendRequest
pen_extensions_content.cc ChromeContentBrowserClientExtensionsPart
pen_extensions_content.h ExtensionWebContentsObserver
pen_extensions_extra_api.cc IsTestAPI
pen_extensions_extra_api.h CreatePenExtensionsCoreAPIProvider
pen_extensions_system.cc ExtensionSystem
pen_extensions_system.h ExtensionSystem
pen_extensions_tab_api.cc ExtensionFunction
pen_extensions_tab_api.h ExtensionFunctionRegistry
pen_file_chooser.cc kPageSize
pen_file_chooser.h Chooser
pen_guest_directory.h Guest
pen_internal_page.cc InternalPage
pen_internal_page.h InternalPageRow
pen_internal_scheme.h Scheme
pen_keyboard_clipboard.cc KeyboardClipboard::Copy
pen_keyboard_edge_contacts.cc KeyboardEdgeContacts::
pen_keyboard_edge_contacts.h bool Feed
pen_keyboard_edit.cc KeyboardTextSnapshot::Update
pen_keyboard_edit.h KeyboardTextSnapshot
pen_keyboard_emoji.h kPenOneTimeCodeFlag
pen_keyboard_grapheme.h auto plain
pen_keyboard_mailbox.cc SafeId
pen_keyboard_mailbox.h KeyboardMailbox
pen_keyboard_performance.h KeyboardPerformance
pen_keyboard_queue.cc KeyboardQueue::
pen_keyboard_queue.h KeyboardQueue
pen_keyboard_session.h ValidKeyboardHostSession
pen_local_keyboard_preview.h Preview
pen_local_keyboard_view.h Keyboard
pen_main.cc ContentMainParams
pen_main_delegate.cc switches::kProcessType
pen_main_delegate.h MainDelegate
pen_native_keyboard.cc NativeKeyboard
pen_native_keyboard.h NativeKeyboard
pen_overflow_paging.h OverflowPaging
pen_page_canvas.h PageCanvasGeometry
pen_portal.cc DetectCaptivePortal
pen_portal.h CaptivePortalDetector
pen_portal_login.cc OpenURLFromTab
pen_portal_login.h Portal
pen_preferences.cc direct_browser
pen_preferences.h Preferences
pen_process_resources.h kEntropyDescriptor
pen_profile_path.h ProfileDirectory
pen_proxy_config.cc kProxyTraffic
pen_proxy_config.h ProxyConfigService
pen_proxy_endpoint.h g_uri_parse
pen_proxy_test.cc kTraffic
pen_proxy_test.h ProxyTest
pen_renderer_evidence.cc WriteRendererEvidence
pen_renderer_evidence.h WriteRendererEvidence
pen_renderer_status.h RendererFlags
pen_service_network.cc kServiceTraffic
pen_service_network.h ServiceResponse
pen_session_restore.h RestoreTabsRequested
pen_shader_cache.h kShaderCacheNames
pen_startup_preference.h SELECT value FROM meta
pen_state_main.cc main(
pen_strings.cc Localized
pen_strings.h Localized
pen_tab_departure.cc Tab
pen_tab_departure.h TabOpenRequest
pen_tab_lifecycle.cc CanStageDeferredPopup
pen_ui_geometry.h kPageProgressHeight
pen_ui_model.h CanCreateLogicalTab
pen_update_archive.cc Cancelled
pen_update_archive.h ArchiveError
pen_update_catalog_parser.cc OnHtmlDecoded
pen_update_catalog_parser.h kCatalogHtmlBytes
pen_update_controller.cc kCatalogBytes
pen_update_controller.h UpdateController
pen_update_download.cc HashDownloadRange
pen_update_download.h ServiceNetwork
pen_update_model.cc Number
pen_update_model.h struct Version
pen_update_resume.cc kMaximum
pen_update_resume.h kDownloadChunkBytes
pen_update_sources.cc kMaximumDnsInputs
pen_update_sources.h kSourceCandidateLimit
pen_update_verify_main.cc ReadDirectBrowserPreference
pen_upload_files.cc Leaf
pen_upload_files.h kMaxSelection
pen_web_dialog.cc WebDialog
pen_web_dialog.h WebDialog
pen_web_dialog_state.h WebDialogGeometry
pen_window.cc Window::
pen_window.h class Window
pen_window_announcements.cc CanShowAnnouncements
pen_window_downloads.cc Bytes
pen_window_extension_tabs.cc Window::
pen_window_extensions.cc LocalExtensionListing
pen_window_gestures.cc OnInputEvent
pen_window_internal.cc Window::
pen_window_menus.cc Window::
pen_window_page_tools.cc Window::
pen_window_renderer.cc RendererEvidenceFlags
pen_window_session.cc BeginRestart
pen_window_store.cc StorePanel
pen_window_tabs.cc RestoreTab
pen_window_toolbar.cc RefreshToolbarInputWidgets
pen_window_update.cc UpdatePlainText
pen_window_update_install.cc PrepareUpdateInstall
pen_web_sensor_provider.cc IsFusionSensorType
pen_web_sensor_provider.h CreateSensorInternal
pen_session_restore_test.cc RestorableNavigation
announcement_boundaries.h void Cancel
announcement_model_test.cc ValidateAndSort
announcements_test.cc TimeTicks
async_panel_reply_test.cc panel_guard.inc
browser_shader_cache_test.cc MakeRoot
browser_shutdown_budget_test.cc BrowserStore
browsing_data_completion_test.cc methods.inc
capsule_test.cc FreshTopPullOnly
capture_grant_test.cc CaptureGrant
dino_page_fixture.cc kDinoResource
extension_package_probe.cc ExtensionPackage
gpu_histogram_command_test.cc Browser.getHistograms
internal_page_fixture.cc PresentPenInternalPage
keyboard_edit_test.cc SplitsPair
keyboard_icu_boundary.cc ubrk_open
local_keyboard_contacts_test.cc KeyboardEdgeContacts
local_keyboard_geometry_dump.cc Keyboard
local_keyboard_preview_test.cc Preview
page_canvas_test.cc StepPageZoom
page_zoom_controls_test.cc Milliseconds
pen_diagnostics_unittest.cc SanitizeDiagnosticsLog
pen_extension_sync_store_unittest.cc ValueStore
pen_extension_value_store_unittest.cc ValueStore
pen_extensions_test.cc kOperations
pen_update_catalog_parser_unittest.cc ExtractUpdateHrefsWithDecoder
portal_fixture.cc PRODUCTION_CLASSIFIER
preference_reply_test.cc Preference
proxy_config_boundary.h ProxyConfig
proxy_config_test.cc ProxyConfigService
proxy_endpoint_test.cc socks5://proxy.example
proxy_settings_test.cc Proxy
proxy_test_result_test.cc PRODUCTION_DOWNLOADED
renderer_keyboard_edit_fixture.h renderer-delete-emoji.inc
renderer_publication_fixture.cc Renderer
run_pen_extension_sync_store_tests.py pen_extension_sync_store
run_pen_extension_value_store_tests.py pen_extension_value_store
run_pen_update_catalog_parser_tests.py pen_update_catalog_parser
session_exit_guard_test.cc BrowserStore
skia_shader_category_test.cc driver_link_program
startup_preference_test.cc INSERT INTO meta
update_controller_boundaries.h ParseRetryAfterHeader
update_controller_test.cc DiagnosticsQueueTestPeer
upload_files_test.cc uploads
wayland_configure_redraw_test.cc latch.inc
""".strip().splitlines())

# Comparator files can be counterexamples or build-time inputs; not findings of copying.
CASES = {
    'feed': ('owner-review', 'tools/announcement-source-v1.md',
        'pen_announcement_feed.cc pen_announcement_model.cc pen_announcement_model.h announcement_model_test.cc',
        ['chrome/browser/updates/announcement_notification/announcement_notification_service.cc:253']),
    'startup': ('owner-review', 'chromium/tests/test_startup_preference.py',
        'pen_startup_preference.h startup_preference_test.cc',
        ['chrome/browser/prefs/session_startup_pref.cc:109']),
    'catalog': ('owner-review', 'docs/extension-source/source-format-v1.md',
        'pen_extension_catalog.cc pen_extension_catalog.h',
        ['extensions/browser/updater/safe_manifest_parser.cc:37']),
    'capsule': ('owner-review', 'tools/CHROMIUM_CAPSULE_TOOLBAR.md',
        'pen_capsule.h capsule_test.cc',
        ['chrome/browser/ui/views/toolbar/toolbar_view.cc:1415']),
    'endpoint': ('owner-review', 'tools/PROXY_SUPPORT.md',
        'pen_proxy_endpoint.h proxy_endpoint_test.cc',
        ['net/base/proxy_string_util.cc:153']),
    'management': ('prior-credit', '',
        'pen_extension_management_delegate.cc',
        ['extensions/browser/api/management/management_api_delegate.h:78',
         'chrome/browser/extensions/api/management/chrome_management_api_delegate.cc:160']),
    'action': ('prior-credit', '',
        'pen_extensions_api.cc',
        ['chrome/browser/extensions/api/permissions/permissions_api.cc:146',
         'chrome/browser/extensions/api/permissions/permissions_api_helpers.cc:38',
         'chrome/browser/extensions/api/extension_action/extension_action_api.cc:379']),
    'tabs': ('prior-credit', '',
        'pen_extensions_clients.cc',
        ['chrome/renderer/extensions/api/tabs_hooks_delegate.cc:192']),
    'content': ('prior-credit', '',
        'pen_extensions_content.cc',
        ['chrome/browser/extensions/chrome_content_browser_client_extensions_part.cc:406',
         'chrome/browser/extensions/chrome_content_browser_client_extensions_part_bindings.cc:37']),
    'falcon-path': ('pb-explicit-bsd', 'chromium/tests/test_profile_path.py',
        'pen_profile_path.h',
        ['content/shell/browser/shell_browser_context.cc:91']),
    'cookie': ('pb-explicit-bsd', 'chromium/tests/test_cookie_key_fifo.py',
        'pen_cookie_key.h',
        []),
    'shader-cache': ('pb-explicit-bsd', 'chromium/tests/test_shader_cache_checks.py',
        'pen_shader_cache.h browser_shader_cache_test.cc',
        []),
    'histograms': ('pb-explicit-bsd', 'chromium/tests/test_gpu_histogram_command.py',
        'gpu_histogram_command_test.cc',
        []),
    'trace': ('pb-explicit-bsd', 'chromium/tests/test_memory_trace.py',
        'skia_shader_category_test.cc',
        []),
    'icu': ('spdx-only', 'chromium/tests/test_local_keyboard_actions.py',
        'keyboard_icu_boundary.cc renderer_keyboard_edit_fixture.h',
        []),
    'badging': ('upstream-context', '',
        'pen_badging.cc',
        ['chrome/browser/badging/badge_manager.cc:112']),
    'offline': ('upstream-context', 'chromium/embedder/build_dino_resources.py',
        'build_dino_resources.py pen_dino.cc dino_page_fixture.cc',
        ['components/neterror/resources/neterror.html:22']),
    'portal': ('upstream-context', 'chromium/tests/test_portal.py',
        'pen_portal.cc portal_fixture.cc',
        ['components/captive_portal/core/captive_portal_detector.cc:134']),
    'sensor': ('upstream-context', '',
        'pen_web_sensor_provider.cc pen_web_sensor_provider.h',
        ['services/device/generic_sensor/platform_sensor_provider_linux.cc:66']),
    'shell': ('upstream-context', '',
        'BUILD.gn pen_main.cc pen_main_delegate.cc',
        ['content/shell/BUILD.gn:546',
         'content/shell/app/shell_main.cc:60',
         'content/shell/app/shell_main_delegate.cc:442']),
}


def git(*args, repo=ROOT):
    return subprocess.check_output(['git', '--no-optional-locks', *args], cwd=repo)


def blob(rev, path, repo=ROOT):
    return git('show', rev + ':' + path, repo=repo)


def selection(rev):
    inventory = json.loads(blob(rev, 'docs/licensing/copyright-scope.json'))
    return {k: v for k, v in inventory['files'].items() if v['group'] in GROUPS}


def header(data):
    lines = data.decode().splitlines()
    if lines[0].startswith('#!'):
        lines = lines[1:]
    for i, line in enumerate(lines[:4]):
        if 'LICENSE' in line or 'SPDX-License-Identifier: BSD-3-Clause' in line:
            return '\n'.join(lines[:i+1])
    raise ValueError('Unexpected header')


def history(paths):
    changes = defaultdict(list)
    log = git('log', '--no-renames', '--format=:%H', '--name-status', BASE, '--', *paths)
    for line in log.decode().splitlines():
        if line.startswith(':'):
            commit = line[1:]
        elif line:
            status, name = line.split('\t')
            changes[name].append((commit, status))
    for name in paths:
        if ''.join(s for _, s in reversed(changes[name])) != 'A' + 'M' * (len(changes[name])-1):
            raise ValueError('Recheck path history: ' + name)
    return changes


def batch(repo, specs):
    with subprocess.Popen(['git', '--no-optional-locks', 'cat-file', '--batch'], cwd=repo,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        for spec in specs:
            proc.stdin.write((spec + '\n').encode())
            proc.stdin.flush()
            oid, kind, size = proc.stdout.readline().split()
            data = proc.stdout.read(int(size))
            if kind != b'blob' or proc.stdout.read(1) != b'\n':
                raise ValueError(spec)
            yield spec, oid.decode(), data
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError('git cat-file failed')


def tokens(data):
    words, lines = [], []
    for n, line in enumerate(data.splitlines(), 1):
        if line.lstrip().startswith((b'//', b'#', b'/*', b'* ')):
            continue
        row = re.findall(rb'\w+', line.split(b'//', 1)[0])
        words.extend(row)
        lines.extend([n] * len(row))
    return words, lines


def windows(words):
    return zip(*(words[i:] for i in range(MIN_WORDS)))


def scan(local, upstream, revision):
    all_paths = git('ls-tree', '-r', '--name-only', revision, '--', *AREAS, repo=upstream)
    paths = [p for p in all_paths.decode().splitlines() if p.endswith(SUFFIXES)]
    index = defaultdict(list)
    for path, (words, _) in local.items():
        for i, key in enumerate(windows(words)):
            index[key].append((path, i))
    best = {}
    for spec, _, data in batch(upstream, (revision + ':' + p for p in paths)):
        words, lines = tokens(data)
        for j, key in enumerate(windows(words)):
            for path, i in index.get(key, ()):
                own, numbers = local[path]
                if i and j and own[i-1] == words[j-1]:
                    continue
                count = MIN_WORDS
                while (i+count < len(own) and j+count < len(words)
                       and own[i+count] == words[j+count]):
                    count += 1
                if count > best.get(path, {}).get('words', 0):
                    best[path] = dict(words=count, line=numbers[i],
                                      upstream=spec.split(':', 1)[1], upstream_line=lines[j])
    return paths, best

# Verified comparison windows at introduction, against the first parent.
# A shared sequence can be an API idiom; these are pointers, not a copy verdict.
PREVIOUS = {
    'pen_window_tabs.cc': (68, 'chromium/embedder/pen_window.cc', 1328, 258),
    'pen_window_session.cc': (32, 'chromium/embedder/pen_window_menus.cc', 2374, 483),
    'pen_window_internal.cc': (64, 'chromium/embedder/pen_window_menus.cc', 803, 183),
    'pen_window_page_tools.cc': (50, 'chromium/embedder/pen_window_menus.cc', 704, 256),
    'pen_window_toolbar.cc': (69, 'chromium/embedder/pen_window_menus.cc', 2800, 505),
    'pen_window_gestures.cc': (195, 'chromium/embedder/pen_window_menus.cc', 2928, 576),
    'pen_catalog_network.cc': (66, 'chromium/embedder/pen_service_network.cc', 209, 19),
    'announcement_boundaries.h': (37, 'chromium/tests/update_controller_boundaries.h', 83, 32),
    'announcements_test.cc': (14, 'chromium/tests/update_controller_test.cc', 67, 84),
    'pen_file_chooser.cc': (147, 'chromium/embedder/pen_capture_prompt.cc', 81, 25),
    'pen_portal.cc': (63, 'chromium/embedder/pen_catalog_network.cc', 50, 19),
    'pen_portal_login.cc': (129, 'chromium/embedder/pen_extension_surface.cc', 292, 21),
    'pen_proxy_test.cc': (73, 'chromium/embedder/pen_catalog_network.cc', 66, 19),
    'page_zoom_controls_test.cc': (31, 'chromium/tests/capture_sessions_failure_test.cc', 25, 22),
    'pen_web_sensor_provider.cc': (51, 'chromium/embedder/pen_orientation_client.cc', 30, 22),
    'pen_keyboard_grapheme.h': (35, 'chromium/embedder/pen_native_keyboard_local.cc', 854, 47),
}


def verify_previous(name, added, data):
    line, source, other_line, size = PREVIOUS[name]
    words, numbers = tokens(data)
    old, lines = tokens(blob(added + '^1', source))
    for i, n in enumerate(numbers):
        if n == line and i + size <= len(words):
            for j, m in enumerate(lines):
                if m == other_line and words[i:i+size] == old[j:j+size]:
                    return dict(line=line, parent_path=source, parent_line=m, words=size)
    raise ValueError('No matching parent passage: ' + name)


def audit(upstream):
    files = selection(BASE)
    if files != selection(HISTORICAL) or sorted(Path(p).name for p in files) != sorted(ANCHORS):
        raise ValueError('Selection or reviewed inputs changed')
    chromium = json.loads(blob(BASE, 'chromium/sources.json'))['chromium']
    revision = chromium['revision']
    license_data = blob(BASE, 'chromium/embedder/LICENSE')
    if license_data != blob(revision, 'LICENSE', upstream):
        raise ValueError('Upstream LICENSE mismatch')
    cases, by_name = {}, {}
    for key, (decision, context, names, references) in CASES.items():
        for name in names.split():
            if name not in ANCHORS or name in by_name:
                raise ValueError(name)
            by_name[name] = key
        if context:
            blob(BASE, context)
        for ref in references:
            path, number = ref.split(':')
            blob(revision, path, upstream).splitlines()[int(number)-1]
        cases[key] = dict(decision=decision, local_context=context or None, upstream=references)

    changes = history(files)
    notices, local, rows = {}, {}, {}
    # Check all path revisions, including intermediate edits, not just the two tips.
    specs = [rev + ':' + p for p in files for rev, _ in changes[p]]
    old_headers = {}
    for spec, _, data in batch(ROOT, specs):
        rev, path = spec.split(':')
        if old_headers.setdefault(path, header(data)) != header(data):
            raise ValueError('Header transition: ' + spec)
        if rev == changes[path][-1][0] and Path(path).name in PREVIOUS:
            rows[path] = {'previous': verify_previous(Path(path).name, rev, data)}

    for path, entry in files.items():
        name = Path(path).name
        data = blob(BASE, path)
        if (hashlib.sha256(data).hexdigest() != entry['sha256']
                or data != blob(HISTORICAL, path) or old_headers[path] != header(data)):
            raise ValueError(path)
        notice = notices.setdefault(header(data), 'H' + str(len(notices)+1))
        chain = changes[path]
        added, last = chain[-1][0], chain[0][0]
        key = by_name.get(name)
        if key and cases[key]['decision'] == 'owner-review':
            context = cases[key]['local_context']
            if context not in git('diff', '--name-only', added+'^1', added).decode().splitlines():
                raise ValueError('Missing companion change: ' + name)
        marker = ANCHORS[name]
        number = next(n for n, line in enumerate(data.decode().splitlines(), 1) if marker in line)
        local[path] = tokens(data)
        rows.setdefault(path, {}).update(entry, header=notice, introduced=added,
            last_change=last, revisions=len(chain), snapshot=added.startswith(SNAPSHOTS),
            marker=marker, line=number, case=key, decision=cases[key]['decision'] if key else 'uncertain')
    corpus, hits = scan(local, upstream, revision)
    for path, row in rows.items():
        row['longest_match'] = hits.get(path)
    return dict(schema_version=1, base=BASE, historical=HISTORICAL, chromium=chromium,
        policy='Preserve all existing credits and BSD notices. No ownership or license change.',
        license_sha256=hashlib.sha256(license_data).hexdigest(),
        comparison=dict(areas=AREAS, suffixes=SUFFIXES, files=len(corpus), min_words=MIN_WORDS,
                        hits=len(hits), prior_windows=len(PREVIOUS)),
        headers={v:k for k,v in notices.items()}, cases=cases, total=len(rows),
        groups=Counter(v['group'] for v in rows.values()),
        decisions=Counter(v['decision'] for v in rows.values()),
        files=dict(sorted(rows.items())))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium', required=True, type=Path)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    report = audit(args.chromium)
    output = json.dumps(report, ensure_ascii=False, indent=2) + '\n'
    if args.check:
        if REPORT.read_bytes() != output.encode():
            raise SystemExit('Attribution report differs')
        print('Verified', report['total'], 'files;', report['comparison']['files'], 'upstream inputs')
    else:
        print(output, end='')


if __name__ == '__main__':
    main()
