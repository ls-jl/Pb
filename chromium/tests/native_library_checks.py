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
"""Views library/Tab actions and diagnostic navigation with read-only SQL."""
import json
import re
import shlex
import time
from miniapp_rotation_trial import raw_point


def verify_return(log, panel):
    returns = re.findall(r'Pen panel return panel='+str(panel)+r' requested=(\d+) actual=(\d+)',log)
    rows = re.findall(r'Pen list panel='+str(panel)+r' page=(\d+) scroll=(\d+) rows=(\d+)',log)
    assert returns and rows, 'Missing native Views geometry evidence'
    requested, actual = map(int,returns[-1])
    page, rebuilt, count = map(int,rows[-1])
    assert requested > 100 and actual == requested, 'Parent was not actually scrolled/restored'
    assert rebuilt == requested, 'Asynchronous list rebuild discarded the restored parent offset'
    return {'requested':requested,'restored':actual,'after_async_rebuild':rebuilt,'page':page,'rows':count}


def run_library_checks(endpoint, round_number, url, shell, inject, work, evidence, capture, file_url):
    from cdp_client import Client, get_json
    q = shlex.quote
    checks = evidence.setdefault('library_checks',[])
    def wait(predicate,label,seconds=12):
        deadline=time.monotonic()+seconds
        while time.monotonic()<deadline:
            try:
                result=predicate()
                if result:return result
            except (OSError,RuntimeError,StopIteration):pass
            time.sleep(.1)
        raise AssertionError(label)
    def query(sql):
        rows=shell('sqlite3 -readonly '+q(work+'/chromium/browser.sqlite3')+' '+q(sql)+'; echo DB_STATUS:$?').strip().splitlines()
        assert rows and rows[-1]=='DB_STATUS:0','Read-only library SQL failed'
        return rows[:-1]
    def count(table):return int(query('SELECT count(*) FROM '+table+' WHERE profile_id=1;')[0])
    def tabs():return query('SELECT logical_id,hex(url),hex(title),active FROM tabs WHERE profile_id=1 ORDER BY position;')
    def read():
        target=next(item for item in get_json(endpoint+'/json/list') if item['type']=='page')
        client=Client(target['webSocketDebuggerUrl'])
        try:return client.call('Runtime.evaluate',{'expression':'window.libraryProbe?.()','returnByValue':True})['result'].get('value')
        finally:client.close()
    def page(name):return wait(lambda:(value:=read()) and value['ready'] and value['page']==name and value,'Local library page not ready: '+name)
    def tap(x,y):
        x,y=raw_point(x,y,960,266,270,(113,378,0,960));inject(f'tap {x} {y}')
    def scroll(bottom, times=3):
        a,b=((800,220),(800,90)) if bottom else ((800,90),(800,220))
        x1,y1=raw_point(*a,960,266,270,(113,378,0,960))
        x2,y2=raw_point(*b,960,266,270,(113,378,0,960))
        for _ in range(times):inject(f'drag {x1} {y1} {x2} {y2} 12 350')
    def navigate(name):
        target=next(item for item in get_json(endpoint+'/json/list') if item['type']=='page')
        client=Client(target['webSocketDebuggerUrl'])
        try:client.call('Page.navigate',{'url':url+'?page='+name})
        finally:client.close()
        page(name)
    def open_list(bookmarks=False):tap(920,22);tap(853 if bookmarks else 640,93);time.sleep(.3)
    def bookmark():tap(920,22);tap(427,93);tap(920,22)
    def one_contents():
        assert len([item for item in get_json(endpoint+'/json/list') if item['type']=='page'])==1,'Logical tabs retained hidden WebContents'
    page('home')
    if round_number == 0:
        # Observe the real title timer and visit callback across a non-history
        # navigation. CDP changes only this fresh diagnostic page's title.
        home=url+'?page=home'
        match="url=CAST(X'"+home.encode().hex()+"' AS TEXT)"
        assert file_url.startswith('file:///userdisk/pen-native-session-') and file_url.endswith('/history-file.html')
        for label,destination in (('blank','about:blank'),('file',file_url)):
            original=wait(lambda:(rows:=query('SELECT id,hex(title) FROM visits WHERE profile_id=1 AND '+match+' ORDER BY id DESC LIMIT 1'))
                          and rows[-1].split('|')[-1]==b'Library HOME'.hex().upper() and rows[-1],
                          'Initial HTTP history title did not persist')
            visit_id,old_title=original.split('|');assert visit_id.isdecimal()
            initial_visits=count('visits')
            target=next(item for item in get_json(endpoint+'/json/list') if item['type']=='page')
            client=Client(target['webSocketDebuggerUrl'])
            sentinel='Owned '+label+' title must not replace HTTP history'
            try:
                client.call('Page.navigate',{'url':destination})
                wait(lambda:client.call('Runtime.evaluate',{'expression':'location.href==='+json.dumps(destination)+' && document.readyState==="complete"',
                                                           'returnByValue':True})['result'].get('value') is True,
                     'Diagnostic non-history page did not commit: '+label)
                client.call('Runtime.evaluate',{'expression':'document.title='+json.dumps(sentinel)})
                wait(lambda:any('|'+destination.encode().hex().upper()+'|'+sentinel.encode().hex().upper()+'|' in row for row in tabs()),
                     'Non-history title timer did not actually save the active tab: '+label)
                observed=query('SELECT hex(title) FROM visits WHERE id='+visit_id)
                check={'kind':label,'visit_id':int(visit_id),'original_title_hex':old_title,
                    'observed_title_hex':observed,'non_history_tab_title_persisted':True,
                    'visit_count_before':initial_visits,'visit_count_after':count('visits')}
                evidence.setdefault('history_navigation_targets',[]).append(check)
                assert observed==[old_title], 'Non-HTTP title overwrote a previous HTTP visit: '+str(check)
                assert count('visits')==initial_visits,'Non-HTTP navigation added browser history'
                check['verified']=True
                client.call('Page.navigate',{'url':home})
            finally:client.close()
            page('home')
        for name in ('aaaaaa','bbbbbb','cccccc','dddddd','eeeeee','ffffff','gggggg'):
            navigate(name);bookmark()
        wait(lambda:count('bookmarks')==7 and count('visits')>=8,'Native bookmark/history writes not saved')
        before=count('visits')
        open_list();scroll(True,2);capture('history-scrolled')
        tap(936,140);tap(480,220)  # Delete candidate, then Cancel.
        time.sleep(.5);capture('history-returned')
        restored=verify_return(shell('cat '+q(work+'/chromium.log')),12)
        assert count('visits')==before,'Cancelled deletion changed history'
        checks.append({'history_cancel_unchanged':True,'return_geometry':restored})
        def page_offset(panel):
            rows=re.findall(r'Pen list panel='+str(panel)+r' page=(\d+) scroll=(\d+) rows=(\d+)',shell('cat '+q(work+'/chromium.log')))
            return tuple(map(int,rows[-1])) if rows else None
        scroll(True);tap(480,234)
        wait(lambda:(value:=page_offset(12)) and value[0]==7 and value[1]==0,'History next page did not reset its scroll')
        # The new navigation cases add visits: page two can now have multiple
        # rows, so its Previous footer is not necessarily visible at offset 0.
        scroll(True,2)
        tap(480,164)
        wait(lambda:(value:=page_offset(12)) and value[0]==0 and value[1]==0,'History previous page did not reset its scroll')
        checks.append({'history_next_previous':True,'page_turn_resets_scroll':True})
        scroll(True,2)
        tap(936,140);tap(480,164)
        wait(lambda:count('visits')==before-1,'Confirmed history deletion did not remove one owned item')
        tap(920,22)
        open_list(True);scroll(True);capture('bookmarks-seven-end');tap(480,234);time.sleep(.4)
        log=shell('cat '+q(work+'/chromium.log'))
        rows=re.findall(r'Pen list panel=13 page=(\d+) scroll=(\d+) rows=(\d+)',log)
        assert rows and int(rows[-1][0])==0,'Exactly seven bookmarks incorrectly enabled an empty next page'
        checks.append({'seven_bookmarks_no_phantom_next':True})
        scroll(False);tap(480,108);page('gggggg')
        open_list(True);tap(936,108);tap(480,220)
        assert count('bookmarks')==7,'Cancelled bookmark deletion changed data'
        tap(936,108);tap(480,164)
        wait(lambda:count('bookmarks')==6,'Confirmed bookmark deletion failed')
        tap(920,22);bookmark();wait(lambda:count('bookmarks')==7,'Bookmark add toggle failed')
        bookmark();wait(lambda:count('bookmarks')==6,'Bookmark remove toggle failed')
        before=count('visits')
        tap(920,22);tap(640,195);scroll(True,1);tap(480,234);tap(480,220)
        assert count('visits')==before,'Cancelled clear-history changed data'
        tap(480,234);tap(480,164)
        wait(lambda:count('visits')==0,'Native clear-history confirmation failed')
        assert count('bookmarks')==6,'Clear history changed bookmarks'
        tap(920,22)
        checks.append({'history_and_bookmark_delete':True,'native_bookmark_open_and_toggle':True,
                       'clear_history_confirmed_and_cancelled':True,'bookmarks_retained':6})
        for expected in range(2,13):
            tap(760,22);tap(840,22);page('home')
            wait(lambda:len(tabs())==expected,'New logical tab not saved')
        time.sleep(.4)
        tap(760,22)
        assert len(tabs())==12,'More than eight logical tabs did not persist'
        one_contents();capture('tabs-twelve')
        tap(760,22)
        evidence['library_session_expected']=tabs()
        checks.append({'twelve_tabs':True,'beyond_eight_created':True,'one_webcontents':True})
    else:
        assert tabs()==evidence['library_session_expected'],'Home re-entry changed restored tab metadata'
        tap(760,22);scroll(False)
        before=read();active=[row for row in tabs() if row.endswith('|1')][0].split('|')[0]
        tap(936,80)
        wait(lambda:len(tabs())==11,'Inactive tab close failed')
        assert [row for row in tabs() if row.endswith('|1')][0].split('|')[0]==active,'Closing inactive tab changed active tab'
        assert read()['loadedAt']==before['loadedAt'],'Closing inactive tab replaced the active WebContents'
        scroll(True)
        for size in range(11,0,-1):
            offset=max(0,size*64+8-222)
            y=44+8+(size-1)*64-offset+28
            previous=[row.split('|')[0] for row in tabs()]
            tap(936,y)
            wait(lambda:len(tabs())==max(1,size-1),'Active tab close did not clamp its session')
            if size==1:
                wait(lambda:tabs()[0].split('|')[0] not in previous,'Last-tab close did not create a new logical home tab')
        page('home');one_contents();tap(760,22)
        checks.append({'twelve_tabs_restored':True,'inactive_close_preserved_page':True,
                       'active_neighbor_close':True,'last_close_created_home':True,'one_webcontents':True})
