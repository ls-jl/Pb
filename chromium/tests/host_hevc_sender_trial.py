#!/usr/bin/env python3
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
"""Host-only smoke; no browser/device or decoded RTP acceptance is inferred."""
import argparse
import hashlib
import json
from pathlib import Path
import time
import uuid
from native_hevc_rtc import HostHevcSender
from native_hevc_checks import verify_fixture


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--tools',type=Path,required=True)
    parser.add_argument('--fixture',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();verify_fixture(args.fixture)
    args.output.mkdir(parents=True,exist_ok=False,mode=0o700)
    sender=HostHevcSender(args.tools,args.fixture/'hevc-packets.json',args.output,uuid.uuid4().hex)
    result={'kind':'host-only-hevc-webrtc-smoke','browser_accepted':False,'passed':False}
    try:
        sender.start();offer=sender.wait('offer')
        assert 'h265/90000' in offer['sdp'].lower() and 'opus/48000' in offer['sdp'].lower()
        time.sleep(2);sender.send('stats');stats=sender.wait('stats')
        assert stats['audio_buffers']>0 and stats['audio_energy']>1e-8,stats
        result.update(passed=True,offer_sha256=hashlib.sha256(offer['sdp'].encode()).hexdigest(),
            ready=sender.latest.get('ready'),stats=sender.latest.get('stats'),identity=sender.identity)
    finally:
        sender.close();result['closed']=sender.process is None or sender.process.poll() is not None
        result['passed']=result['passed'] and result['closed'] and sender.identity.get('exit_code')==0
        (args.output/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
    assert result['passed'],result
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
