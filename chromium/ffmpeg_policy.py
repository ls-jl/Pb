# SPDX-License-Identifier: AGPL-3.0-only OR LicenseRef-Pb-Alternative
"""Stable production proof, shared by the build recorder and AMR admission."""
import hashlib
import json
from pathlib import Path

REVIEW = 'chromium/licenses/ffmpeg-inputs.json'
PRODUCERS = ('chromium/engine_build.py', 'scripts/build_chromium_pen.sh',
             'chromium/verify_source.py', 'chromium/source_patches.py',
             'chromium/ffmpeg_policy.py', 'chromium/scripts/audit_ffmpeg_inputs.py',
             'chromium/scripts/collect_engine_relink.py', 'chromium/scripts/relink_ffmpeg.py', REVIEW)


def expected_report(project):
    raw = (project/REVIEW).read_bytes()
    review = json.loads(raw)
    report = dict(format='pb-ffmpeg-input-audit-v1', review_sha256=hashlib.sha256(raw).hexdigest(),
                  ffmpeg=review['ffmpeg'], upstream_correction=review['upstream_correction'],
                  config=dict(GPL=0, NONFREE=0, VERSION3=0), compile_members=len(review['objects']),
                  crc_sha256=review['dependencies']['libavutil/aarch64/crc.S'],
                  dependencies=review['dependencies'], objects=review['objects'])
    return (json.dumps(report, indent=2, sort_keys=True)+'\n').encode()
