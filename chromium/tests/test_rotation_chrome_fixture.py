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
"""The real setup helper only seeds Home/UI preference in fresh owned data."""
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile

project=Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory() as temporary:
    root=Path(temporary);helper=root/'fixture';data=root/'profile'
    libraries=subprocess.check_output(['pkg-config','--cflags','--libs','sqlite3','glib-2.0'],text=True).split()
    subprocess.run(['c++','-std=c++17','-O1','-Wall','-Wextra','-Werror','-fsanitize=address,undefined',
        '-fno-pie','-no-pie','-I'+str(project/'chromium/embedder'),
        str(project/'chromium/tests/rotation_chrome_fixture.cc'),str(project/'chromium/embedder/pen_browser_store.cc'),
        *libraries,'-o',str(helper)],check=True)
    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1')
    url='http://192.168.100.110:49153/rotation-seat.html?gpu=1'
    subprocess.run([str(helper),str(data),url],env=env,check=True,timeout=5)
    with sqlite3.connect(data/'browser.sqlite3') as database:
        assert database.execute('SELECT count(*) FROM tabs').fetchone()==(0,),'Setup must not create the tabs being tested'
        assert database.execute("SELECT value FROM profile_settings WHERE key='home_url'").fetchone()==(url,)
        assert database.execute("SELECT value FROM meta WHERE key='toolbar_auto_hide'").fetchone()==('0',)
    def contents():return {path.name:hashlib.sha256(path.read_bytes()).hexdigest() for path in data.iterdir() if path.is_file()}
    before=contents()
    refused=subprocess.run([str(helper),str(data),url],env=env,capture_output=True,timeout=5)
    assert refused.returncode==3 and contents()==before,'Existing data was modified'
    refused=subprocess.run([str(helper),str(root/'bad'),'https://example.test/not-a-fixture'],env=env,capture_output=True,timeout=5)
    assert refused.returncode==2 and not (root/'bad').exists()
    departure=root/'departure'
    subprocess.run([str(helper),str(departure),url,'departure'],env=env,check=True,timeout=5)
    with sqlite3.connect(departure/'browser.sqlite3') as database:
        assert database.execute('SELECT count(*) FROM tabs').fetchone()==(0,)
        assert database.execute("SELECT value FROM profile_settings WHERE key='home_url'").fetchone()==('http://192.168.100.110:49153/dialog-seat.html?leave=1',)
        assert database.execute("SELECT value FROM meta WHERE key='toolbar_auto_hide'").fetchone()==('0',)
    before={path.name:hashlib.sha256(path.read_bytes()).hexdigest() for path in departure.iterdir() if path.is_file()}
    refused=subprocess.run([str(helper),str(departure),url,'departure'],env=env,capture_output=True,timeout=5)
    assert refused.returncode==3 and before=={path.name:hashlib.sha256(path.read_bytes()).hexdigest() for path in departure.iterdir() if path.is_file()}
    refused=subprocess.run([str(helper),str(root/'bad-mode'),url,'unknown'],env=env,capture_output=True,timeout=5)
    assert refused.returncode==2 and not (root/'bad-mode').exists()
    ordinary=root/'ordinary'
    subprocess.run([str(helper),str(ordinary),'--ordinary-ui'],env=env,check=True,timeout=5)
    with sqlite3.connect(ordinary/'browser.sqlite3') as database:
        assert database.execute('SELECT count(*) FROM tabs').fetchone()==(0,)
        assert database.execute("SELECT value FROM profile_settings WHERE key='home_url'").fetchone()==('about:blank',)
        assert database.execute("SELECT value FROM meta WHERE key='toolbar_auto_hide'").fetchone()==('0',)
    before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in ordinary.iterdir() if p.is_file()}
    refused=subprocess.run([str(helper),str(ordinary),'--ordinary-ui'],env=env,capture_output=True,timeout=5)
    assert refused.returncode==3 and before=={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in ordinary.iterdir() if p.is_file()}
    lifecycle=root/'lifecycle'
    subprocess.run([str(helper),str(lifecycle),'--lifecycle'],env=env,check=True,timeout=5)
    with sqlite3.connect(lifecycle/'browser.sqlite3') as database:
        assert database.execute('SELECT count(*) FROM tabs').fetchone()==(8,)
        assert database.execute('SELECT logical_id FROM tabs WHERE active=1').fetchall()==[(4,)]
        assert database.execute('SELECT count(*) FROM tab_navigation').fetchone()==(32,)
        assert database.execute('SELECT id,name FROM profiles ORDER BY id').fetchall()==[(1,'DEFAULT'),(2,'Lifecycle spare')]
        assert database.execute('SELECT url FROM bookmarks').fetchall()==[('https://lifecycle.invalid/bookmark',)]
        assert database.execute('SELECT url FROM visits').fetchall()==[('https://lifecycle.invalid/history',)]
        assert database.execute("SELECT value FROM profile_settings WHERE key='home_url'").fetchone()==('about:blank',)
    before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in lifecycle.iterdir() if p.is_file()}
    refused=subprocess.run([str(helper),str(lifecycle),'--lifecycle'],env=env,capture_output=True,timeout=5)
    assert refused.returncode==3 and before=={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in lifecycle.iterdir() if p.is_file()}
    shaders=root/'shader-cache'
    result=subprocess.run([str(helper),str(shaders),url,'shader-cache'],env=env,check=True,text=True,capture_output=True,timeout=5)
    assert result.stdout=='SHADER_CACHE_FIXTURE_READY\n'
    with sqlite3.connect(shaders/'browser.sqlite3') as database:
        assert database.execute('SELECT id,name FROM profiles ORDER BY id').fetchall()==[(1,'DEFAULT'),(2,'CACHE SECOND')]
        assert database.execute('SELECT count(*) FROM tabs').fetchone()==(0,)
        assert database.execute("SELECT value FROM profile_settings WHERE key='home_url' ORDER BY profile_id").fetchall()==[(url,),(url,)]
    before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in shaders.iterdir() if p.is_file()}
    result=subprocess.run([str(helper),str(shaders),url,'shader-cache'],env=env,capture_output=True,timeout=5)
    assert result.returncode==3 and before=={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in shaders.iterdir() if p.is_file()}
    capture_url='http://127.0.0.1:49153/capture-ordinary.html?session='+'a'*32
    frame_url='http://127.0.0.1:49153/capture-frame.html?session='+'a'*32+'&ordinary=1'
    long_url='http://127.0.0.1:49153/ime-controls.html?long=1&ordinary=1&session='+'a'*32
    long_directory=root/'ime-long'
    done=subprocess.run([str(helper),str(long_directory),long_url,'ime-long'],env=env,check=True,text=True,capture_output=True,timeout=5)
    assert done.stdout=='IME_LONG_FIXTURE_READY\n'
    with sqlite3.connect(long_directory/'browser.sqlite3') as database:
        assert database.execute("SELECT value FROM profile_settings WHERE key='home_url'").fetchone()==(long_url,)
        assert database.execute('SELECT count(*) FROM tabs').fetchone()==(0,)
    for index,wrong in enumerate((long_url.replace('127.0.0.1','localhost'),long_url+'&extra=1',long_url+'\n',long_url[:-1]+'g')):
        refused=subprocess.run([str(helper),str(root/('bad-ime-long-'+str(index))),wrong,'ime-long'],env=env,capture_output=True,timeout=5)
        assert refused.returncode==2 and not (root/('bad-ime-long-'+str(index))).exists()
    assert subprocess.run([str(helper),str(long_directory),long_url,'ime-long'],env=env,capture_output=True,timeout=5).returncode==3
    send_url='http://127.0.0.1:49153/remote-rtc-seat.html?role=sender&producer=pen&source=capture&session='+'a'*32
    software_directory=root/'capture-send-software'
    software_url=send_url+'&encoder=software'
    software=subprocess.run([str(helper),str(software_directory),software_url,'capture-send-software'],env=env,check=True,text=True,capture_output=True,timeout=5)
    assert json.loads(software.stdout.splitlines()[1])['panel']==[960,266]
    for index,url in enumerate((send_url,send_url+'&encoder=native',software_url+'&gpu_loss=1')):
        refused=root/('bad-software-'+str(index))
        assert subprocess.run([str(helper),str(refused),url,'capture-send-software'],env=env,capture_output=True,timeout=5).returncode==2
        assert not refused.exists()
    for mode,panel,toolbar in (('capture',(960,266),44),('capture-portrait',(266,960),80),('capture-frame',(960,266),44),('capture-frame-portrait',(266,960),80),('capture-send',(960,266),44),('capture-send-y07',(568,1210),80),('capture-send-y07-rotated',(1210,568),44),('capture-send-y07-gpu-loss',(568,1210),80),('capture-send-y07-gpu-loss-rotated',(1210,568),44),('capture-send-y07-gpu-soak',(568,1210),80),('capture-frame-y07',(568,1210),80),('capture-frame-y07-rotated',(1210,568),44)):
        directory=root/mode
        selected_url=send_url if mode.startswith('capture-send') else frame_url if mode.startswith('capture-frame') else capture_url
        if mode.startswith('capture-send-y07-gpu-loss'):selected_url+='&gpu_loss=1'
        if mode=='capture-send-y07-gpu-soak':selected_url+='&gpu_loss=1&soak=900'
        done=subprocess.run([str(helper),str(directory),selected_url,mode],env=env,check=True,text=True,capture_output=True,timeout=5)
        lines=done.stdout.splitlines();assert lines[0]=='CAPTURE_UI_FIXTURE_READY'
        geometry=json.loads(lines[1]);assert geometry['panel']==list(panel) and geometry['toolbar']==toolbar
        for key in ('allow','deny'):
            x,y,w,h=geometry[key];assert 0<=x<x+w<=panel[0] and 0<=y<y+h<=panel[1]
        with sqlite3.connect(directory/'browser.sqlite3') as database:
            assert database.execute('SELECT count(*) FROM tabs').fetchone()==(0,)
            assert database.execute("SELECT value FROM profile_settings WHERE key='home_url'").fetchone()==(selected_url,)
        refused=subprocess.run([str(helper),str(directory),selected_url,mode],env=env,capture_output=True,timeout=5)
        assert refused.returncode==3
    for index,wrong in enumerate((frame_url.replace('127.0.0.1','localhost'),frame_url.replace('49153','49154'),
            frame_url.replace('a'*32,'a'*31),frame_url.replace('a'*32,'A'*32),frame_url.replace('&ordinary=1',''),
            frame_url+'&extra=1',frame_url.replace('capture-frame.html','capture-ordinary.html'),frame_url+'\n')):
        for mode in ('capture-frame','capture-frame-y07','capture-frame-y07-rotated'):
            directory=root/('bad-'+mode+'-'+str(index))
            refused=subprocess.run([str(helper),str(directory),wrong,mode],env=env,capture_output=True,timeout=5)
            assert refused.returncode==2 and not directory.exists()
    for index,wrong in enumerate((send_url.replace('127.0.0.1','localhost'),send_url.replace('source=capture','source=synthetic'),
            send_url.replace('a'*32,'a'*31),send_url+'&extra=1')):
        for mode in ('capture-send','capture-send-y07','capture-send-y07-rotated','capture-send-y07-gpu-loss','capture-send-y07-gpu-loss-rotated'):
            directory=root/('bad-'+mode+'-'+str(index))
            selected_url=wrong+('&gpu_loss=1' if mode.startswith('capture-send-y07-gpu-loss') else '')
            refused=subprocess.run([str(helper),str(directory),selected_url,mode],env=env,capture_output=True,timeout=5)
            assert refused.returncode==2 and not directory.exists()
    for mode,url in (('capture-send-y07',send_url+'&gpu_loss=1'),
            ('capture-send-y07-gpu-loss',send_url),('capture-send-y07-gpu-loss',send_url+'&gpu_loss=0'),
            ('capture-send-y07-gpu-soak',send_url+'&gpu_loss=1&soak=600'),('capture-send-y07-gpu-soak',send_url+'&gpu_loss=1')):
        directory=root/('fault-url-'+mode+str(len(url)))
        assert subprocess.run([str(helper),str(directory),url,mode],env=env,capture_output=True,timeout=5).returncode==2
        assert not directory.exists()
print('Chrome fixture ASan/UBSan: empty UI, explicit offline eight-tab lifecycle, navigation and existing-data refusal passed')
