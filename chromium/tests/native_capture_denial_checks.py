"""Natural capture API activation; no fake devices or captured data retained."""
import shlex
import time


def validate_capture_denial(value):
    assert value.get('secure') is True,'Insecure-context refusal is not permission-policy evidence'
    rows=value.get('requests',[])
    assert [row['kind'] for row in rows]==['microphone','camera','screen'],rows
    for row in rows:
        assert all(row.get(key) is True for key in ('trusted','focused','activated','apiAvailable')),row
        assert row.get('outcome')=='denied' and row.get('error')=='NotAllowedError' and row.get('granted') is False,row


def run_capture_denial_checks(endpoint,shell,inject,work,evidence):
    from cdp_client import Client,get_json
    page=next(item for item in get_json(endpoint+'/json/list') if item['type']=='page')
    client=Client(page['webSocketDebuggerUrl'])
    result={'requests':[],'verified':False}
    evidence['capture_denial']=result
    def read():return client.call('Runtime.evaluate',{'expression':'window.captureProbe?.()','returnByValue':True})['result'].get('value')
    def wait(predicate,label):
        deadline=time.monotonic()+12
        while time.monotonic()<deadline:
            value=read()
            if value and predicate(value):return value
            time.sleep(.1)
        raise AssertionError(label)
    try:
        wait(lambda value:value['ready'],'Capture fixture not ready')
        for count in range(1,4):
            inject('tap 257 760')
            value=wait(lambda value:len(value['requests'])==count and value['requests'][-1]['outcome']!='pending','Capture request did not complete')
            result.update(value)
        validate_capture_denial(result)
        log=shell('cat '+shlex.quote(work+'/chromium.log'))
        result['native_refusals']=log.count('Pen local capture denied')
        assert result['native_refusals']==3,'No exact native refusal for each physical request'
        result['verified']=True
    finally:client.close()
