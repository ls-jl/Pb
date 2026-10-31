"""Natural keyboard ownership at Home; no private IME calls or forced gates."""
import json
import re
import shlex
import time

from native_ime_controls_checks import has_keyboard_hide_evidence


def arm_home_keyboard(shell,inject,work,session,evidence):
    q=shlex.quote
    before=shell('cat '+q(work+'/chromium.log')).count('Pen keyboard request id=')
    inject('tap 257 510')  # Last, closed-ShadowRoot field in the control matrix.
    deadline=time.monotonic()+10
    while time.monotonic()<deadline:
        raw=shell('cat '+q(work+'/keyboard/requests/current.json')+' 2>/dev/null || true').strip()
        request=json.loads(raw) if raw else None
        if request and request.get('session')==session:
            assert request['kind']=='web_input' and request['text']=='shadowq'
            log=shell('grep -F '+q(request['id'])+' /userdata/applog/YD_PEN_APP.log | tail -n 24')
            if (shell('cat '+q(work+'/input-enabled')).strip()=='0' and
                has_keyboard_hide_evidence(log,request['id'],'global')):
                assert shell('cat '+q(work+'/chromium.log')).count('Pen keyboard request id=')==before+1
                row={key:request[key] for key in ('id','session','kind')}
                row['real_keyboard_page_hide']=True
                evidence.setdefault('ime_home',[]).append(row)
                return row
        time.sleep(.1)
    raise AssertionError('No request-specific system keyboard ownership before Home')


def check_home_keyboard(shell,work,pending):
    q=shlex.quote
    log=shell('cat '+q(work+'/chromium.log'))
    rows=re.findall('Pen keyboard completion id='+re.escape(pending['id'])+r' status=(\w+) reason=(\w+)',log)
    assert len(rows)==1 and rows[0][0] in ('cancelled','superseded'),'Home did not terminate its pending keyboard once'
    assert shell('test ! -e '+q(work+'/keyboard/requests/current.json')+' && echo clear').strip()=='clear'
    pending['terminal']=rows[0]
    pending['request_cleared']=True
