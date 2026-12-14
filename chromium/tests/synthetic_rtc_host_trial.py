#!/usr/bin/env python3
# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Host-only synthetic fixture integration, never Pen native-encoder acceptance."""
import argparse
import json
import hashlib
from pathlib import Path
import time
from native_remote_rtc import RTCSignaling,HostRTCSender,HostRTCReceiver
from native_media_checks import start_fixture_server


def pair_ready(sender,receiver):
    # Independent getStats snapshots can lag by one sampling interval. Wait for
    # both floors; do not infer a sender count from the receiver or lower either.
    return (sender.get('encoded',0)>=120 and sender.get('trusted') is True and
        sender.get('captureSource') is False and receiver.get('captureSource') is False and
        sender.get('connection')==receiver.get('connection')==receiver.get('remoteConnection')=='connected' and
        receiver.get('decoded',0)>=120 and receiver.get('markerUnique',0)>=8 and receiver.get('echoed')==8)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--chrome',type=Path,required=True)
    parser.add_argument('--fixtures',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();args.output.mkdir(parents=True,exist_ok=False)
    result={'scope':'host-only synthetic RTP fixture, not dictionary-pen hardware','restored':False}
    def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
    inputs={Path(__file__).with_name(name):digest(Path(__file__).with_name(name)) for name in
        ('synthetic_rtc_host_trial.py','native_remote_rtc.py','native_media_checks.py','cdp_client.py')}
    fixtures={args.fixtures/name:digest(args.fixtures/name) for name in ('remote-rtc-seat.html','test-720p30.mp4')}
    result['source_inputs']={path.name:value for path,value in inputs.items()}
    result['fixture_inputs']={path.name:value for path,value in fixtures.items()}
    signaling=RTCSignaling();server,thread=start_fixture_server(args.fixtures,'http://127.0.0.1:0/',
        ('remote-rtc-seat.html','test-720p30.mp4'),signaling)
    url='http://127.0.0.1:'+str(server.server_port)
    sender=HostRTCSender(url,signaling,args.output,args.chrome)
    (args.output/'receiver').mkdir();receiver=HostRTCReceiver(url,signaling,args.output/'receiver',args.chrome)
    try:
        sender.start();receiver.start();session=receiver.prepare()
        sender.client.call('Page.navigate',{'url':url+'/remote-rtc-seat.html?role=sender&producer=pen&session='+session})
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            state=sender.observe()
            if state and state.get('ready'):break
            time.sleep(.1)
        else:raise AssertionError('Synthetic host sender not ready')
        for kind in ('mousePressed','mouseReleased'):
            sender.client.call('Input.dispatchMouseEvent',{'type':kind,'x':180,'y':100,'button':'left','clickCount':1})
        deadline=time.monotonic()+25
        while time.monotonic()<deadline:
            time.sleep(.5);state=receiver.observe();source=sender.observe()
            assert state and not state['error'],state
            assert source and not source['error'] and not source['finished'],source
            if pair_ready(source,state):break
        result['receiver']=receiver.verify();result['sender']=sender.observe()
        assert result['sender']['encoded']>=120 and result['sender']['trusted']
        result['outcome']='verified-host-synthetic-fixture'
    except BaseException as error:
        result.update(outcome='failed',error=str(error))
        for name,peer in (('sender_at_failure',sender),('receiver_at_failure',receiver)):
            try:result[name]=peer.observe()
            except Exception as observation:result[name]={'observation_error':str(observation)}
        raise
    finally:
        try:sender.close()
        finally:
            try:receiver.close()
            finally:
                server.shutdown();server.server_close();thread.join(timeout=3)
                result['restored']=not thread.is_alive() and all(p.process is None or p.process.poll() is not None for p in (sender,receiver))
                result['inputs_unchanged']=all(digest(path)==value for path,value in {**inputs,**fixtures}.items())
                (args.output/'receipt.json').write_text(json.dumps(result,indent=2)+'\n')
                assert result['inputs_unchanged'],'Host fixture inputs changed during the trial'
    print(json.dumps({'outcome':result['outcome'],'restored':result['restored']}))


if __name__=='__main__':main()
