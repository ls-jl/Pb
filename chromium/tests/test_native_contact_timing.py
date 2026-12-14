# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual native contact reader: delayed admission is not a fabricated speedup."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from native_contact_timing import contact_timing,first_scroll_timing
import analyze_contact_trace as reader


def fixture(shift=0):
    lines=[];injections=[];dom=[];events=[]
    for i in range(2):
        down=1000000+i*100000;up=down+10000;wire=i+11
        injections.append(dict(index=i,native=dict(clock='CLOCK_MONOTONIC',guarded_swipe_status=0,
            window_ns=[(down-100)*1000,(up+100)*1000])))
        for kind,stamp,y in ((1,down,200),(3,up,250)):
            lines.append(f'Pen gesture decode type={kind} id={i+1} x=100.0 y={y}.0 source_ms={stamp//1000} source_us={stamp}')
            target=stamp+shift
            lines.append(f'Pen gesture delivery type={kind} id={wire} x=100.0 y={y}.0 wire_us={target} observed_us={target+1000}')
            dom.append(dict(type='touchstart' if kind==1 else 'touchend',id=wire,timestamp=target//1000-900))
        generated=(down+shift)//1000*1000000+5000000
        events.append(dict(type='FIRST_GESTURE_SCROLL_UPDATE',event_slice=i+1,display_id=str(i+100),
            generated_ns=generated,kms_ns=(down+40000)*1000))
    return '\n'.join(lines),injections,dom,1200000000,events


class ContactTimingTests(unittest.TestCase):
    def report(self,data):return contact_timing(*data[:4])

    def test_pending_admission_does_not_make_native_start_latency_disappear(self):
        original=fixture();delayed=fixture(20000)
        for data in (original,delayed):
            frozen=copy.deepcopy(data);result=first_scroll_timing(self.report(data),data[4])
            self.assertEqual(result['matched'],2);self.assertEqual(result['unassigned_events'],[])
            self.assertEqual(result['source_down_to_first_scroll_kms']['p95_ms'],40)
            self.assertEqual(data,frozen)
        self.assertEqual(first_scroll_timing(self.report(original),original[4])['matches'][0]['generated_to_kms_ms'],35)
        self.assertEqual(first_scroll_timing(self.report(delayed),delayed[4])['matches'][0]['generated_to_kms_ms'],15)
        self.assertEqual(self.report(delayed)['down_protocol_shift']['p95_ms'],20)
        self.assertEqual(self.report(delayed)['dom_epoch_spread_ms'],0)

    def test_contact_ids_and_source_windows_not_nearest_time(self):
        data=fixture(20000);report=self.report(data)
        result=first_scroll_timing(report,list(reversed(data[4])))
        self.assertEqual([r['contact'] for r in result['matches']],[1,0])
        for change in ('missing','crossed','wrong_id','geometry','observed','source_id'):
            text,windows,dom,stop,events=copy.deepcopy(data)
            if change=='missing':text=text.replace('Pen gesture decode type=3 id=1','missing type=3 id=1')
            if change=='crossed':text=text.replace('observed_us=1031000','observed_us=1110000')
            if change=='wrong_id':dom[0]['id']=99
            if change=='geometry':text=text.replace('id=11 x=100.0','id=11 x=101.0')
            if change=='observed':text=text.replace('observed_us=1021000','observed_us=0')
            if change=='source_id':text=text.replace('decode type=3 id=1','decode type=3 id=9')
            with self.subTest(change=change),self.assertRaises(AssertionError):self.report((text,windows,dom,stop,events))

    def test_bad_windows_clocks_bools_and_extra_dom_events_fail(self):
        for change in ('clock','overlap','index_bool','status_bool','dom_id_float','negative','outside','missing_dom','cancel','extra_dom','epoch'):
            text,windows,dom,stop,events=fixture()
            if change=='clock':windows[0]['native']['clock']='CLOCK_REALTIME'
            if change=='overlap':windows[1]['native']['window_ns'][0]=1000000000
            if change=='index_bool':windows[0]['index']=False
            if change=='status_bool':windows[0]['native']['guarded_swipe_status']=False
            if change=='dom_id_float':dom[0]['id']=float(dom[0]['id'])
            if change=='negative':windows[0]['native']['window_ns'][0]=-1
            if change=='outside':stop=1000000000
            if change=='missing_dom':dom.pop()
            if change=='cancel':dom[1]['type']='touchcancel'
            if change=='extra_dom':dom.append(dict(dom[-1]))
            if change=='epoch':dom[1]['timestamp']+=10
            with self.subTest(change=change),self.assertRaises(AssertionError):self.report((text,windows,dom,stop,events))

    def test_changed_endpoint_shift_stays_visible_not_repaired(self):
        data=list(fixture(20000));data[0]=data[0].replace('wire_us=1030000 observed_us=1031000','wire_us=1032000 observed_us=1033000')
        data[2][1]['timestamp']+=2
        report=self.report(data)
        self.assertFalse(report['contacts'][0]['constant_endpoint_shift'])
        self.assertEqual(report['contacts'][0]['endpoint_shift_us'],[20000,22000])

    def test_missing_first_scroll_is_unknown_not_a_zero_or_nearest_join(self):
        data=fixture();report=self.report(data);events=copy.deepcopy(data[4])
        events[0].update(generated_ns=1090000000,kms_ns=1095000000)
        result=first_scroll_timing(report,events)
        self.assertEqual(result['matched'],1);self.assertEqual(result['unassigned_events'],[1])
        self.assertEqual(result['unmatched_contacts'],[0])
        empty=first_scroll_timing(report,[])
        self.assertIsNone(empty['source_down_to_first_scroll_kms'])

    def test_duplicate_first_scroll_and_bad_trace_clocks_fail(self):
        data=fixture();report=self.report(data)
        for field,value in (('event_slice',True),('generated_ns',0),('kms_ns',100)):
            events=copy.deepcopy(data[4]);events[0][field]=value
            with self.subTest(field=field),self.assertRaises(AssertionError):first_scroll_timing(report,events)
        duplicate=copy.deepcopy(data[4][0]);duplicate['event_slice']=99
        with self.assertRaises(AssertionError):first_scroll_timing(report,data[4]+[duplicate])
        with self.assertRaises(AssertionError):first_scroll_timing(report,data[4]+[data[4][0]])

    def test_unbounded_or_missing_logs_are_not_zero_cost(self):
        for text in ('','a'*(4*1024**2+1)):
            data=list(fixture());data[0]=text
            with self.assertRaises(AssertionError):self.report(data)
        data=list(fixture());data[1]=[]
        with self.assertRaises(AssertionError):self.report(data)

    def test_reader_binds_actual_raw_gate_clock_and_preserves_reference(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);log=root/'gate.log';text,windows,dom,stop,events=fixture(20000)
            gate=dict(version=1,started_ns=900000000,stopped_ns=stop,count=1,dropped=0,clock_errors=0)
            row=dict(trace_ns=gate['started_ns'],index=0,begin_ns=910000000,end_ns=920000000,
                visibility_ns=1000000,source=1,state=0,allowed=1)
            text+='\nPen gate trace meta: '+json.dumps(gate)+'\nPen gate trace row: '+json.dumps(row)+'\n'
            log.write_text(text)
            metadata=dict(path=log.name,session='a'*32,bytes=log.stat().st_size,
                sha256=hashlib.sha256(log.read_bytes()).hexdigest())
            receipt=dict(modes=[dict(mode='native',session='a'*32,performance_checks=[dict(
                frame_trace=dict(started_ns=gate['started_ns'],stopped_ns=stop,raw_gate_log=metadata),
                physical_scroll=dict(fixed_train=dict(host_injections=windows),probe=dict(rows=dom)))])])
            path=root/'receipt.json';path.write_text(json.dumps(receipt))
            reference=dict(rounds=[dict(input=dict(matches=events))]);frozen=copy.deepcopy(reference)
            with patch.object(reader,'reference_analyze',return_value=reference) as parent:
                result=reader.analyze(path,Path(__file__))
                parent.assert_called_once_with(path,Path(__file__))
                self.assertEqual(reference,frozen);self.assertEqual(result['reference'],frozen)
                self.assertEqual(result['first_scroll']['source_down_to_first_scroll_kms']['p95_ms'],40)
                self.assertEqual(result['contacts']['down_protocol_shift']['p95_ms'],20)
                self.assertFalse(result['performance_accepted']);self.assertFalse(result['physical_scanout_accepted'])
                for fault in ('session','escape','size','sha','window','gate_clock','symlink'):
                    changed=copy.deepcopy(receipt);frame=changed['modes'][0]['performance_checks'][0]['frame_trace']
                    meta=frame['raw_gate_log']
                    if fault=='session':meta['session']='b'*32
                    if fault=='escape':meta['path']='../gate.log'
                    if fault=='size':meta['bytes']+=1
                    if fault=='sha':meta['sha256']='0'*64
                    if fault=='window':frame['started_ns']=1000000001
                    if fault=='gate_clock':
                        bad=text.replace('"clock_errors": 0','"clock_errors": 1');log.write_text(bad)
                        meta['bytes']=log.stat().st_size;meta['sha256']=hashlib.sha256(log.read_bytes()).hexdigest()
                    if fault=='symlink':(root/'alias').symlink_to(log);meta['path']='alias'
                    path.write_text(json.dumps(changed))
                    with self.subTest(fault=fault),patch.object(reader,'contact_timing',wraps=contact_timing) as contacts:
                        with self.assertRaises(AssertionError):reader.analyze(path,Path(__file__))
                        contacts.assert_not_called()
                    log.write_text(text)


if __name__=='__main__':unittest.main()
