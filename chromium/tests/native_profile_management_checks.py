# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Measured Y07 Profile management using physical keys, not mailbox text writes."""
import json
import re
import shlex
import time

from native_profile_geometry import ProfileGeometry
from native_y07_chinese_keyboard import same_keys,validate_reference
from native_y07_keyboard_layout import literal_q_candidate_matches

NAMES=('qa','qw','qe','qr','qt','qy','qu')
KEYS={letter:((index+.5)*568/10,778) for index,letter in enumerate('qwertyuiop')}
KEYS['a']=(55,870)
TWENTY='q'*20
PROFILES_PANEL,MANAGE_PANEL,EDIT_PANEL=11,12,17


def profile_key_points(initial,text):
    assert isinstance(initial,str) and len(initial)<=20 and initial.isascii()
    assert isinstance(text,str) and len(text)<=21 and all(character in KEYS for character in text)
    points=[(530,962)]*len(initial)
    # Commit the public IME word with Space before owned Done. This does not
    # pretend that an uncommitted composition is readable through getValue().
    if len(text)>2:
        assert set(text)=={'q'},'Long input requires the measured literal-q candidate'
        for character in text:points.extend((KEYS[character],(280,1050)))
    else:
        points.extend(KEYS[character] for character in text)
        if text:points.append((280,1050))
    return points+[(426,24)]


def valid_committed_units(text,units):
    # Some measured public keyboards consume Space only as word commit;
    # others also insert that separator. The database name must match exactly
    # after production normalization in either case.
    expected={len(text)} if not text or len(text)>2 else {len(text),len(text)+1}
    return type(units) is int and units in expected


def profile_rows(work,shell):
    query='SELECT id,hex(name),is_default FROM profiles ORDER BY id;'
    raw=shell('sqlite3 -readonly '+shlex.quote(work+'/chromium/browser.sqlite3')+' '+
        shlex.quote(query)+'; echo PROFILE_STATUS:$?').strip().splitlines()
    assert raw and raw[-1]=='PROFILE_STATUS:0','Read-only Profile management query failed'
    rows=[]
    for line in raw[:-1]:
        identifier,name,default=line.split('|')
        assert identifier.isdecimal() and default in ('0','1')
        rows.append(dict(id=int(identifier),name=bytes.fromhex(name).decode('utf-8'),is_default=default=='1'))
    return rows


def expected_rows(direct_word=False):
    if direct_word:return [dict(id=1,name='DEFAULT',is_default=True),dict(id=2,name='qa',is_default=False)]
    return [dict(id=1,name=TWENTY,is_default=True),
        *(dict(id=index+2,name=name,is_default=False) for index,name in enumerate(NAMES))]


def run_management_checks(round_number,shell,work,session,tap,system_tap,capture,capture_upper,
                          output,reference,evidence,direct_word=False,system_confirm=False):
    assert not system_confirm or direct_word
    geometry=ProfileGeometry(568,1210,180,(0,568,0,1210))
    q=shlex.quote;validate_reference(reference)
    record=evidence.setdefault('profile_management',dict(physical_input=True,owned_done=True,
        natural_terminal_accepted=False,mailbox_text_written=False,events=[]))
    if direct_word:record['direct_word_diagnostic']=True
    if system_confirm:record['owned_done']=False
    def wait(check,label):
        end=time.monotonic()+15
        while time.monotonic()<end:
            value=check()
            if value:return value
            time.sleep(.1)
        raise AssertionError(label)
    def rows():return profile_rows(work,shell)
    def menu():tap(*geometry.button(4))
    def profiles():
        menu();tap(*geometry.menu(3))
        wait(lambda:panel(PROFILES_PANEL),'Profiles panel did not open')
    def panel(number):
        events=re.findall(r'Pen panel=(\d+) epoch=',shell('cat '+q(work+'/chromium.log')))
        return bool(events) and int(events[-1])==number
    def current():
        value=shell('cat '+q(work+'/keyboard/requests/current.json')+' 2>/dev/null || true').strip()
        return json.loads(value) if value else None
    def edit(kind,initial,text,label,commit_word=True):
        request=wait(lambda:(value:=current()) and value.get('session')==session and value.get('kind')==kind and value,
            'No current native Profile editor request')
        assert request['text']==initial and request['inputType']=='ZhCNPreferred'
        assert request['selectionStart']==request['selectionEnd']==len(initial),'Unknown initial cursor; do not guess selection'
        wait(lambda:'keyboard textarea panel observed id='+request['id'] in shell(
            'grep -F '+q(request['id'])+' /userdata/applog/YD_PEN_APP.log | tail -n 40'),
            'Profile editor did not show its own textarea keyboard')
        capture_upper(label+'-keyboard.png')
        assert same_keys(output/(label+'-keyboard.png'),reference/'owned-keyboard.png'),'Unknown English key layout'
        def key(point):
            active=current()
            assert active and active.get('id')==request['id'] and active.get('session')==session
            assert shell('cat '+q(work+'/input-enabled')).strip()=='0','System keyboard must own input'
            system_tap(*point)
            time.sleep(.08)
        literal_units=0
        assert commit_word or (direct_word and kind=='new_profile' and not initial and text=='qa')
        points=profile_key_points(initial,text) if commit_word else [KEYS['q'],KEYS['a'],(494,1050) if system_confirm else (426,24)]
        for point in points:
            key(point)
            if len(text)>2 and point==KEYS['q'] and literal_units==0:
                from PIL import Image
                capture_upper(label+'-literal-candidate.png')
                with Image.open(output/(label+'-literal-candidate.png')) as image:
                    assert literal_q_candidate_matches(image.convert('RGB')),'Unverified literal-q candidate'
            if len(text)>2 and point==(280,1050):
                literal_units+=1
                def committed():
                    values=re.findall(r'Pen keyboard verified id='+re.escape(request['id'])+
                        r' sequence=\d+ terminal=0 units=(\d+)',shell('cat '+q(work+'/chromium.log')))
                    return bool(values) and int(values[-1])==literal_units
                wait(committed,'Literal character did not reach its exact native text length')
        system_presses=0
        if system_confirm:
            system_presses=1
            # The first system action may select the pending word. Only send a
            # second action while the same request and real keyboard own input.
            end=time.monotonic()+1
            terminal_seen=False
            while time.monotonic()<end:
                if 'Pen keyboard completion id='+request['id']+' status=' in shell('cat '+q(work+'/chromium.log')):
                    terminal_seen=True;break
                time.sleep(.1)
            if not terminal_seen and current() is not None:
                capture_upper(label+'-second-keyboard.png')
                assert same_keys(output/(label+'-second-keyboard.png'),reference/'owned-keyboard.png'), \
                    'System Confirm no longer has the measured keyboard; do not send a second key'
                key((494,1050));system_presses=2
        wait(lambda:'Pen keyboard completion id='+request['id']+' status=confirmed' in
            shell('cat '+q(work+'/chromium.log')),'Physical name did not confirm through native editing')
        wait(lambda:shell('cat '+q(work+'/input-enabled')).strip()=='1','Profile editor did not return foreground')
        time.sleep(.4)
        assert current() is None,'Profile editor left a live or reopened keyboard request'
        log=shell('cat '+q(work+'/chromium.log'))
        terminal='Pen keyboard completion id='+request['id']+' status=confirmed'
        assert log.count(terminal)==1,'Duplicate native editor terminal'
        verified=re.findall(r'Pen keyboard verified id='+re.escape(request['id'])+
            r' sequence=\d+ terminal=1 units=(\d+)',log)
        committed_units=int(verified[-1]) if verified else None
        assert valid_committed_units(text,committed_units),'Final native value has the wrong committed text length'
        assert commit_word or committed_units==2,'Direct-word diagnostic inserted unexpected text'
        bridge=shell('grep -F '+q(request['id'])+' /userdata/applog/YD_PEN_APP.log | tail -n 80')
        assert 'keyboard global request id='+request['id'] not in bridge,'Two keyboard backends opened'
        record['events'].append(dict(kind=kind,request_id=request['id'],input_units=committed_units,
            trimmed_name_units=len(text),word_committed_before_done=bool(text) and commit_word,
            separator_in_value=bool(text) and committed_units==len(text)+1,
            real_keys=True,owned_done=not system_confirm,system_confirm_presses=system_presses,terminal_once=True))
    def capacity():
        assert rows()==expected_rows()
        profiles()
        capture('profiles-management-capacity-'+str(round_number))
        log=shell('cat '+q(work+'/chromium.log'));opens=log.count('Pen keyboard request id=')
        tap(*geometry.row(9,11))  # Eight persistent users, Guest, disabled New, Manage.
        time.sleep(.5)
        assert current() is None and rows()==expected_rows()
        assert shell('cat '+q(work+'/chromium.log')).count('Pen keyboard request id=')==opens
        assert panel(PROFILES_PANEL),'Disabled New changed the native panel'
        menu()
        record.setdefault('capacity_checks',[]).append(dict(round=round_number,profiles=8,new_disabled=True))
    if direct_word:
        if not round_number:
            assert rows()==[dict(id=1,name='DEFAULT',is_default=True)]
            profiles();tap(*geometry.row(2,4))
            edit('new_profile','','qa','direct-word',commit_word=False)
            wait(lambda:rows()==expected_rows(True),'Direct word did not reach the exact native database name')
            if system_confirm:record['natural_terminal_accepted']=True
            capture('direct-word-created');menu();record['completed']=True
        else:
            assert rows()==expected_rows(True)
            profiles();capture('direct-word-reentry');menu();record['reentry_preserved']=True
        return
    if round_number:
        capacity();record['reentry_preserved']=True;return
    assert rows()==[dict(id=1,name='DEFAULT',is_default=True)],'Requires the fresh owned DEFAULT only'
    for index,name in enumerate(NAMES):
        profiles();tap(*geometry.row(index+2,index+4))
        edit('new_profile','',name,'profile-create-'+str(index))
        wait(lambda:len(rows())==index+2 and rows()[-1]['name']==name,'Native CreateProfile did not save the physical text')
        assert panel(PROFILES_PANEL),'Successful creation did not return to Profiles'
        menu()
    def rename(initial,text,label,valid):
        profiles();tap(*geometry.row(10,11));wait(lambda:panel(MANAGE_PANEL),'Manage active Profile did not open')
        tap(*geometry.row(0));edit('rename_profile',initial,text,label)
        if valid:
            wait(lambda:rows()[0]['name']==text,'Native RenameProfile did not persist')
            assert panel(MANAGE_PANEL),'Successful rename did not return to Manage'
        else:
            assert rows()[0]['name']==initial,'Rejected rename changed the database'
            assert panel(EDIT_PANEL),'Invalid name did not remain in the native editor'
            capture(label+'-invalid')
            tap(24,96);wait(lambda:panel(MANAGE_PANEL),'Invalid-name Back did not restore Manage')
        menu()
        record['events'][-1]['accepted']=valid
    rename('DEFAULT','qa','profile-rename-duplicate',False)
    rename('DEFAULT',TWENTY,'profile-rename-twenty',True)
    rename(TWENTY,TWENTY+'q','profile-rename-too-long',False)
    rename(TWENTY,'','profile-rename-empty',False)
    capacity();record['completed']=True


def audit_management(work,shell,direct_word=False):
    assert not shell('pidof pen_browser weston browser-supervisor || true').strip()
    assert profile_rows(work,shell)==expected_rows(direct_word)
    assert shell('stat -c %a '+shlex.quote(work+'/chromium/browser.sqlite3')).strip()=='600'
    return dict(profiles=2 if direct_word else 8,default_name_units=7 if direct_word else 20,
        names_preserved=True,database_mode='600',read_only_after_home=True)
