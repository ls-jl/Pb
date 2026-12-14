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
"""Immediate trusted fixture writes followed by Home; no site-data injection."""
import time
from urllib.parse import parse_qsl,urlencode,urlparse,urlunparse
from miniapp_rotation_trial import raw_point

def storage_write(endpoint,round_number,url,inject,evidence,verify_only=False):
    from cdp_client import Client,get_json
    def read():
        page=next(item for item in get_json(endpoint+'/json/list') if item['type']=='page')
        client=Client(page['webSocketDebuggerUrl'])
        try:return client.call('Runtime.evaluate',{'expression':'window.dataProbe?.()','returnByValue':True})['result'].get('value')
        finally:client.close()
    def wait(predicate):
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            value=read()
            if value and value['ready'] and predicate(value):return value
            time.sleep(.05)
        raise AssertionError('Storage fixture did not settle')
    initial=wait(lambda _:True)
    if round_number:
        previous='write'+chr(ord('a')+round_number-1)
        evidence.setdefault('storage_reentry',[]).append({'round':round_number,'cookie':initial['cookie'],
            'local_storage':initial['storage'],'indexeddb':initial['db'],'expected':previous})
        assert (initial['cookie'],initial['storage'],initial['db'])==(previous,previous,previous),'Recent site data lost after Home'
    else:
        assert (initial['cookie'],initial['storage'],initial['db'])==(None,None,None),'Trial requires empty owned site data'
    if verify_only:
        evidence['storage_final_read_only']=True
        return None
    marker='write'+chr(ord('a')+round_number)
    parsed=urlparse(url);query=dict(parse_qsl(parsed.query));query['marker']=marker
    destination=urlunparse(parsed._replace(query=urlencode(query)))
    if initial['url']!=destination:
        page=next(item for item in get_json(endpoint+'/json/list') if item['type']=='page')
        client=Client(page['webSocketDebuggerUrl'])
        try:client.call('Page.navigate',{'url':destination})
        finally:client.close()
        wait(lambda value:value['url']==destination)
    x,y=raw_point(200,150,960,266,270,(113,378,0,960))
    began=time.monotonic();inject(f'tap {x} {y}')
    value=wait(lambda value:value['db']==marker)
    assert value['trusted'] and value['clicks']==1 and not value['error'],value
    assert (value['cookie'],value['storage'],value['db'])==(marker,marker,marker),value
    evidence.setdefault('storage_writes',[]).append({'round':round_number,'marker':marker,'trusted':True,
        'idb_transaction_completed':True,'write_ack_seconds':round(time.monotonic()-began,3)})
    return began
