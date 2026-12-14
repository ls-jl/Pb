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
"""Explicit host-only integration check, not pen hardware/media acceptance."""
import argparse
import hashlib
import json
from pathlib import Path
import time

from native_media_checks import start_fixture_server
from native_remote_rtc import RTCSignaling,HostRTCSender


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--chrome',required=True,type=Path)
    parser.add_argument('--fixtures',required=True,type=Path)
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    state={'scope':'Host-only owned Chrome sender/receiver integration; no device acceptance','restored':False}
    signaling=RTCSignaling()
    server,thread=start_fixture_server(args.fixtures,'http://127.0.0.1:0/',
        ('remote-rtc-seat.html','test-720p30.mp4'),signaling=signaling)
    url='http://127.0.0.1:'+str(server.server_port)
    sender=HostRTCSender(url,signaling,args.output,args.chrome)
    receiver=HostRTCSender(url,signaling,args.output/'receiver',args.chrome)
    (args.output/'receiver').mkdir()
    try:
        sender.start();receiver.start();session=sender.prepare()
        receiver.client.call('Page.navigate',{'url':url+'/remote-rtc-seat.html?role=receiver&session='+session})
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            value=receiver.observe()
            if value and value.get('ready'):break
            time.sleep(.1)
        else:raise AssertionError('Host receiver did not navigate')
        for kind in ('mousePressed','mouseReleased'):
            receiver.client.call('Input.dispatchMouseEvent',{'type':kind,'x':180,'y':100,'button':'left','clickCount':1})
        rows=[];deadline=time.monotonic()+22
        while time.monotonic()<deadline:
            time.sleep(.5);value=receiver.observe();rows.append(value)
            assert value and not value['error'],value
            if (value['decoded']>=150 and value['received']==value['echoed']==8 and value['audioPackets']>100 and
                    (value['width'],value['height'])==(1280,720)):break
        state['receiver']=rows;state['sender']=sender.verify()
        final=rows[-1]
        assert final['role']=='receiver' and (final['width'],final['height'])==(1280,720),final
        assert final['videoCodec'].lower()=='video/h264' and final['decoded']>=150,final
        assert final['audioCodec'].lower()=='audio/opus' and final['audioRms']>.001,final
        assert final['received']==final['echoed']==8 and final['connection']==final['remoteConnection']=='connected',final
        state['fixtures']={name:hashlib.sha256((args.fixtures/name).read_bytes()).hexdigest()
            for name in ('remote-rtc-seat.html','test-720p30.mp4')}
        state['outcome']='host-remote-rtc-verified'
    except BaseException as error:
        state.update(outcome='failed',error=str(error))
        for name,peer in (('sender_at_failure',sender),('receiver_at_failure',receiver)):
            try:state[name]=peer.observe()
            except Exception as observation:state[name]={'observation_error':str(observation)}
        raise
    finally:
        try:receiver.close()
        finally:
            try:sender.close()
            finally:
                server.shutdown();server.server_close();thread.join(timeout=3)
                state['restored']=all(peer.process is None or peer.process.poll() is not None for peer in (receiver,sender)) and not thread.is_alive()
                (args.output/'receipt.json').write_text(json.dumps(state,indent=2)+'\n')
    print(json.dumps({'outcome':state['outcome'],'restored':state['restored']}))


if __name__=='__main__':main()
