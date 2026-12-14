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
"""Trusted short swipes in a real dense page, never CDP synthetic input."""
import math
import time
import threading
from native_latency_checks import distribution


def physical_scroll_geometry(size):
    assert len(size)==2 and all(type(v) is int for v in size),'Invalid measured content geometry'
    profiles={
        (960,222):dict(panel=(960,266),toolbar=44,points=((480,205),(480,90))),
        (936,236):dict(panel=(936,280),toolbar=44,points=((468,219),(468,90))),
        (568,1130):dict(panel=(568,1210),toolbar=80,points=((284,900),(284,500))),
    }
    assert tuple(size) in profiles,'Physical scroll requires a measured native SKU geometry'
    return profiles[tuple(size)]


def prepare_physical_scroll(inject,shell,work,current):
    """Hold the viewport through the real native setting, never a live DB write."""
    import re
    import shlex
    from native_rotated_chrome_checks import chrome_points
    width,height,toolbar=(current[key] for key in ('width','height','toolbar'))
    geometry=physical_scroll_geometry((width,height-toolbar))
    assert geometry['panel']==(width,height) and geometry['toolbar']==toolbar and current['mode']=='native'
    q=shlex.quote
    def log():return shell('cat '+q(work+'/chromium.log'))
    def preference():
        output=shell('sqlite3 -readonly '+q(work+'/chromium/browser.sqlite3')+
            ' '+q("SELECT value FROM meta WHERE key='toolbar_auto_hide'")+'; echo QUERY_STATUS:$?').splitlines()
        assert output and output[-1]=='QUERY_STATUS:0','Native preference read failed'
        assert output[:-1] in ([],['0'],['1']),'Invalid native toolbar preference'
        return output[:-1]
    def wait(predicate,message):
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            if predicate():return
            time.sleep(.1)
        raise AssertionError(message)
    before=preference()
    if before==['0']:
        return dict(changed=False,value='0',via='existing-native-preference',geometry=geometry)
    points=chrome_points(width,height,toolbar)
    for panel,point in ((2,points['buttons'][4]),(3,points['menu'][5]),(4,points['rows'][0])):
        offset=len(log());inject('tap',point)
        wait(lambda:re.search(r'Pen panel='+str(panel)+r' epoch=',log()[offset:]),'Physical-scroll setup panel missing: '+str(panel))
    offset=len(log());inject('tap',points['toggles'][1])
    wait(lambda:'key=toolbar_auto_hide' in log()[offset:],'Native toolbar toggle did not complete')
    wait(lambda:preference()==['0'],'Native toolbar preference was not saved')
    inject('tap',points['buttons'][4])
    return dict(changed=True,value='0',via='native-appearance-toggle',geometry=geometry)


def summarize_scroll(value,gestures,size):
    assert value and value['version']==1 and value['overflow']==value['invalid']==value['active']==0
    assert value['lateStarts']==0,'A gesture arrived after the measured window'
    assert value['starts']==gestures>=6 and value['ends']+value['cancels']==gestures
    assert value['maxTouches']==1 and value['automaticScrollCalls']==0
    assert (value['width'],value['height'])==tuple(size)
    assert value['maxY']-value['minY']>=100,'No actual native page scrolling'
    rows=value['rows'];assert rows and len(rows)<=2048
    contacts=set();counts={kind:0 for kind in ('touchstart','touchmove','touchend','touchcancel','scroll')}
    previous=0
    for row in rows:
        assert row['type'] in ('touchstart','touchmove','touchend','touchcancel','scroll')
        assert (row['width'],row['height'])==tuple(size),'Toolbar changed the timed viewport'
        assert all(type(row[k]) in (int,float) and math.isfinite(row[k]) for k in ('timestamp','received','scrollY'))
        assert row['timestamp']>0 and row['received']>=row['timestamp']-1
        assert row['received']>=previous;previous=row['received']
        counts[row['type']]+=1
        if row['type']!='scroll':
            assert type(row['id']) is int
            assert all(type(row[k]) in (int,float) and math.isfinite(row[k]) for k in ('x','y'))
            if row['type']=='touchstart':
                assert not contacts,'Unexpected extra contact'
                contacts.add(row['id'])
            else:
                assert row['id'] in contacts,'Missing DOWN or duplicate terminal'
                if row['type'] in ('touchend','touchcancel'):contacts.remove(row['id'])
    assert not contacts and counts['touchstart']==gestures
    assert counts['touchend']==value['ends'] and counts['touchcancel']==value['cancels']
    assert any(row['type']=='scroll' for row in rows)
    return {'gestures':gestures,'ends':value['ends'],'cancels':value['cancels'],
        'scroll_range_px':value['maxY']-value['minY'],
        'counts':counts,
        'dispatch':{kind:distribution([max(0,row['received']-row['timestamp']) for row in rows if row['type']==kind]) if counts[kind] else None
            for kind in ('touchstart','touchmove','scroll')},
        'limits':['Touch cancellation can transfer scrolling to the browser; it is not by itself raw contact loss.',
            'DOM timestamps/RAF are not hardware input-to-KMS or photodiode latency.']}


class PhysicalScroll:
    def __init__(self,inject,client,size):
        self.geometry=physical_scroll_geometry(size)
        self.inject=inject;self.client=client;self.size=size;self.gestures=0
        self.started=None;self.last_probe=None
        self.worker=None;self.stop=threading.Event();self.error=None;self.injections=[]

    def start(self):
        assert self.started is None
        self.started=time.monotonic()

    def step(self,elapsed_ms):
        assert self.started is not None
        assert type(elapsed_ms) in (int,float) and math.isfinite(elapsed_ms) and elapsed_ms>=0
        if self.worker is not None:return False
        if elapsed_ms>=1000 or time.monotonic()-self.started>=4.0:
            raise AssertionError('Active window observed too late for the fixed gesture train')
        self.worker=threading.Thread(target=self._run,name='pen-fixed-swipes')
        self.worker.start();return True

    def _run(self):
        try:
            for index in range(12):
                due=self.started+3.5+index*.6
                if self.stop.wait(max(0,due-time.monotonic())):return
                began=time.monotonic()
                if began-due>.15:raise AssertionError('Fixed gesture dispatch missed its cadence')
                points=self.geometry['points']
                if (index//4)%2:points=tuple(reversed(points))
                native=self.inject('short-swipe',*points)
                self.injections.append({'index':index,'scheduled':due,'began':began,'ended':time.monotonic(),
                    **({'native':native} if native is not None else {})})
                self.gestures+=1
        except Exception as error:
            self.error=error;self.stop.set()

    def close(self):
        self.stop.set()
        if self.worker:
            self.worker.join(timeout=3)
            if self.worker.is_alive():raise RuntimeError('Owned gesture command did not finish')

    def finish(self):
        if self.worker:self.worker.join(timeout=3)
        def read():
            return self.client.call('Runtime.evaluate',{'expression':'window.trustedScrollProbe()',
                'returnByValue':True})['result'].get('value')
        limit=time.monotonic()+5;stable=0;old=None;value=None
        while time.monotonic()<limit:
            value=read();self.last_probe=value;assert value,'No trusted-scroll probe'
            stable=stable+1 if value['scrollY']==old and not value['active'] else 0
            if stable>=3:break
            old=value['scrollY'];time.sleep(.15)
        assert stable>=3,'Native inertia did not settle before pixel inspection'
        if self.error:raise self.error
        assert self.worker and not self.worker.is_alive() and self.gestures==12,'Fixed gesture train was incomplete'
        result=summarize_scroll(value,self.gestures,self.size)
        assert value['photoSamples'],'No post-inertia pixel oracle'
        return {'result':result,'probe':value,'pixel_oracle':'post-inertial-settle',
            'geometry':self.geometry,
            'fixed_train':{'gestures':12,'period_ms':600,'swipe_ms':180,'host_injections':self.injections,
                'limits':['Gesture sequence/cadence is independent of the observation loop.',
                    'Host scheduled times are not hardware evdev timestamps.']}}
