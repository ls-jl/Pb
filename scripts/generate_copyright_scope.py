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
"""Inventory tracked working-tree sources. Run with --write to refresh, --check to verify."""
import argparse
from collections import Counter
from functools import lru_cache
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import zipfile
if __package__:
    from . import license_headers as headers
else:
    import license_headers as headers

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = 'docs/licensing/copyright-scope.json'
REUSE = 'REUSE.toml'
OUTPUTS = (INVENTORY, REUSE)
COMMAND = 'python3 -B scripts/generate_copyright_scope.py'
DUAL = 'AGPL-3.0-only OR LicenseRef-Pb-Alternative'
MALI_PERMISSION = 'LICENSES/Pb-Mali-Linking-Exception-1.0.txt'
HOLDER = 'Copyright (c) 2026 ls-jl and the respective Pb copyright holders'
ORIGINS = 'chromium/shared/source-origins.json'
BSD = 'chromium/embedder/LICENSE'
BSD_SURVEY = 'docs/licensing/chromium-attribution.json'
BSD_GROUPS = ('chromium-bsd-review', 'chromium-bsd-retained', 'pb-bsd-review', 'chromium-bsd-derived',
              'chromium-bsd-interface', 'chromium-bsd-preserved')
THIRD = 'THIRD_PARTY_LICENSES.md'
IME = 'chromium/input-method/'
SDK = 'jsapi/iot-miniapp-sdk/'
SDK_LOCK = 'licenses/falcon-sdk/source-lock.json'
PENCHAT = 'docs/licensing/penchat-scope.json'
KERNEL = ('chromium/driver-module/', 'chromium/driver-overlays/', 'chromium/kernel-compat/',
          'chromium/kernel-experiments/', 'chromium/driver-patches/', 'chromium/kernel-patches/',
          'chromium/mpp-driver-patches/')
RELOCATED = {
    'chromium/shared/DMABufCPUAccess.h', 'chromium/platform/browser-touch-gesture.c',
    'chromium/platform/browser-touch-gesture.h', 'chromium/gpu/mali-api-wrapper.c',
    'chromium/gpu/mali-gbm-compat.c', 'chromium/tests/browser-touch-gesture-test.c',
}
ISOLATION = {
    'chromium/platform/isolation/role-launch.h', 'tools/PB_PROCESS_ISOLATION.md',
    *('chromium/tests/' + name for name in (
        'fixtures/uid-workload.js', 'link_renderer_seed.py', 'renderer_uid_bridge.cc',
        'renderer_uid_fixture.cc', 'renderer_uid_gpu_probe.cc', 'renderer_uid_launch.sh',
        'renderer_uid_trial.py', 'role_isolation_host_test.cc', 'role_isolation_probe.cc',
        'summarize_renderer_uid.py', 'test_renderer_uid_report.py', 'y02_role_trial.py')),
}

# A project-specific implementation and its introduction together justify a
# question for the author, not a conclusion about ownership or a BSD withdrawal.
ATTRIBUTION_LEADS = [
    {
        'introduced': '8ab6408ae7187bd595a5b54d53ddc78ca018fd61',
        'paths': ['chromium/embedder/pen_announcement_model.h',
                  'chromium/tests/announcement_model_test.cc'],
        'evidence': 'Added together for Pb 1.2.1. Pb feed contract and standalone validation '
                    'cases for pen::announcements; check whether the Chromium credit is a template.',
    },
    {
        'introduced': '453fd87bc009581f5d077613f8e05b8efd6bb760',
        'paths': ['chromium/embedder/pen_startup_preference.h',
                  'chromium/tests/startup_preference_test.cc'],
        'evidence': 'Added together for the direct_browser setting. Reader and SQLite fixture '
                    'implement the Pb startup database contract; verify source lineage with author.',
    },
]


def group(scope, *evidence):
    return {'scope': scope, 'evidence': list(evidence)}


# These are routing decisions, not SPDX expressions for entire directories.
GROUPS = {
    'independent-agpl-only': group('Independent documentation or tests, without the Pb alternative '
                                   'or automatic Mali exception.', 'CONTRIBUTING.md', 'LICENSES/AGPL-3.0-only.txt'),
    'pb-scope-mapped': group('Only the Pb contribution identified in the separate scope map. '
                             'No whole-file grant.', 'docs/licensing/project-scope.json', 'LICENSE'),
    'preserved-input': group('Original bytes and applicable terms retained. No new grant inferred.',
                             'docs/licensing/project-scope.json', THIRD),
    'pb-contributions-only': group('Only identified Pb additions. No whole-file grant over templates or test inputs.',
                                  'docs/licensing/legacy-review.json', 'LICENSE'),
    'pb-original': group('Existing Pb dual SPDX header in project code; eligible original portions only.',
                         'LICENSE', 'LICENSING.md'),
    'pb-relocated': group('Documented project-authored WPE4YDPv2 moves; original MIT is provenance, '
                          'not a third current option. Preserve existing credits.', ORIGINS, THIRD, 'LICENSE'),
    'pb-candidate-unreviewed': group('Project integration without a conclusive header. '
                                     'Confirm authorship and any extracts before applying Pb terms.',
                                     'AGENTS.md', 'LICENSING.md'),
    'pb-tests-unreviewed': group('Host tests and fixtures without conclusive headers. Distinguish '
                                 'project harnesses from extracted methods and test inputs.', 'AGENTS.md', THIRD),
    'pb-tools-unreviewed': group('Project tools and diagnostics without conclusive headers. '
                                 'Review borrowed build and ABI material.', 'AGENTS.md', 'LICENSING.md'),
    'pb-research-unreviewed': group('Process-isolation research inputs without a conclusive header; '
                                    'merge provenance is not proof of exclusive rights.', 'tools/PB_PROCESS_ISOLATION.md'),
    'chromium-bsd-derived': group('Contains matching upstream implementation sections. Preserve BSD notices.',
                                  BSD, 'docs/licensing/bsd-followup.json', 'docs/licensing/bsd-followup.md'),
    'chromium-bsd-retained': group('Retain earlier upstream Chromium Authors credits and BSD notices '
                                   'on the extensions adaptations, including alongside newer credits.',
                                   BSD, 'chromium/sources.json'),
    'chromium-bsd-interface': group('Keep BSD on declarations, adapters and forwarding layers. '
                                    'No claim of exclusive upstream authorship.', BSD, 'docs/licensing/bsd-closeout.json'),
    'chromium-bsd-preserved': group('Retain existing BSD on explicit notices, resource glue and shared code. '
                                   'No new licensing claim.', BSD, PENCHAT, 'docs/licensing/bsd-closeout.json'),
    'chromium-bsd-review': group('Chromium attribution or BSD-style notice. Preserve BSD and check '
                                 'upstream versus local portions manually, including tests.', BSD, 'chromium/sources.json'),
    'pb-bsd-review': group('Pen Browser contributors under an explicit BSD-style notice. '
                           'Do not convert based on the contributor name.', BSD),
    'chromium-mixed-review': group('Chromium source or patch context; preserve BSD and per-file grants. '
                                   'Even a Pb SPDX line in an added hunk covers no upstream context.',
                                   BSD, 'chromium/sources.json'),
    'rockchip-patches': group('Imported Chromium patches; keep upstream file terms and meta-rockchip MIT notice.',
                               'chromium/patches/upstream-manifest.json', 'chromium/licenses/meta-rockchip-MIT.txt'),
    'dependency-patches-review': group('ANGLE, WebRTC, FFmpeg, MPP, V4L, system libraries or diagnostics patches; '
                                       'review individual targets and retained notices.', 'chromium/sources.json', THIRD),
    'kernel-gpl': group('GPL-2.0-only kernel sources, build inputs and explicitly marked tests/probes. '
                        'Retain Google, Linaro, TI and other notices where present.',
                        'chromium/driver-patches/LICENSES/GPL-2.0', THIRD),
    'kernel-uapi': group('GPL-2.0 WITH Linux-syscall-note, only as declared in this UAPI header.',
                         'chromium/driver-patches/LICENSES/Linux-syscall-note'),
    'kernel-patches-review': group('Linux, Rockchip and ARM changes: GPLv2 and per-file upstream variants. '
                                   'Do not infer a blanket syscall exception or resolve conflicting headers.',
                                   'chromium/driver-patches/README.md', 'chromium/kernel-patches/README.md', THIRD),
    'mpp-patches': group('Rockchip MPP targets retain GPL-2.0+ OR MIT. Separate Kbuilds and idle helper are GPL-only.',
                         'chromium/mpp-driver-patches/README.md'),
    'pb-penchat-owner': group('Only ls-jl’s confirmed original contributions to the reviewed Pb adaptations. '
                               'Earlier Apache grants and all external rights remain unchanged.',
                               PENCHAT, 'docs/licensing/penchat-scope.md', 'LICENSE', THIRD),
    'penchat-apache': group('Apache-2.0 PenChat adaptations and explicitly marked keyboard tests. '
                            'Keep UI, platform, update and input notices as applicable.',
                            IME + 'licenses/PenChat-LICENSE', IME + 'licenses/PenChat-NOTICE',
                            'chromium/licenses/PenChat-UI-NOTICE', 'chromium/licenses/PenChat-platform-NOTICE',
                            'chromium/licenses/PenChat-Update-NOTICE'),
    'penchat-attribution-review': group('Apache-2.0 SPDX with Chromium Authors credit on pinyin/keyboard '
                                        'work. Check credit separately; do not infer BSD or Pb-only rights.',
                                        IME + 'README.md', IME + 'licenses/PenChat-NOTICE'),
    'penchat-mixed-review': group('Chromium BSD context with PenChat UI/behavior references. Check '
                                  'Apache-2.0 portions and preserve both sets of notices.',
                                  BSD, 'chromium/licenses/PenChat-UI-source.json', IME + 'licenses/PenChat-NOTICE'),
    'pinyin-provenance': group('Retained converter, notices, historical hashes and current Rime import locks; '
                               'upstream terms, not new Pb code.', IME + 'provenance/import-lock.json', IME + 'README.md'),
    'pinyin-resource': group('Rime rime-pinyin-simp generated data, Apache-2.0, declared AOSP origin.',
                             IME + 'provenance/dictionary-lock.json', IME + 'licenses/rime-pinyin-simp-LICENSE'),
    'sdk-unknown': group('Not matched to a reviewed Falcon SDK file. No inferred license.', SDK_LOCK),
    'sdk-apache': group('AOSP Apache-2.0 declaration; no separate vendor credit. SDK adaptations are not '
                        'verified as identical to upstream.', IME + 'licenses/PenChat-LICENSE'),
    'sdk-bsd2': group('AOSP BSD-2-Clause declaration. Preserve full original conditions and disclaimer.',
                      SDK + 'include/utils/atomic-arm64.h', SDK + 'include/utils/atomic-x86_64.h'),
    'sdk-apache-review': group('AOSP portions: Apache-2.0. Separate Alibaba credit without express terms.',
                               IME + 'licenses/PenChat-LICENSE'),
    'sdk-bsd-review': group('Apple portions: BSD-2-Clause. Separate Alibaba credit without express terms.',
                            SDK + 'include/utils/Functional.h'),
    'sdk-alibaba-notice': group('Alibaba copyright only. No express redistribution terms in these headers.', SDK_LOCK),
    'sdk-jqutil-no-notice': group('JQ utility code without a file-level grant or verified parent license.', SDK_LOCK),
    'sdk-signal-review': group('Cites a public-domain tutorial and a mutex reference to MIT sigslot. '
                               'No inferred grant on the Falcon implementation.', SDK + 'include/jqutil_v2/JQSignal.h'),
    'sdk-quickjs': group('Exact AliOS-Things QuickJS header, including the three Falcon declaration lines. '
                         'File notice and upstream component license: MIT.', SDK + 'include/quickjs/quickjs.h'),
    'sdk-json11': group('Dropbox json11 portions: MIT. JQuick adaptations require separate review.',
                        SDK + 'include/jqutil_v2/jqbson.h'),
    'librga': group('Locked Rockchip librga source; Apache-2.0 COPYING and individual file notices.',
                    'licenses/rga/source-files.json', 'licenses/rga/COPYING'),
    'drm-headers': group('Vendored libdrm headers in librga; preserve individual permissive grants.',
                         'licenses/rga/README.md'),
    'abi-review': group('Check cited Rockchip ABI or PenChat references. Similar calibration or API usage '
                        'alone does not establish copying. Preserve existing headers.', THIRD),
    'artwork': group('Generated icon, glyph or chart; Noto CJK input under SIL OFL. Not a license determination '
                     'for all output artwork.', 'assets/licenses/pb-icon/README.md', 'assets/licenses/pb-icon/LICENSE',
                     'src/assets/periodic/provenance.json', 'src/assets/periodic-chart/provenance.json'),
    'periodic-data': group('CIAAW-derived facts, layout, theme and generated tables. Review source/data separately.',
                           'scripts/generate_periodic_data.py', 'assets/licenses/pb-icon/README.md'),
    'mozilla-ca': group('Mozilla trust data converted to PEM by curl; unmodified pinned snapshot.',
                        'licenses/runtime-assets/source.json', 'licenses/runtime-assets/MPL-2.0.txt',
                        'licenses/runtime-assets/ca-diff.json'),
    'historical-evidence': group('Historical snapshots, source receipts or prior notices only. '
                                 'Embedded terms remain attached to their recorded inputs.', 'LICENSING.md', THIRD),
    'provenance': group('Component origin, input manifest or source-delivery record; not a license grant.', THIRD),
    'vendor-notices': group('Preserved third-party license, notice or component documentation. '
                            'Mali EULA is specific to userspace, not kernel or Pb code.', THIRD),
    'project-notices': group('Project legal text, licensing metadata or generated legal payload; '
                             'quoted terms do not license the surrounding code.', 'LICENSE', 'LICENSING.md'),
    'documentation': group('Project documentation and reports; check quotations and external material separately.',
                           'AGENTS.md'),
    'configuration': group('Build, dependency, overlay or fixture metadata; no blanket dependency grant.', 'AGENTS.md'),
    'unreviewed': group('Unknown scope or conflicting evidence. Review before assigning any terms.', 'LICENSING.md'),
}

# Leave mixed or uncertain groups without a whole-file expression.
for key, expression in {
    'pb-original': DUAL, 'pb-relocated': DUAL, 'pb-penchat-owner': DUAL,
    'mozilla-ca': 'MPL-2.0', 'penchat-apache': 'Apache-2.0',
    'penchat-attribution-review': 'Apache-2.0', 'pinyin-resource': 'Apache-2.0',
    'kernel-gpl': 'GPL-2.0-only', 'kernel-uapi': 'GPL-2.0 WITH Linux-syscall-note',
    'sdk-apache': 'Apache-2.0', 'sdk-bsd2': 'BSD-2-Clause', 'sdk-quickjs': 'MIT',
}.items():
    GROUPS[key]['expression'] = expression

for key, expression in {
    'sdk-apache-review': 'Apache-2.0', 'sdk-bsd-review': 'BSD-2-Clause',
    'sdk-json11': 'MIT',
}.items():
    GROUPS[key]['upstream_expression'] = expression

PROJECT_NOTICES = (*OUTPUTS, 'LICENSE', 'COPYRIGHT', 'LICENSING.md', 'LICENSING.zh-CN.md', THIRD,
                   'src/data/pb-legal.js', 'docs/licensing/alternative-license-policy.md',
                   'docs/licensing/alternative-license-template.md', 'docs/licensing/authorization-request.md')
EXACT = {
    **dict.fromkeys(PROJECT_NOTICES, 'project-notices'),
    **dict.fromkeys(('docs/licensing/historical-releases.json', BSD_SURVEY,
                     'docs/licensing/mali-combination.json', 'docs/licensing/linked-source.json', ORIGINS,
                     'docs/licensing/mali-combination-3c1a49d7.json',
                     'docs/licensing/linked-source-3c1a49d7.json',
                     'docs/licensing/mali-combination-3e75a927.json',
                     'docs/licensing/linked-source-3e75a927.json',
                     'docs/licensing/codec-scope-ae73728f.json',
                     'chromium/tests/fixtures/project-history-baselines.json',
                     'chromium/tests/fixtures/async-panel-baseline.json'), 'historical-evidence'),
    **dict.fromkeys((PENCHAT, 'docs/licensing/third-party-components.json', 'chromium/sources.json',
                     'docs/licensing/contributor-rights.json',
                     'docs/licensing/contributor-commissioning-20261214.json',
                     'docs/licensing/contributor-disposition-20261214.json',
                     'docs/licensing/capsule-origin-20261214.json',
                     'docs/licensing/header-review.json',
                     'docs/licensing/header-revisions.json',
                     'docs/licensing/contribution-register.json',
                     'docs/licensing/legacy-review.json', 'docs/licensing/historical-prose.json',
                     'docs/licensing/project-scope.json',
                     'docs/licensing/native-bsd-review.json',
                     'docs/licensing/bsd-followup.json',
                     'docs/licensing/bsd-snapshots.json',
                     'docs/licensing/bsd-extensions.json',
                     'docs/licensing/bsd-closeout.json',
                     'chromium/dependency-patches/mpp/reviewed.json',
                     'chromium/baseline.json', 'chromium/glibc229_sources.json',
                     'chromium/patches/upstream-manifest.json', 'src/assets/periodic/provenance.json',
                     'src/assets/periodic-chart/provenance.json'), 'provenance'),
    BSD: 'vendor-notices',
    'chromium/kernel-experiments/dma-heap/UPSTREAM_NOTICE.txt': 'vendor-notices',
    'icon.png': 'artwork',
    'chromium/tests/rtc_stats_iterator_fixture.cc': 'chromium-mixed-review',
    'chromium/patches/0970-penchat-touch-selection-style.patch': 'penchat-mixed-review',
    'tools/diagnostics/rga_rotate_probe.c': 'abi-review',
    'chromium/platform/pen-display-profile.h': 'abi-review',
    'jsapi/src/jsapi_browser/BrowserTouchPlatform.h': 'abi-review',
}
SOURCE_SUFFIXES = {'.c', '.h', '.cc', '.cpp', '.inc', '.mojom', '.gn', '.S', '.js', '.cjs',
                   '.mjs', '.html', '.vue', '.sh', '.py', '.cmake'}
PROJECT_DIRS = ('api-mock/', 'src/', 'scripts/', 'jsapi/src/', 'jsapi/tests/', 'jsapi/tools/',
                'tests/fixtures/', 'tools/diagnostics/', 'chromium/embedder/', 'chromium/encoder/',
                'chromium/gpu/', 'chromium/media/', 'chromium/platform/', 'chromium/runtime/',
                'chromium/scripts/', 'chromium/shared/', 'chromium/tests/', 'chromium/build-support/')
SPDX = re.compile(r'^\s*(?://|/\*|\*|#)\s*(?:Copyright .*? )?SPDX-License-Identifier:\s*([^\n]+)', re.M)
PB_HEADER = re.compile(r'^\s*(?://|/\*|#)\s*(?:Copyright \(c\) 2026 ls-jl\. )?SPDX-License-Identifier: '
                       + re.escape(DUAL) + r'(?: \*/)?\s*$', re.M)


@lru_cache(maxsize=1)
def sdk_review():
    return json.loads(local_file(SDK_LOCK).read_bytes())


def sdk_group(path, data):
    # The example's declarations describe specific files, not everything
    # matching a header substring or an adjacent npm package.
    row = sdk_review()['files'].get(path.removeprefix(SDK))
    if not row or row['sha256'] != hashlib.sha256(data).hexdigest():
        return 'sdk-unknown'
    if not row['group'].startswith('sdk-') or row['group'] not in GROUPS:
        raise ValueError('Invalid SDK scope: ' + path)
    return row['group']


def verify_sdk_archive(path):
    record = sdk_review()
    info = record['archive']
    with path.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != info['sha256']:
            raise ValueError('SDK example ZIP does not match the reviewed snapshot')
        stream.seek(0)
        prefix = info['prefix']
        with zipfile.ZipFile(stream) as archive:
            files = [n for n in archive.namelist() if n.startswith(prefix) and not n.endswith('/')]
            if len(files) != len(record['files']) or set(files) != {prefix+n for n in record['files']}:
                raise ValueError('SDK archive inventory mismatch')
            for name in files:
                if archive.read(name) != local_file(SDK + name[len(prefix):]).read_bytes():
                    raise ValueError('SDK archive bytes differ: ' + name)


@lru_cache(maxsize=1)
def owner_grants():
    review = json.loads(local_file(PENCHAT).read_bytes())
    if review['pb_expression'] != DUAL:
        raise ValueError('Unexpected PenChat grant')
    pins = {}
    for name, row in review['files'].items():
        if row['status'] != 'approved':
            continue
        original = subprocess.check_output(['git','show', headers.BASE+':'+name], cwd=ROOT)
        if headers.sha(original) != row['reviewed_sha256']:
            raise ValueError('PenChat baseline differs: '+name)
        pins[name] = headers.sha(headers.convert(name, original, 'pb-penchat-owner')[0])
    return pins


@lru_cache(maxsize=1)
def capsule_grants():
    from capsule_origin import approved
    return approved(ROOT)


def classify(path, data):
    """Resolve non-source and third-party boundaries before reading any project markers."""
    if path.startswith('scripts/header-review/') and path.endswith('.json'):
        return 'provenance'
    if path == 'scripts/generate_periodic_chart.py.license':
        return 'project-notices'
    if path in EXACT:
        return EXACT[path]
    file = PurePosixPath(path)
    if path.startswith(('assets/licenses/chromium-icon/', 'licenses/mali/retired/',
                        'chromium/source-delivery/releases/', 'chromium/licenses/engine-metadata-')):
        return 'historical-evidence'
    if path.startswith('LICENSES/'):
        return 'project-notices' if path == MALI_PERMISSION or file.stem in ('AGPL-3.0-only', 'LicenseRef-Pb-Alternative') else 'vendor-notices'
    if path.startswith(('licenses/', 'chromium/licenses/', 'assets/licenses/',
                        'chromium/driver-patches/LICENSES/', IME + 'licenses/')):
        return 'provenance' if file.suffix == '.json' else 'vendor-notices'
    if path.startswith('chromium/third_party/librga/'):
        return 'drm-headers' if '/3rdparty/libdrm/' in path else 'librga'
    if path.startswith(IME + 'provenance/'):
        return 'pinyin-provenance'
    if path == 'assets/certs/ca-certificates.crt':
        pin = json.loads(local_file('licenses/runtime-assets/source.json').read_bytes())['ca']
        return 'mozilla-ca' if hashlib.sha256(data).hexdigest() == pin['sha256'] else 'unreviewed'
    if path in (IME + 'resources/dictionary.data', IME + 'resources/pinyin.txt'):
        return 'pinyin-resource'
    if path.startswith(('src/assets/periodic/', 'src/assets/periodic-chart/')) and file.suffix in ('.png', '.svg'):
        return 'artwork'
    if path.startswith('src/data/periodic-') and file.suffix in ('.js', '.json'):
        return 'periodic-data'
    if path.startswith('chromium/source-delivery/'):
        return 'provenance'
    if file.suffix == '.patch':
        if path.startswith('chromium/patches/upstream/'):
            return 'rockchip-patches'
        if path.startswith('chromium/patches/'):
            return 'chromium-mixed-review'
        if path.startswith('chromium/mpp-driver-patches/'):
            return 'mpp-patches'
        if path.startswith(KERNEL):
            return 'kernel-patches-review'
        if path.startswith(('chromium/dependency-patches/', 'chromium/library-patches/', 'tools/diagnostics/')):
            return 'dependency-patches-review'
        return 'unreviewed'

    if path.startswith(SDK):
        return sdk_group(path, data)
    if headers.agpl_only(path, data):
        return 'independent-agpl-only'
    item = headers.supplemental_review()['files'].get(path)
    if item and item['decision'] in ('map','sidecar','preserve'):
        if hashlib.sha256(data).hexdigest() != headers.live_hash(path,item['before']):
            return 'unreviewed'
        if item['group'] in ('documentation','pb-bsd-review'):
            return item['group']
        return 'preserved-input' if item['decision']=='preserve' else 'pb-scope-mapped'
    head = data[:8192].decode('utf-8', errors='replace')
    managed = headers.reviewed().get(path)
    if managed and managed['group'] not in ('pb-penchat-owner', 'documentation'):
        if hashlib.sha256(data).hexdigest() != managed['after']:
            return 'unreviewed'
        headers.check_file(path, managed, data)
        if managed.get('contributions_only'):
            return 'pb-contributions-only'
        return 'pb-relocated' if path in RELOCATED else 'pb-original'
    if file.suffix == '.md' or (path.startswith('docs/extension-source/') and file.suffix in ('.json', '.html')):
        return 'documentation'
    if path in ('.gitignore', '.gitattributes', 'package.json', 'package-lock.json', 'src/app.json',
                'scripts/periodic-assets.requirements.txt', 'chromium/requirements.txt'):
        return 'configuration'
    if path.startswith('chromium/') and (file.suffix in ('.map', '.conf', '.ini') or
                                         file.name in ('.gitignore', 'series', 'overlay.json') or
                                         (file.suffix == '.json' and path.startswith('chromium/tests/'))):
        return 'configuration'
    if any(part in file.parts for part in ('vendor', 'third_party', 'node_modules', '3rdparty')):
        return 'unreviewed'
    if not (path.startswith(PROJECT_DIRS + KERNEL) or
            (file.parent.as_posix() in ('chromium', 'tools') and file.suffix in SOURCE_SUFFIXES) or
            path in ('jsapi/CMakeLists.txt', IME + 'BUILD.gn', IME + 'pen_pinyin_engine.cc',
                     IME + 'pen_pinyin_engine.h', IME + 'pen_pinyin_decoder.h', IME + 'pen_pinyin_decoder.cc')):
        return 'unreviewed'
    if file.suffix not in SOURCE_SUFFIXES and file.name not in ('CMakeLists.txt', 'Kbuild', 'Makefile'):
        return 'unreviewed'

    # Only actual leading comment lines may qualify a file. A test string,
    # quoted old grant or injected source later in the file cannot opt it in.
    header = []
    for line in head.splitlines():
        if line.strip() and not line.lstrip().startswith(('//', '/*', '*', '#')):
            break
        header.append(line)
    header = '\n'.join(header)
    identifiers = [value.removesuffix('*/').strip() for value in SPDX.findall(header)]
    if path in capsule_grants():
        return ('pb-original' if identifiers == [DUAL] and
                hashlib.sha256(data).hexdigest() == capsule_grants()[path] else 'unreviewed')
    if path in owner_grants():
        if identifiers == [DUAL] and hashlib.sha256(data).hexdigest() == owner_grants()[path]:
            return 'pb-penchat-owner'
        return 'unreviewed'
    if path in (IME+'pen_pinyin_decoder.h', IME+'pen_pinyin_decoder.cc'):
        header = header.replace('// Copyright (c) 2026 ls-jl.', '')
    if identifiers == ['GPL-2.0-only']:
        return 'kernel-gpl'
    if identifiers == ['GPL-2.0 WITH Linux-syscall-note'] and path.startswith(KERNEL):
        return 'kernel-uapi'
    if path.startswith(KERNEL):
        return 'unreviewed'
    chromium = 'The Chromium Authors' in header
    bsd = 'BSD-style' in header or identifiers == ['BSD-3-Clause']
    if identifiers == ['Apache-2.0'] and not bsd:
        if chromium:
            return 'penchat-attribution-review'
        if 'PenChat' in header:
            return 'penchat-apache'
        return 'unreviewed'
    if chromium or bsd:
        if identifiers and identifiers != ['BSD-3-Clause']:
            return 'unreviewed'
        if 'PenChat' in head or path == 'chromium/embedder/pen_local_keyboard_layout.h':
            return 'penchat-mixed-review'
        if 'Pen Browser contributors' in header:
            return 'pb-bsd-review'
        if re.search(r'Copyright (2012|2014|2017) The Chromium Authors', header):
            return 'chromium-bsd-retained'
        if path in headers.bsd_followup()['derived']:
            return 'chromium-bsd-derived'
        retained = headers.bsd_closeout()['retained'].get(path)
        if retained:
            return retained['group']
        return 'chromium-bsd-review'
    if identifiers and (identifiers != [DUAL] or not PB_HEADER.search(header)):
        return 'unreviewed'
    if re.search(r'copyright|permission is hereby granted|licensed under|redistribution and use|'
                 r'Portions adapted from|PenChat|SPDX-License-Identifier:', PB_HEADER.sub('', header), re.I):
        return 'unreviewed'
    if path in RELOCATED:
        return 'pb-relocated'
    if identifiers == [DUAL]:
        return 'pb-original'
    if path.startswith('chromium/embedder/'):
        return 'chromium-mixed-review'
    if path in ISOLATION:
        return 'pb-research-unreviewed'
    if path.startswith(('chromium/tests/', 'tests/', 'jsapi/tests/', 'scripts/test_')):
        return 'pb-tests-unreviewed'
    if path.startswith(('scripts/', 'tools/', 'chromium/scripts/', 'chromium/build-support/')) or file.suffix == '.py':
        return 'pb-tools-unreviewed'
    return 'pb-candidate-unreviewed'


def index_paths():
    # --stage exposes conflicts, symlinks and gitlinks without refreshing the index.
    raw = subprocess.check_output([
        'git', '--no-optional-locks', 'ls-files', '--cached', '--stage', '-z', '--',
        '.', ':(top,exclude)extensions/**',
    ], cwd=ROOT)
    paths = []
    for entry in raw.split(b'\0'):
        if not entry:
            continue
        record, name = entry.split(b'\t', 1)
        mode, _, stage = record.split()
        if stage != b'0' or mode not in (b'100644', b'100755'):
            raise ValueError(f'Unmerged or non-regular tracked input: {name!r}')
        paths.append(name.decode('utf-8'))
    return sorted(paths)


def local_file(name):
    file = ROOT / name
    if file.resolve() != file or file.is_symlink() or (file.exists() and not file.is_file()):
        raise ValueError(f'Expected a regular project file: {name!r}')
    return file


def inventory():
    headers.revisions()
    files = {}
    chromium_credits = set()
    paths = index_paths()
    for path in paths:
        # Outputs are still classified once tracked, but never feed their own bytes back in.
        data = b'' if path in OUTPUTS else local_file(path).read_bytes()
        if path == 'LICENSE' and (HOLDER.encode() not in data or
                                  ('SPDX-License-Identifier: ' + DUAL).encode() not in data):
            raise ValueError('Review project holder and dual expression against LICENSE')
        if path == ORIGINS and set(json.loads(data)['files']) != RELOCATED:
            raise ValueError('Review changed source-origins.json paths before updating RELOCATED')
        files[path] = {
            'group': classify(path, data),
            'sha256': None if path in OUTPUTS else hashlib.sha256(data).hexdigest(),
        }
        if files[path]['group'] == 'chromium-bsd-review' and data.startswith(b'// Copyright 2026 The Chromium Authors'):
            chromium_credits.add(path)

    sdk_paths = {n for n in paths if n.startswith(SDK)}
    if (sdk_paths != {SDK+n for n in sdk_review()['files']} or
            any(files[n]['group'] == 'sdk-unknown' for n in sdk_paths)):
        raise ValueError('Review changed SDK files against upstream evidence before refreshing scope')
    if any(files.get(n, {}).get('group') != 'pb-penchat-owner' for n in owner_grants()):
        raise ValueError('Recheck the scope of changed PenChat adaptations before refreshing the inventory')
    from capsule_origin import approved as capsule_approved
    for name in capsule_approved(ROOT):
        if files.get(name, {}).get('group') != 'pb-original':
            raise ValueError('Recheck capsule ownership/header: ' + name)
    for name, review in headers.bsd_followup()['derived'].items():
        if files.get(name) != dict(group='chromium-bsd-derived', sha256=review['sha256']):
            raise ValueError('Recheck upstream-derived source: '+name)
    for name, review in headers.bsd_closeout()['retained'].items():
        if (review['group'] not in ('chromium-bsd-interface', 'chromium-bsd-preserved') or
                files.get(name) != dict(group=review['group'], sha256=headers.live_hash(name,review['before']))):
            raise ValueError('Recheck retained BSD source: '+name)
        files[name]['retention_reason'] = review['reason']
    for name, review in headers.supplemental_review()['files'].items():
        # Later promotions were still unheaded in the revision baseline.
        base = review.get('after',review['before']) if name in headers.original_index()['files'] else review['before']
        if files.get(name,{}).get('sha256') != headers.live_hash(name,base):
            raise ValueError('Recheck supplemental scope: '+name)
        files[name]['project_scope'] = review['scope']
        files[name]['project_decision'] = review['decision']
    for name, review in headers.scoped_review().items():
        if files.get(name) != dict(group='pb-contributions-only', sha256=headers.live_hash(name,review['after'])):
            raise ValueError('Recheck scoped Chromium additions: '+name)
        files[name].update(bsd_notice=BSD, pb_scope=list(review['symbols']))
    for name, review in headers.native_review().items():
        if files.get(name) != dict(group='pb-original',sha256=headers.live_hash(name,review['after'])):
            raise ValueError('Recheck scoped native source: '+name)
    if files['assets/certs/ca-certificates.crt']['group'] != 'mozilla-ca':
        raise ValueError('Review modified CA bundle')
    references = {name for group in GROUPS.values() for name in group['evidence']}
    missing = (references | RELOCATED | ISOLATION) - files.keys()
    if missing:
        raise ValueError(f'Review missing provenance inputs: {sorted(missing)[:5]}')
    # New notices become evidence only when tracked, not merely present on disk.
    groups = {key: {**value, 'evidence': list(value['evidence'])} for key, value in GROUPS.items()}
    if BSD_SURVEY in files:
        survey = json.loads(local_file(BSD_SURVEY).read_bytes())
        if files[BSD]['sha256'] != survey['license_sha256']:
            raise ValueError('Review changed Chromium BSD license text')
        for name, row in files.items():
            if row['group'] not in BSD_GROUPS:
                continue
            historic = survey['files'].get(name)
            # Never carry historical authorship candidates across new content.
            row['bsd_notice'] = BSD
            row['bsd_survey'] = (historic['decision'] if historic and historic['sha256'] == row['sha256']
                                 else 'not-reviewed-at-this-hash')
    for path, keys in {
        'COPYRIGHT': ('project-notices', 'pb-original', 'pb-relocated'),
        'LICENSES/AGPL-3.0-only.txt': ('project-notices',),
        MALI_PERMISSION: ('project-notices', 'pb-original', 'pb-relocated', 'pb-penchat-owner'),
        'LICENSES/LicenseRef-Pb-Alternative.txt': ('project-notices',),
        'licenses/falcon-sdk/README.md': tuple(k for k in GROUPS if k.startswith('sdk-')),
        SDK_LOCK: tuple(k for k in GROUPS if k.startswith('sdk-') and SDK_LOCK not in groups[k]['evidence']),
        'licenses/quickjs/LICENSE': ('sdk-quickjs',),
        'licenses/json11/LICENSE': ('sdk-json11',),
        'docs/licensing/historical-releases.json': ('historical-evidence',),
        'docs/licensing/bsd-snapshots.json': ('pb-original', 'pb-contributions-only'),
        'docs/licensing/bsd-snapshots.md': ('pb-original', 'pb-contributions-only'),
        'docs/licensing/bsd-extensions.json': ('pb-original', 'pb-contributions-only'),
        'docs/licensing/bsd-extensions.md': ('pb-original', 'pb-contributions-only'),
        'docs/licensing/bsd-closeout.json': ('pb-original', 'pb-contributions-only'),
        'docs/licensing/bsd-closeout.md': ('pb-original', 'pb-contributions-only',
                                           'chromium-bsd-interface', 'chromium-bsd-preserved'),
        'docs/licensing/project-scope.json': ('pb-original','pb-contributions-only','pb-bsd-review','documentation'),
        'docs/licensing/project-scope.md': ('pb-original','pb-contributions-only','pb-bsd-review',
                                           'documentation','pb-scope-mapped','preserved-input'),
        BSD_SURVEY: BSD_GROUPS,
        'docs/licensing/third-party-components.json': ('vendor-notices',),
    }.items():
        if path in files:
            for key in keys:
                groups[key]['evidence'].append(path)
    counts = Counter(item['group'] for item in files.values())
    if counts.keys() - GROUPS.keys():
        raise ValueError('Missing group definition')
    return {
        'schema_version': 1,
        'regenerate': COMMAND + ' --write',
        'check': COMMAND + ' --check',
        'scope': {
            'selection': 'Git tracked paths only, working-tree SHA-256. Track additions before regenerating.',
            'excluded': ['extensions/**'],
            'digest_exempt': list(OUTPUTS),
            'limits': 'Source provenance only. No relicensing, ownership determination or binary clearance. '
                      'Unreviewed paths require manual review; a passing check means inventory freshness only.',
            'pb_expression': DUAL,
            'agpl_additional_permission': {'notice': MALI_PERMISSION, 'section': 7,
                'scope': 'Covered Pb Code only, not a file-wide or third-party grant. Removable.'},
            'reuse_groups': ['pb-original', 'pb-relocated'],
            'alternative': 'Separate written authorization required; no automatic grant.',
        },
        'process_isolation': {
            'merge': '47736767442d376baa0cbcb566fddc54575f2f64',
            'paths': sorted(ISOLATION),
        },
        'attribution_review': {
            'policy': 'Possible Pb-only misattributions, not verified. Compare upstream and obtain author '
                      'confirmation. The path, year and Git author alone are not proof. Preserve BSD notices.',
            'leads': [lead for lead in ATTRIBUTION_LEADS if chromium_credits.issuperset(lead['paths'])],
        },
        'total': len(files),
        'counts': dict(sorted(counts.items())),
        'groups': groups,
        'files': files,
    }


def reuse_toml(report):
    lines = [
        '# Generated by ' + COMMAND + ' --write',
        '# Partial annotations for evidenced Pb code only; not blanket REUSE coverage.',
        '# AGPL section 7, Covered Pb Code only: ' + MALI_PERMISSION,
        '# See ' + INVENTORY + ' for other terms and outstanding reviews.',
        'version = 1',
    ]
    for key in report['scope']['reuse_groups']:
        paths = [path for path, info in report['files'].items() if info['group'] == key]
        if not paths:
            continue
        lines.extend(['', '# ' + GROUPS[key]['scope'], '[[annotations]]', 'path = ['])
        for path in paths:
            if not re.fullmatch(r'[a-zA-Z0-9_./+$ -]+', path):
                raise ValueError(f'Review REUSE pattern characters in {path!r}')
            lines.append('  "' + path + '",')
        lines.extend([']', 'precedence = "closest"', f'SPDX-FileCopyrightText = "{HOLDER}"',
                      f'SPDX-License-Identifier = "{DUAL}"'])
    return '\n'.join(lines) + '\n'


def render(report):
    return {
        INVENTORY: (json.dumps(report, indent=2, ensure_ascii=False) + '\n').encode(),
        REUSE: reuse_toml(report).encode(),
    }


def refresh(outputs, write=False):
    stale = []
    for path, data in outputs.items():
        file = local_file(path)
        if file.exists() and file.read_bytes() == data:
            continue
        stale.append(path)
        if write:
            if file.exists() and file.stat().st_nlink != 1:
                raise ValueError(f'Refusing to rewrite linked output: {path}')
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
    return stale


def changed_paths(report):
    try:
        previous = json.loads(local_file(INVENTORY).read_bytes())['files']
    except (FileNotFoundError, ValueError, TypeError, KeyError):
        return []
    if not isinstance(previous, dict):
        return []
    current = report['files']
    return sorted(p for p in previous.keys() | current.keys() if previous.get(p) != current.get(p))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--check', action='store_true', help='compare both outputs without writing')
    mode.add_argument('--write', action='store_true', help='regenerate only the two inventory outputs')
    parser.add_argument('--sdk-archive', type=Path, help='also compare the original jqutil example ZIP, without extraction')
    args = parser.parse_args()
    try:
        if args.sdk_archive:
            verify_sdk_archive(args.sdk_archive)
        report = inventory()
        stale = refresh(render(report), args.write)
        if args.check and INVENTORY in stale:
            changed = changed_paths(report)
            if changed:
                print(f'Changed inputs ({len(changed)}, first 5): {changed[:5]!r}', file=sys.stderr)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"{report['total']} tracked paths (excluding extensions/**): {report['counts']}")
    if stale and args.check:
        print(f"Stale: {', '.join(stale)}. Run {COMMAND} --write", file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
