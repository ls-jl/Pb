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
import json
import subprocess
import unittest

from poki_countdown_probe import CREATE, CountdownProbe


class CountdownTests(unittest.TestCase):
    def test_live_read_only_tree_and_numeric_fields(self):
        code = r'''
const assert=require('node:assert/strict');
globalThis.performance={now(){return 1000}};globalThis.document={hidden:false};
const root={enabled:true};const entities={};root.findByName=n=>entities[n];
const runnerEntity={enabled:true,parent:root,script:{}};
const runner={entity:runnerEntity,_moveState:10};runnerEntity.script.runnerCharacter=runner;
entities.RunnerCharacter=runnerEntity;
const timer={_remainingTime:4,_duration:5,token:'secret'};
Object.defineProperty(timer,'_countdownGetter',{get(){throw Error('getter executed')}});
const ui={parent:root,enabled:true,children:[],element:{_width:100,_height:20},script:{_scripts:[timer]}};
const child={parent:ui,enabled:true,children:[],localScale:{x:.8,y:1,z:1}};ui.children=[child];
entities.SaveMe=ui;
const app={root,frame:4};let current=app;
globalThis.pc={Application:{getApplication(){return current}}};
const probe=eval(SOURCE);assert.equal(typeof probe,'function');
let row=probe();assert.equal(row.active,true);assert.equal(row.frame,4);
assert.deepEqual(row.rows[0].scripts,[{_remainingTime:4,_duration:5}]);
assert.equal(row.rows[1].values['localScale.x'],.8);
timer._remainingTime=3;app.frame=8;assert.equal(probe().rows[0].scripts[0]._remainingTime,3);
assert.equal(timer.token,'secret');assert.equal(runner._moveState,10);
ui.enabled=false;assert.equal(probe().active,false);ui.enabled=true;
child.parent=root;assert.equal(probe(),null);child.parent=ui;
entities.SaveMe={...ui};assert.equal(probe(),null);entities.SaveMe=ui;
current={...app};assert.equal(probe(),null);current=app;
ui.children=Array.from({length:128},()=>child);assert.equal(eval(SOURCE),null);
'''
        subprocess.run(['node', '-e', code.replace('SOURCE', json.dumps(CREATE))], check=True)

    def test_one_creation_and_release_and_stale_target(self):
        class Client:
            def __init__(self): self.calls = []; self.live = True
            def call(self, method, params):
                self.calls.append(method)
                if method == 'Runtime.evaluate': return dict(result=dict(type='function', objectId='1'))
                if method == 'Runtime.callFunctionOn':
                    return dict(result=dict(value=dict(version=1) if self.live else None))
                return {}
        client = Client(); probe = CountdownProbe(client, 'context')
        self.assertEqual(probe.sample(), dict(version=1))
        client.live = False
        with self.assertRaises(RuntimeError): probe.sample()
        probe.close(); probe.close()
        self.assertEqual(client.calls.count('Runtime.evaluate'), 1)
        self.assertEqual(client.calls.count('Runtime.releaseObjectGroup'), 1)
        with self.assertRaises(RuntimeError): probe.sample()

    def test_failed_creation_releases_group(self):
        class Client:
            def __init__(self): self.calls = []
            def call(self, method, params):
                self.calls.append(method); return {}
        client = Client()
        with self.assertRaises(RuntimeError): CountdownProbe(client, 'context')
        self.assertEqual(client.calls, ['Runtime.evaluate', 'Runtime.releaseObjectGroup'])


if __name__ == '__main__': unittest.main()
