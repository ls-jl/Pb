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
from unittest.mock import Mock

from poki_idle_metadata import IDLE_METADATA, capture_idle_metadata


class MetadataTests(unittest.TestCase):
    def test_actual_script_skips_running_and_hidden_before_traversal(self):
        self.run_script(r'''
let reads=0;const r={_moveState:2};
const root={findByName(){return {script:{runnerCharacter:r}}},get children(){reads++;throw Error('active traversal')}};
globalThis.pc={Application:{getApplication(){return {root}}}};globalThis.document={hidden:false};
assert.equal(eval(SOURCE),null);assert.equal(reads,0);
r._moveState=1;document.hidden=true;assert.equal(eval(SOURCE),null);assert.equal(reads,0);
''')

    def test_actual_script_limits_traversal_and_does_not_read_values_or_source(self):
        self.run_script(r'''
let getters=0;const script={__scriptType:{__name:'touchInput'},touchThreshold:24,
 password:'SECRET',inputText:'SECRET',sourceUrl:'https://SECRET',touchToken:123,
 get inputValue(){getters++;throw Error('getter called')}};
const obstacle=Object.defineProperties(Object.create({update(){throw Error('method executed')}}),Object.getOwnPropertyDescriptors(script));
const r={_moveState:1},runner={script:{runnerCharacter:r,_scripts:[obstacle]},collision:{type:'capsule',radius:.25,height:1}};
const root={findByName(){return runner},children:[runner]};
root.children.push(root);for(let i=0;i<2500;i++)root.children.push({children:[]});
globalThis.pc={Application:{getApplication(){return {root}}}};globalThis.document={hidden:false};
const result=eval(SOURCE);assert.equal(result.phase,1);assert.equal(getters,0);
assert(result.visited<=2000);assert.equal(result.truncated,true);assert.equal(result.scripts.length,1);
assert.deepEqual(result.scripts[0].values,{touchThreshold:24});
assert(result.scripts[0].methods.includes('update'));assert(!JSON.stringify(result).includes('SECRET'));
assert.deepEqual(result.colliders[0].values,{radius:.25,height:1});
''')

    def run_script(self, program):
        source="const assert=require('node:assert/strict');\n"+program.replace('SOURCE', json.dumps(IDLE_METADATA))
        subprocess.run(['node','-e',source],check=True,capture_output=True,text=True,timeout=10)

    def test_context_binding_absence_and_errors_never_invent_a_sample(self):
        client=Mock();client.call.return_value=dict(result=dict(value=None))
        self.assertIsNone(capture_idle_metadata(client,'original-context'))
        self.assertEqual(client.call.call_args.args[1]['uniqueContextId'],'original-context')
        client.call.return_value=dict(exceptionDetails={})
        with self.assertRaises(RuntimeError):capture_idle_metadata(client,'original-context')
        client.call.return_value=dict(result=dict(value=dict(version=1,phase=2)))
        with self.assertRaises(RuntimeError):capture_idle_metadata(client,'original-context')
        with self.assertRaises(ValueError):capture_idle_metadata(client,'')

    def test_output_caps_are_unknown_not_proof_of_absent_configuration(self):
        self.run_script(r'''
const values={__scriptType:{__name:'runnerInput'}};
for(let i=0;i<50;i++)values['touchLimit'+i]=i;
const methods={};for(let i=0;i<50;i++)methods['method'+i]=()=>{};
const input=Object.defineProperties(Object.create(methods),Object.getOwnPropertyDescriptors(values));
const runner={script:{runnerCharacter:{_moveState:1},_scripts:[input]}};
const root={findByName(){return runner},children:[runner]};
globalThis.pc={Application:{getApplication(){return {root}}}};globalThis.document={hidden:false};
const value=eval(SOURCE);assert.equal(value.truncated,true);
assert.equal(Object.keys(value.scripts[0].values).length,32);assert.equal(value.scripts[0].methods.length,40);
''')


if __name__=='__main__':unittest.main()
