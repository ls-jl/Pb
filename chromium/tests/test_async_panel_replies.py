# Pb-specific modifications only: Copyright (c) 2026 ls-jl.
# 仅限 ls-jl 的 Pb 原创增量：可选择 GNU AGPL 第 3 版（仅此版本），
# 或取得相关权利人的单独书面授权，仅限明确授予的范围。
# 框架模板、第三方材料及测试输入不在此授权范围内，原许可不变。
# Only these contributions: AGPL-3.0-only OR LicenseRef-Pb-Alternative.
# Separate written authorization is limited to expressly granted rights.
# Framework templates, third-party material and test inputs retain their own terms.
# See LICENSE and LICENSES/Pb-Mali-Linking-Exception-1.0.txt.
"""Execute the actual async bookmark callback; a new panel is not its owner."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
from async_panel_baseline import load_baseline,REVISION as BASE

PROJECT=Path(__file__).resolve().parents[2]
MENU='chromium/embedder/pen_window_menus.cc'


def extract(source):
    section=source[source.index('void Window::SelectMenu('):source.index('void Window::ShowChoice(')]
    matches=re.findall(r'base::BindOnce\((\[\]\(base::WeakPtr<Window> window,.*?\})\s*,weak_factory_\.GetWeakPtr\(\)',section,re.S)
    assert len(matches)==1,'Expected the real bookmark completion callback'
    guards=re.findall(r'bool Window::AcceptPanelReply\(uint64_t epoch\) const \{.*?\n\}',source,re.S)
    assert len(guards)<=1
    # The baseline never calls this method; it only needs a linker definition.
    guard=guards[0] if guards else 'bool Window::AcceptPanelReply(uint64_t) const { return false; }'
    return matches[0],guard,section


def preference_parts(source):
    section=source[source.index('void Window::ChangePreference('):source.index('void Window::RebuildPanel(')]
    matches=re.findall(r'base::BindOnce\((\[\]\(base::WeakPtr<Window> window,std::string key,.*?\})\s*,weak_factory_\.GetWeakPtr\(\),key,',section,re.S)
    assert len(matches)==1,'Expected the real preference completion callback'
    methods=[]
    for declaration in ('bool Window::AcceptPanelReply','void Window::ApplyPreferenceEffects','void Window::CancelRestart'):
        found=re.findall(re.escape(declaration)+r'\(.*?\n\}',source,re.S)
        assert len(found)<=1
        methods.extend(found)
    return matches[0],'\n'.join(methods)


def run(output=None):
    session='chromium/embedder/pen_window_session.cc'
    paths=(MENU,session,'chromium/embedder/pen_window.h','chromium/embedder/pen_preferences.h',
        'chromium/embedder/pen_preferences.cc','chromium/embedder/pen_ui_model.h',
        'chromium/tests/async_panel_reply_test.cc','chromium/tests/preference_reply_test.cc',
        'chromium/tests/test_async_panel_replies.py','chromium/tests/async_panel_baseline.py',
        'chromium/tests/fixtures/async-panel-baseline.json')
    inputs={name:hashlib.sha256((PROJECT/name).read_bytes()).hexdigest() for name in paths}
    current=(PROJECT/MENU).read_text()+'\n'+(PROJECT/session).read_text()
    original=load_baseline()
    outcomes={};preferences={}
    with tempfile.TemporaryDirectory(prefix='pen-panel-replies-') as temporary:
        root=Path(temporary)
        for name in ('baseline','candidate'):
            if name=='baseline':
                callback=original['bookmark'];guard='bool Window::AcceptPanelReply(uint64_t) const { return false; }'
                assert 'AcceptPanelReply' not in callback and 'uint64_t epoch' not in callback
            else:
                callback,guard,section=extract(current)
                assert 'AcceptPanelReply(epoch)' in callback
                assert re.search(r'auto epoch\s*=\s*panel_epoch_;',section)
                assert re.search(r'weak_factory_\.GetWeakPtr\(\),epoch\)',section)
            (root/'bookmark_reply.inc').write_text(callback)
            (root/'panel_guard.inc').write_text(guard)
            binary=root/name
            subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror','-fno-pie','-no-pie',
                '-fsanitize=address,undefined','-I'+str(root),str(PROJECT/'chromium/tests/async_panel_reply_test.cc'),'-o',str(binary)],check=True,timeout=30)
            result=subprocess.run([str(binary)],text=True,capture_output=True,timeout=10,env=dict(os.environ,
                ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
            assert not result.stderr,result.stderr
            outcomes[name]=dict(exit=result.returncode,stdout=result.stdout,callback_sha256=hashlib.sha256(callback.encode()).hexdigest())
            assert result.returncode==(5 if name=='baseline' else 0),outcomes[name]
            if name=='baseline':print('Baseline actual callback:',result.stdout.strip(),flush=True)
        flags=shlex.split(subprocess.check_output(['pkg-config','--cflags','--libs','glib-2.0'],text=True))
        for name in ('baseline','candidate'):
            if name=='baseline':
                callback,methods=original['preference'],original['preference_methods']
                assert 'deferred_preference_effects_' not in callback and 'AcceptPanelReply' not in callback
            else:callback,methods=preference_parts(current)
            (root/'preference_reply.inc').write_text(callback);(root/'preference_methods.inc').write_text(methods)
            binary=root/('preferences-'+name)
            subprocess.run(['c++','-std=c++17','-O1','-g','-Wall','-Wextra','-Werror','-fno-pie','-no-pie',
                '-fsanitize=address,undefined','-I'+str(root),'-I'+str(PROJECT/'chromium/embedder'),
                str(PROJECT/'chromium/tests/preference_reply_test.cc'),str(PROJECT/'chromium/embedder/pen_preferences.cc'),
                *flags,'-o',str(binary)],check=True,timeout=60)
            result=subprocess.run([str(binary)],text=True,capture_output=True,timeout=10,env=dict(os.environ,
                ASAN_OPTIONS='halt_on_error=1:detect_leaks=1',UBSAN_OPTIONS='halt_on_error=1'))
            assert not result.stderr,result.stderr
            preferences[name]=dict(exit=result.returncode,stdout=result.stdout,callback_sha256=hashlib.sha256(callback.encode()).hexdigest())
            assert result.returncode==(5 if name=='baseline' else 0),preferences[name]
            if name=='baseline':print('Baseline actual preference callback:',result.stdout.strip(),flush=True)
    assert all(hashlib.sha256((PROJECT/name).read_bytes()).hexdigest()==h for name,h in inputs.items()),'Callback test inputs changed'
    result=dict(kind='actual_async_panel_replies',baseline=BASE,inputs=inputs,source_sha256=hashlib.sha256(current.encode()).hexdigest(),
        bookmark=outcomes,preferences=preferences,
        limits=['Actual callbacks, panel guard, preference effects and restart cancellation execute with mocked Content/Views/WeakPtr boundaries, not a sanitized full engine or device race.',
                'The historical callbacks do not reference the new preference-effects helper; its presence in the host fixture cannot change the baseline behavior.'])
    if output:
        with output.open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path);args=parser.parse_args()
    print(json.dumps(run(args.output),indent=2))
