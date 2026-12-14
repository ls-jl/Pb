# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Native menu reversal, interrupted snap and stopped-image verification."""
import math
import re
import shlex
from native_rotated_chrome_checks import panel_bounds


def interrupted_begins(log):
    rows=[]
    for page,offset,visible,model,interrupted in re.findall(
            r'Pen overflow begin page=(\d+) offset=(\S+) visible_x=(-?\d+) model_x=(-?\d+) interrupted=([01])',log):
        row=dict(page=int(page),offset=float(offset),visible_x=int(visible),model_x=int(model),interrupted=bool(int(interrupted)))
        assert math.isfinite(row['offset']) and row['page'] in (0,1)
        assert row['visible_x']==row['model_x'],'Menu model jumped away from the actually laid-out position'
        rows.append(row)
    assert any(r['interrupted'] and abs(r['offset'])>=8 for r in rows),'No actual partial-snap interruption observed'
    return rows


def logical_menu(image,width,height,toolbar,rotation):
    from PIL import Image
    if rotation:
        image=image.transpose({90:Image.Transpose.ROTATE_90,180:Image.Transpose.ROTATE_180,
                               270:Image.Transpose.ROTATE_270}[rotation])
    assert image.size==(width,height)
    # Include the page-indicator dots: content can look like page zero while
    # an unterminated drag still leaves the model targeting page one.
    left,top,panel_width,panel_height=panel_bounds(width,height,toolbar)
    return image.crop((left+12,top+12,left+panel_width-12,top+panel_height-2))


def run_overflow_checks(read_page,inject,capture,shell,work,current,directory,evidence):
    width,height,toolbar=current['width'],current['height'],current['toolbar']
    button=(width*4.5/5,59) if width<height else (width-min(80,max(1,width//12))/2,22)
    _,top,menu_width,menu_height=panel_bounds(width,height,toolbar)
    y=top+menu_height/2
    # Stay inside the framework's edges in every relative orientation. Edge
    # gestures legitimately belong to system UI, not this paging test.
    start=(width-menu_width*.55,y);end=(width-menu_width*.95,y)
    before=read_page()['result'];q=shlex.quote
    inject('tap',button)
    first=current['mode']+'-overflow-before';capture(first)
    old=shell('cat '+q(work+'/chromium.log'))
    for _ in range(3):inject('swipe-reverse',start,end)
    after_log=shell('cat '+q(work+'/chromium.log'))[len(old):]
    evidence['overflow_motion_log']=[line for line in after_log.splitlines() if 'Pen overflow begin ' in line]
    try:rows=interrupted_begins(after_log)
    except AssertionError:
        try:
            capture(current['mode']+'-overflow-failed')
        except Exception as error:evidence['overflow_failure_capture_error']=str(error)
        raise
    assert len(rows)==6,'Three reverse bursts must deliver all six native gesture beginnings'
    assert not re.search(r'Pen panel=\d+ epoch=',after_log),'Menu drag activated a cell instead of paging'
    last=current['mode']+'-overflow-after';capture(last)
    from PIL import Image,ImageChops
    images=[logical_menu(Image.open(directory/(name+'.png')).convert('RGB'),width,height,toolbar,current['rotation'])
            for name in (first,last)]
    extrema=ImageChops.difference(*images).getextrema();error=max(maximum for _,maximum in extrema)
    assert error<=8,'Reversed gestures did not restore the settled first menu page'
    after=read_page()['result']
    assert all(before[k]==after[k] for k in ('clicks','touches','cancels','last')),'Menu gestures leaked to the webpage'
    evidence['overflow_motion']={'begins':rows,'native_burst_gap_ms':5,'swipe_ms':60,'bursts':3,'stopped_pixel_error':error,
        'menu_width':menu_width,'grid':[2,3] if width<height else [3,2],
        'page_input_unchanged':True,'verified':True}
    inject('tap',button)
