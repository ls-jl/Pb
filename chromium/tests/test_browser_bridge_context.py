# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 Pb 测试编排、项目参数及结果核对。
# Only Pb test orchestration, project parameters and result checks.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Actual browser export factory plus SDK attach/disabled bodies under sanitizers.

The JS VM, template registration and reference owners are host boundary seams.
An old process-singleton creator is a required negative control. No device,
framework replacement or public release acceptance is implied.
"""
import os
from pathlib import Path
import re
import resource
import subprocess
import tempfile
import unittest
from test_mpp_video_encoder_rates import method

ROOT=Path(__file__).resolve().parents[2]


class BrowserBridgeContext(unittest.TestCase):
    def test_actual_factory_isolates_contexts_and_keeps_revocation(self):
        source=(ROOT/'jsapi/src/jsapi_browser/JSBrowser.cpp').read_text()
        factory=method(source,'static JSValue createBrowserPlayer(')
        sdk=ROOT/'jsapi/iot-miniapp-sdk'
        header=(sdk/'include/jqutil_v2/JQBaseObject.h').read_text()
        attach=method((sdk/'src/jqutil_v2/JQBaseObject.cpp').read_text(),
                      'void JQBaseObject::_on_js_attach(')
        inline='\n'.join(method(header,signature) for signature in (
            'inline JSContext* getContext()', 'inline void disableJSCall()',
            'inline bool isJSCallDisabled()'))
        names=re.findall(r'&JSBrowserPlayer::([A-Za-z][A-Za-z0-9_]*)',factory)
        self.assertIn('startBrowser',names);self.assertIn('stopBrowser',names)
        self.assertIn('getBrowserStatus',names);self.assertIn('pollKeyboardRequest',names)
        fixture=Path(__file__).with_name('browser_bridge_context_fixture.cc').read_text()
        fixture=fixture.replace('SDK_CONTEXT_METHODS',inline).replace('SDK_ATTACH',attach)
        fixture=fixture.replace('BRIDGE_METHODS','\n'.join('void '+name+'(){}' for name in names))
        old='''static JSBrowserPlayer* player=[](){
            auto* instance=new JSBrowserPlayer();instance->REF();return instance;}();
            return player;'''
        negative=re.sub(r'return new JSBrowserPlayer\(\);',old,factory,count=1)
        self.assertNotEqual(negative,factory,'Negative control must reinstate the old ownership bug')
        with tempfile.TemporaryDirectory(prefix='pen-bridge-context-') as temporary:
            for name,body in (('current',factory),('old-singleton',negative)):
                cc=Path(temporary)/(name+'.cc');binary=cc.with_suffix('')
                cc.write_text(fixture.replace('PRODUCTION_FACTORY',body))
                subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror',
                    '-fsanitize=address,undefined','-fno-pie','-no-pie',cc,'-o',binary],check=True,timeout=45)
                result=subprocess.run([binary],capture_output=True,text=True,timeout=10,
                    preexec_fn=lambda:resource.setrlimit(resource.RLIMIT_CORE,(0,0)),
                    env=dict(os.environ,ASAN_OPTIONS='abort_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
                if name=='current':self.assertEqual(result.returncode,0,result.stderr)
                else:
                    self.assertNotEqual(result.returncode,0)
                    self.assertIn('first!=second',result.stderr)


if __name__=='__main__':unittest.main()
