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
"""Physical native Views controls; no DOM editing or writes to the live DB."""
import re
import shlex
import time

def validate_theme_borders(image,width,height,toolbar,rotation,dark):
    from miniapp_rotation_trial import scanout_point
    assert rotation in (0,90,180,270)
    assert image.size==((height,width) if rotation in (90,270) else (width,height))
    assert toolbar==(80 if width<height else 44) and height>toolbar+64
    address_width=width-8 if width<height else width-5*min(80,max(1,width//12))-8
    address_height=32 if width<height else 36
    panel_top=toolbar+32
    # Straight border sections avoid rounded-corner coverage, text and focus rings.
    samples={'address_top':(4+address_width//2,4),
             'address_bottom':(4+address_width//2,4+address_height-1),
             'panel_top':(width//2,panel_top),
             'panel_bottom':(width//2,height-1),
             'panel_left':(0,(panel_top+height)//2),
             'panel_right':(width-1,(panel_top+height)//2)}
    expected={name:((60,64,67) if name.startswith('address_') else (41,42,45))
              if dark else (218,220,224) for name in samples}
    observed={name:image.getpixel(scanout_point(x,y,width,height,rotation)) for name,(x,y) in samples.items()}
    errors={name:value for name,value in observed.items() if max(abs(a-b) for a,b in zip(value,expected[name]))>2}
    assert not errors,'Stale theme border: expected '+str(expected)+', observed '+str(errors)
    background=(41,42,45) if dark else (241,243,244)
    corners={name:image.getpixel(scanout_point(x,y,width,height,rotation)) for name,(x,y) in {
        'top_left':(0,panel_top),'top_right':(width-1,panel_top),
        'bottom_left':(0,height-1),'bottom_right':(width-1,height-1)}.items()}
    assert all(max(abs(a-b) for a,b in zip(value,background))<=2 for value in corners.values()), \
        'Webpage pixels leak through theme corners: '+str(corners)
    return {'theme':'dark' if dark else 'light','expected':expected,'samples':observed,'corner_background':corners}

def validate_panel_header_seam(image,width,height,toolbar,rotation):
    from miniapp_rotation_trial import COLORS,scanout_point
    assert image.size==((height,width) if rotation in (90,270) else (width,height))
    assert width>24 and height>toolbar+33 and rotation in (0,90,180,270)
    leaks=[]
    for y in range(toolbar+31,toolbar+34):
        for x in range(12,width-12):
            if image.getpixel(scanout_point(x,y,width,height,rotation)) in (COLORS['tl'],COLORS['tr']):
                leaks.append((x,y))
    assert not leaks,'Webpage pixels leak through the internal panel header seam: '+str(leaks[:4])
    return {'sampled_pixels':3*(width-24),'page_marker_pixels':0}


def panel_bounds(width,height,toolbar,tabs=False):
    assert width>0 and height>toolbar and toolbar in (0,80 if width<height else 44)
    portrait=width<height
    panel_width=width if portrait else width//2 if tabs else width*2//3
    return (width-panel_width,toolbar,panel_width,
            height-toolbar-(height//5 if portrait else 0))


def chrome_points(width,height,toolbar):
    assert width>0 and height>toolbar and toolbar==(80 if width<height else 44)
    portrait=width<height
    columns,rows=(2,3) if portrait else (3,2)
    button_width=min(80,max(1,width//12))
    left,top,menu_width,menu_height=panel_bounds(width,height,toolbar)
    left+=1;top+=1;menu_width-=2;menu_height-=2
    cell_height=(menu_height-20)//rows
    return {
        'buttons':[(width*(index+.5)/5,59) if portrait else
                   (width-(5-index-.5)*button_width,22) for index in range(5)],
        'menu':[(left+(index%columns+.5)*menu_width/columns,
                 top+(index//columns+.5)*cell_height) for index in range(6)],
        'rows':[(width/2,toolbar+32+8+24+index*56) for index in range(7)],
        # Card inset8 + horizontal padding12 + half the upstream26px track.
        # Toggle labels are separate Views, not buttons spanning the whole row.
        'toggles':[(width-33,toolbar+32+8+24+index*56) for index in range(7)],
        'back':(20,toolbar+16),
        'tab_rows':[((0 if portrait else width-width//2)+22,toolbar+8+28+index*64) for index in range(8)],
    }


def run_landscape_chrome_checks(read_page,inject,capture,shell,work,current,evidence,output):
    """Physical short-screen lists, including an off-screen Settings child."""
    w,h,toolbar=current['width'],current['height'],current['toolbar']
    assert w>h and toolbar==44
    points=chrome_points(w,h,toolbar);q=shlex.quote
    def tap(point):inject('tap',point)
    def text():return shell('cat '+q(work+'/chromium.log'))
    def wait(predicate,label):
        deadline=time.monotonic()+10
        while time.monotonic()<deadline:
            value=predicate()
            if value:return value
            time.sleep(.1)
        raise AssertionError(label)
    def panel(number,action):
        before=len(text());action()
        wait(lambda:re.search(r'Pen panel='+str(number)+r' epoch=',text()[before:]),'Landscape panel missing: '+str(number))
    def query(sql):
        rows=shell('sqlite3 -readonly '+q(work+'/chromium/browser.sqlite3')+' '+q(sql)+'; echo QUERY_STATUS:$?').splitlines()
        assert rows and rows[-1]=='QUERY_STATUS:0',rows
        return rows[:-1]
    def close():tap(points['buttons'][4])
    def menu():panel(2,lambda:tap(points['buttons'][4]))
    def settings():menu();panel(3,lambda:tap(points['menu'][5]))
    def row(index):return points['rows'][index]
    def screenshot(name,theme=None):
        from PIL import Image
        name=current['mode']+'-landscape-'+name;capture(name)
        image=Image.open(output/(name+'.png')).convert('RGB')
        evidence.setdefault('panel_seams',{})[name]=validate_panel_header_seam(image,w,h,toolbar,current['rotation'])
        if theme is not None:
            evidence.setdefault('theme_borders',{})[name]=validate_theme_borders(image,w,h,toolbar,current['rotation'],theme=='dark')
    def preference(key,value,action):
        before=len(text());action()
        wait(lambda:'key='+key in text()[before:],'Landscape preference missing: '+key)
        table,profile=('meta','') if key=='ui_theme' else ('profile_settings','profile_id=1 AND ')
        wait(lambda:query('SELECT value FROM '+table+' WHERE '+profile+"key='"+key+"'")==[value],
             'Landscape preference not persisted: '+key)
    for index,number in ((1,12),(2,13),(3,10),(4,7),(5,3)):
        menu();panel(number,lambda:tap(points['menu'][index]));screenshot('panel-'+str(number));close()
    settings();panel(4,lambda:tap(row(0)));panel(17,lambda:tap(row(0)))
    preference('ui_theme','dark',lambda:tap(row(1)))
    tap(points['back']);screenshot('appearance-dark','dark')
    panel(17,lambda:tap(row(0)));preference('ui_theme','light',lambda:tap(row(0)))
    tap(points['back']);screenshot('appearance-light','light');close()
    # Six Settings rows exceed this viewport. Reach the real bottom with touch,
    # then activate row five; no DB writes, scroll offsets or DOM setters.
    language=[]
    for locale,index in (('en-US',1),('zh-CN',0)):
        settings()
        for _ in range(3):inject('drag',(w*.8,h-24),(w*.8,toolbar+52))
        maximum=max(0,6*56+8-(h-toolbar-32-2))
        point=(w/2,row(4)[1]-maximum)
        assert toolbar+32<point[1]<h
        panel(9,lambda:tap(point))
        preference('language',locale,lambda:tap(row(index)))
        wait(lambda:read_page().get('language')==locale,'Landscape webpage language did not follow '+locale)
        close();settings();panel(4,lambda:tap(row(0)));screenshot('appearance-'+locale);close()
        language.append(locale)
    assert query("SELECT value FROM meta WHERE key='ui_theme'")==['light']
    evidence['landscape_chrome_ui']={'menu_grid':[3,2],'panels':[12,13,10,7,3],
        'themes':['dark','light'],'languages':language,'scrolled_settings_child':True,'physical_controls':True}


def run_rotated_chrome_checks(read_page,inject,capture,shell,work,current,evidence,output):
    w,h,toolbar=current['width'],current['height'],current['toolbar']
    assert w<h,'This check targets the two portrait layouts, not another SKU'
    points=chrome_points(w,h,toolbar);q=shlex.quote
    def tap(point):inject('tap',point)
    def capture_panel(name,theme=None):
        from PIL import Image
        capture(name)
        image=Image.open(output/(name+'.png')).convert('RGB')
        evidence.setdefault('panel_seams',{})[name]=validate_panel_header_seam(image,w,h,toolbar,current['rotation'])
        if theme is not None:
            evidence.setdefault('theme_borders',{})[name]=validate_theme_borders(image,w,h,toolbar,current['rotation'],theme=='dark')
    def text():return shell('cat '+q(work+'/chromium.log'))
    def wait(predicate,label):
        deadline=time.monotonic()+10;last=None
        while time.monotonic()<deadline:
            last=predicate()
            if last:return last
            time.sleep(.1)
        raise AssertionError(label+': '+str(last))
    def panel(number,action):
        before=len(text());action()
        wait(lambda:re.search(r'Pen panel='+str(number)+r' epoch=',text()[before:]),'Native panel did not open: '+str(number))
    def tabs():
        before=len(text());tap(points['buttons'][2])
        row=wait(lambda:(matches:=re.findall(r'Pen tabs positioned count=(\d+) active=(\d+) requested=(\d+) actual=(\d+) max=(\d+)',text()[before:])) and matches[-1], 'No native tab positioning')
        count,active,requested,actual,maximum=map(int,row)
        assert maximum==requested==actual==0,'Eight 64px rows should fit the portrait viewport'
        return count,active
    def close():tap(points['buttons'][4])
    def settings():
        panel(2,lambda:tap(points['buttons'][4]))
        panel(3,lambda:tap(points['menu'][5]))
    def appearance():
        settings();panel(4,lambda:tap(points['rows'][0]))
    def preference(key,value,action):
        before=len(text());action()
        wait(lambda:('key='+key) in text()[before:],'No native preference completion: '+key)
        sql=("SELECT value FROM meta WHERE key='ui_theme'" if key=='ui_theme' else
             "SELECT value FROM profile_settings WHERE profile_id=1 AND key='language'")
        wait(lambda:query(sql)==[value],'Native preference not saved: '+key+'='+value)
    def query(sql):
        raw=shell('sqlite3 -readonly '+q(work+'/chromium/browser.sqlite3')+' '+q(sql)+'; echo QUERY_STATUS:$?').splitlines()
        assert raw and raw[-1]=='QUERY_STATUS:0',raw
        return raw[:-1]
    def tab_ids():
        return [int(row) for row in query('SELECT logical_id FROM tabs WHERE profile_id=1 ORDER BY position')]
    def wait_tabs(count):return wait(lambda:(ids:=tab_ids()) and len(ids)==count and ids,'Tab session did not persist')
    # Keep one active WebContents while populating logical tabs through the UI.
    ids=tab_ids();assert 1<=len(ids)<=8
    while len(ids)<8:
        before=len(ids);tabs();tap(points['buttons'][3]);ids=wait_tabs(before+1)
        wait(lambda:read_page().get('result'),'New local tab not loaded')
    count,last=tabs();assert count==8
    tap(points['buttons'][3]);nine=wait_tabs(9)
    assert tabs()==(9,nine[-1]),'Ninth tab was not created/selected'
    tap((w-32,toolbar+8+28+8*64));ids=wait_tabs(8)
    evidence.setdefault('unlimited_tabs',[]).append({'mode':current['mode'],'ninth_created_and_closed':True})
    capture(current['mode']+'-tabs-eight')
    # All eight rows fit: first, middle and last must each target the right ID.
    tap(points['tab_rows'][0]);assert tabs()==(8,ids[0]);tap(points['buttons'][2])
    tabs();tap(points['tab_rows'][3]);assert tabs()==(8,ids[3]);tap(points['buttons'][2])
    tabs();tap(points['tab_rows'][7]);assert tabs()==(8,ids[7])
    # Close inactive then active rows; the title area must not swallow the X.
    tap((w-32,points['tab_rows'][0][1]));ids=wait_tabs(7)
    tap(points['buttons'][2]);assert tabs()==(7,last)
    tap((w-32,points['tab_rows'][6][1]));ids=wait_tabs(6)
    tap(points['buttons'][2]);assert tabs()==(6,ids[-1])
    tap(points['buttons'][3]);wait_tabs(7)
    tabs();tap(points['buttons'][3]);ids=wait_tabs(8)
    # Tabs -> overflow -> Tabs replaces the same panel, never stacks two panels.
    tabs();panel(2,lambda:tap(points['buttons'][4]));capture(current['mode']+'-menu-from-tabs')
    assert tabs()[0]==8;capture(current['mode']+'-tabs-from-menu')
    tap(points['buttons'][2])
    before_state=read_page()['result'];before=before_state['clicks']
    panel(2,lambda:tap(points['buttons'][4]))
    tap((44,toolbar+38))  # Left of the 2/3 panel, over the webpage TL target.
    capture(current['mode']+'-dismiss-first')
    first=read_page()['result']
    evidence['dismiss_observations']={'before':before_state,'first':first}
    assert first['clicks']==before,'Outside-menu dismissal leaked a webpage click'
    assert (first['touches'],first['cancels'],first['last'])==(before_state['touches'],before_state['cancels'],before_state['last']),'Dismissal leaked raw webpage touch events'
    tap((44,toolbar+38))
    def after_dismiss():
        value=read_page()['result'];evidence['dismiss_observations']['second']=value
        return value if value['clicks']==before+['tl'] else None
    try:wait(after_dismiss,'Dismiss shield remained after close')
    finally:capture(current['mode']+'-dismiss-second')
    # Readonly lists, confirmation/cancel, fixed back and different menu cells.
    for index,number in ((1,12),(2,13),(3,10),(4,7),(5,3)):
        panel(2,lambda:tap(points['buttons'][4]));panel(number,lambda:tap(points['menu'][index]))
        capture_panel(current['mode']+'-panel-'+str(number))
        if number==7:
            panel(15,lambda:tap(points['rows'][1]))
            panel(7,lambda:tap(points['rows'][2]))  # Cancel destructive clear.
        close()
    appearance();panel(17,lambda:tap(points['rows'][0]))
    preference('ui_theme','dark',lambda:tap(points['rows'][1]))
    tap(points['back']);capture_panel(current['mode']+'-appearance-dark','dark')
    panel(17,lambda:tap(points['rows'][0]))
    preference('ui_theme','light',lambda:tap(points['rows'][0]))
    tap(points['back']);capture_panel(current['mode']+'-appearance-light','light');close()
    settings();panel(9,lambda:tap(points['rows'][4]))
    preference('language','en-US',lambda:tap(points['rows'][1]))
    wait(lambda:read_page().get('language')=='en-US','English did not reach the active page')
    close();panel(2,lambda:tap(points['buttons'][4]));capture(current['mode']+'-menu-english');close()
    appearance();capture_panel(current['mode']+'-appearance-english');close()
    settings();panel(9,lambda:tap(points['rows'][4]))
    preference('language','zh-CN',lambda:tap(points['rows'][0]))
    wait(lambda:read_page().get('language')=='zh-CN','Chinese did not return to the active page')
    close()
    rows=query("SELECT key,value FROM meta WHERE key IN ('ui_theme','toolbar_auto_hide') ORDER BY key")
    assert rows==['toolbar_auto_hide|0','ui_theme|light'],rows
    assert query("SELECT value FROM profile_settings WHERE profile_id=1 AND key='language'")==['zh-CN']
    assert len(tab_ids())==8
    evidence['chrome_ui']={'tabs':8,'first_middle_last':True,'inactive_active_close':True,
        'ninth_created_and_closed':True,'menu_grid':[2,3],'panel_menu_items':[1,2,3,4,5],
        'menu_tabs_exclusive':True,'outside_dismiss_consumed':True,'privacy_cancelled':True,
        'themes':['dark','light'],'languages':['en-US','zh-CN'],'physical_controls':True}
