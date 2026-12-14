# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Decode the fixed browser observation and join it to live actors/JSAPI logs."""
import hashlib
import re
import shlex
import struct

WIRE=struct.Struct('<4sHHIIIIQIIQ32sQQ')
NAMES=('busy','gpu','gpu-mali','cpu-off','cpu-fallback','cpu-unavailable','renderer-unknown')


def decode_renderer(raw):
    assert len(raw)==96 and WIRE.size==96,'Wrong renderer evidence size'
    magic,version,size,kind,flags,generation,browser,birth,parent,epoch,parent_birth,session,sequence,stamp=WIRE.unpack(raw)
    assert magic==b'PNRS' and version==1 and size==96 and flags&~4095==0
    assert flags&256 and generation>0 and 1<browser<=2147483647 and 1<parent<=2147483647
    assert browser!=parent and birth and parent_birth and epoch and sequence and stamp
    assert re.fullmatch(b'[0-9a-f]{32}',session)
    assert not (flags&128 and not flags&64) and not (flags&64 and not flags&32)
    assert not (flags&16 and not flags&8)
    assert not (flags&3072 and not flags&1) and flags&3072!=3072
    if flags&1:expected=4 if flags&1024 else 5 if flags&2048 else 3
    elif flags&512 or not flags&2:expected=0
    elif not flags&4 or not flags&16:expected=4
    elif not flags&32:expected=0
    elif flags&128:expected=1
    elif flags&64:expected=2
    else:expected=6
    assert kind==expected and 0<=kind<len(NAMES),'Contradictory renderer evidence'
    return dict(status=NAMES[kind],flags=flags,generation=generation,browser_pid=browser,
        browser_birth=str(birth),supervisor_pid=parent,supervisor_birth=str(parent_birth),
        presentation_epoch=epoch,session=session.decode('ascii'),sequence=str(sequence),observed_us=str(stamp))


def validate_renderer_source(record,session,owner,scope,expected_profile):
    assert record['session']==session
    assert str(record['supervisor_pid'])==owner['pid'] and record['supervisor_birth']==owner['starttime']
    browsers=[row for row in scope['processes'] if row['role']=='browser']
    assert len(browsers)==1 and (record['browser_pid'],record['browser_birth'])==(browsers[0]['pid'],browsers[0]['birth'])
    if expected_profile=='gpu':assert record['status'] in ('gpu','gpu-mali') and record['flags']&512==0
    else:assert record['status']==expected_profile


def validate_renderer(record,session,owner,scope,expected_profile,log):
    validate_renderer_source(record,session,owner,scope,expected_profile)
    rows=list(re.finditer(r'\bbrowser renderer observed session=([0-9a-f]{32}) status=([a-z-]+) generation=([0-9]+) epoch=([0-9]+) sequence=([0-9]+)(?=\s|$)',log))
    expected=(session,record['status'],str(record['generation']),str(record['presentation_epoch']),record['sequence'])
    matched=[row for row in rows if row.groups()==expected]
    assert matched,'No matching actual MiniApp getBrowserStatus observation'
    return dict(**record,miniapp_jsapi_observed=True,miniapp_event=matched[-1].group(0),
        limits='Last GPU-manager observation and presented UI; not continuous GPU health, WebGL, pixels or performance')


def observe_renderer(shell,work,session,owner,scope,expected_profile):
    """Read real session evidence on firmware without binary exec-out or CDP."""
    q=shlex.quote
    assert shell('cat '+q(work+'/browser-session'))==session,'Renderer session changed'
    path=work+'/browser-renderer'
    assert shell('stat -c %a:%u:%s '+q(path))=='600:0:96','Unsafe renderer observation file'
    text=shell('od -An -tx1 -v '+q(path))
    assert len(text)<1024 and re.fullmatch('[0-9a-fA-F\\s]*',text),'Malformed renderer observation bytes'
    raw=bytes.fromhex(text);record=decode_renderer(raw)
    validate_renderer_source(record,session,owner,scope,record['status'])
    if record['status']=='busy':return None
    validate_renderer_source(record,session,owner,scope,expected_profile)
    event=('browser renderer observed session='+session+' status='+record['status']+
        ' generation='+str(record['generation'])+' epoch='+str(record['presentation_epoch'])+
        ' sequence='+record['sequence'])
    log=shell('tail -c 1048576 /userdata/applog/YD_PEN_APP.log | grep -F '+
        q('browser renderer observed session='+session+' ')+' || true')
    source='current'
    if not re.search(re.escape(event)+r'(?=\s|$)',log):
        # Firmware rotates independently of the browser's status sequence.
        # Read only one bounded predecessor; still require the exact live wire.
        previous='/userdata/applog/YD_PEN_APP.log.0'
        log=shell('if test -e '+q(previous)+' || test -L '+q(previous)+'; then\n'
            'test -f '+q(previous)+' && test ! -L '+q(previous)+' || exit 74\n'
            'text=$(tail -c 1048576 '+q(previous)+') || exit 75\n'
            'printf "%s\\n" "$text" | grep -F '+q('browser renderer observed session='+session+' ')+'\n'
            'status=$?\ncase "$status" in 0|1) :;; *) exit 76;; esac\nfi')
        if not re.search(re.escape(event)+r'(?=\s|$)',log):return None
        source='previous'
    assert shell('cat '+q(work+'/browser-session'))==session,'Renderer session changed'
    return dict(validate_renderer(record,session,owner,scope,expected_profile,log),
        wire_sha256=hashlib.sha256(raw).hexdigest(),wire_hex=raw.hex(),miniapp_log_source=source)


def renderer_summary(record):
    """Keep the historical receipt columns, derived from native flags, not logs."""
    flags=record['flags']
    return (record['status'],str(int(bool(flags&2))),str(int(bool(flags&4))),
        'enabled' if flags&16 else 'disabled_software' if flags&8 else 'pending',
        str(int(bool(flags&64))))
