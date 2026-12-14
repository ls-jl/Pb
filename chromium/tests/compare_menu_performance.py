#!/usr/bin/env python3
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
"""Matched layer-change A/B from sealed packages and raw native menu timings."""
import argparse
import copy
import json
from pathlib import Path
import statistics

from compare_native_performance import package_inputs
from native_menu_performance_checks import summarize_round


def helper_toolchain(runtime):
    result = copy.deepcopy(runtime['helper_toolchain'])
    first = result['commands'][0]
    output = Path(first[first.index('-o')+1])
    roots = [parent for parent in output.parents if parent.name.endswith('.staging')]
    assert len(roots) == 1
    root = roots[0]
    prefix = 'pen-cpu-m150-' if runtime['distribution_variant'] == 'cpu-clean' else 'pen-m150-'
    assert root.name.startswith(prefix+runtime['unstripped_content_sha256'][:12]+'-')
    def normalize(value):
        for option in ('', '-L'):
            if value.startswith(option+str(root)+'/'):
                return option+'<STAGING>/'+value[len(option+str(root)+'/'):]
        return value
    result['commands'] = [[normalize(value) for value in command] for command in result['commands']]
    return result


def validate_inputs(old, new, old_runtime, new_runtime, old_files, new_files, source_change='panel-layer'):
    excluded = {'archive_sha256', 'runtime_manifest_sha256'}
    assert {k:v for k,v in old.items() if k not in excluded} == \
        {k:v for k,v in new.items() if k not in excluded}, 'Different MiniApp configuration/source inputs'
    assert old_runtime.keys() == new_runtime.keys()
    excluded = {'build', 'embedder_inputs', 'files', 'helper_toolchain', 'unstripped_content_sha256'}
    assert {k:v for k,v in old_runtime.items() if k not in excluded} == \
        {k:v for k,v in new_runtime.items() if k not in excluded}, 'Different engine/runtime policy'
    for runtime in (old_runtime, new_runtime):
        assert runtime['build']['state'] == 'completed' and runtime['build']['exit_code'] == 0
    for key in ('command', 'cwd'):
        assert old_runtime['build'][key] == new_runtime['build'][key]
    assert helper_toolchain(old_runtime) == helper_toolchain(new_runtime), 'Different helper toolchain'
    a, b = old_runtime['embedder_inputs'], new_runtime['embedder_inputs']
    allowed={'panel-layer':{'pen_browser/pen_window.cc'},'menu-pages':{'pen_browser/pen_window_menus.cc'}}
    assert source_change in allowed
    assert a.keys() == b.keys() and {key for key in a if a[key] != b[key]} == allowed[source_change], \
        'This comparison accepts only the explicit isolated UI source change'
    excluded = {'pen_browser', 'elf-verification.json', 'runtime-manifest.json'}
    assert {k:v for k,v in old_files.items() if k not in excluded} == \
        {k:v for k,v in new_files.items() if k not in excluded}, 'Different platform/library files'
    assert old_files['pen_browser'] != new_files['pen_browser']


def summarize_receipt(receipt, package):
    assert receipt['archive_sha256'] == package['archive_sha256'] and receipt['device_profile'] == 'y07'
    assert receipt['restored'] and receipt['test_app_absent'] and not receipt['owned_modules_remaining']
    assert receipt['kernel_taint'] == '0'
    assert receipt['outcome'] == ('verified-four-direction-native-gpu' if package['gpu_mode'] == 'auto'
        else 'verified-four-direction-native-cpu')
    assert [row['mode'] for row in receipt['modes']] == ['native', 'rotate90', 'rotate180', 'rotate270']
    result = {}
    for mode in receipt['modes'][:2]:
        trial = mode['menu_performance']
        assert not trial.get('native_trace_enabled') and not any(
            'frame_trace' in row or 'trace_summary' in row for row in trial['rounds']), 'Traced diagnostic is not untraced performance acceptance'
        assert trial['kind'] == 'native-overflow-drag' and trial['duration_ms'] == 480 and trial['steps_per_stroke'] == 32
        assert trial['animation_stopped'] and trial['page_input_unchanged'] and trial['stopped_pixel_error'] <= 8
        assert len(trial['native_begins']) == 36
        assert trial['idle_before'][0]['commits'] == trial['idle_before'][1]['commits']
        assert [row['round'] for row in trial['rounds']] == [0, 1, 2]
        cohorts = [{(pid, p['birth'], p['role']) for pid, p in sample['processes'].items()
            if p['role'] in ('browser', 'renderer', 'weston', 'gpu')}
            for row in trial['rounds'] for sample in row['samples']]
        assert cohorts[0] and all(value == cohorts[0] for value in cohorts), 'Warm-round core process changed'
        rows = [summarize_round(row) for row in trial['rounds']]
        result[mode['mode']] = {key:(max if key == 'sampled_peak_pss_swap_mib' else statistics.median)(row[key] for row in rows)
            for key in ('kms_fps', 'kms_interval_p95_ms', 'interburst_median_pss_swap_mib', 'sampled_peak_pss_swap_mib')}
    return result


def compare_metrics(old, new):
    assert old.keys() == new.keys() == {'native', 'rotate90'}
    result = {}
    for mode in old:
        assert all(value > 0 for value in (*old[mode].values(), *new[mode].values()))
        changes = {key:100*(new[mode][key]/old[mode][key]-1) for key in old[mode]}
        gates = {key:(value >= -5 if key == 'kms_fps' else value <= 5) for key,value in changes.items()}
        gates['menu_20fps_floor'] = new[mode]['kms_fps'] >= 20
        result[mode] = dict(baseline=old[mode], candidate=new[mode], change_percent=changes,
            gates=gates, passed=all(gates.values()))
    return {'layouts':result, 'passed':all(row['passed'] for row in result.values()),
        'limits':['Three warm native overflow rounds per layout, not a webpage/game or cold-start benchmark.',
            'KMS completion is not physical scanout or complete input-to-photon evidence.',
            'PSS+SwapPss is sampled between bursts; do not call it the true gesture peak or kernel/driver allocation.']}


def compare(old_archive, new_archive, old_receipt, new_receipt, source_change='panel-layer'):
    a, ar, af = package_inputs(old_archive)
    b, br, bf = package_inputs(new_archive)
    validate_inputs(a, b, ar, br, af, bf, source_change)
    for key in ('miniapp_pid', 'miniapp_birth', 'menu_fixture_inputs', 'menu_performance_inputs', 'menu_touch_source_sha256'):
        assert old_receipt[key] == new_receipt[key], 'Unmatched host/probe: '+key
    result = compare_metrics(summarize_receipt(old_receipt, a), summarize_receipt(new_receipt, b))
    result['archives'] = {'baseline':a['archive_sha256'], 'candidate':b['archive_sha256']}
    result['engine_elfs'] = {'baseline':af['pen_browser'], 'candidate':bf['pen_browser']}
    result['source_change']=source_change
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('baseline-archive', 'candidate-archive', 'baseline-receipt', 'candidate-receipt', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('--source-change',choices=('panel-layer','menu-pages'),default='panel-layer')
    args = parser.parse_args()
    result = compare(args.baseline_archive, args.candidate_archive,
        json.loads(args.baseline_receipt.read_text()), json.loads(args.candidate_receipt.read_text()),args.source_change)
    with args.output.open('x') as stream:json.dump(result, stream, indent=2);stream.write('\n')
    print(json.dumps(result, indent=2))
