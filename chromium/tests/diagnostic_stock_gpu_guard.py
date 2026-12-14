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
"""Separate fault-cohort observer; never changes normal admission or modules."""
import re

from gpu_owner_inputs import DIAGNOSTIC_POLICY,pins
from native_stock_gpu_guard import NativeStockGpuGuard


class DiagnosticStockGpuGuard(NativeStockGpuGuard):
    def __init__(self,shell,serial,policy,work):
        assert serial in ('MEB0400008900794','MEA2300009007113') and policy==DIAGNOSTIC_POLICY, 'Measured diagnostic cohort required'
        self._initialize(shell,serial,work)
        self.receipt['mode']='native_supervisor_owned_diagnostic'
        self.receipt['fault']=None

    def module_pins(self):
        return pins(diagnostic=True)

    def record_fault(self,record):
        from native_gpu_fault_control import validate_result
        assert self.receipt['fault'] is None,'Only one diagnostic request per device generation'
        assert self._active_cohort is not None,'No verified live diagnostic owner'
        validate_result(record,self._active_cohort,self.receipt['serial'])
        self.receipt['fault']=dict(record)

    def kernel_errors(self,lines):
        if self.receipt['fault'] is None:
            return super().kernel_errors(lines)
        # Only this exact consumed synthetic failure is expected. Retirement is
        # still not release; inherited terminal/ACK/resource checks must pass.
        trial=self._active_cohort['trial']
        assert re.fullmatch('[0-9a-f]{16}',trial)
        expected='pen-mali-'+trial+' ff320000.gpu: GPU reset failed=-5; submitted work retained'
        matches=[line for line in lines if re.fullmatch(r'\[\s*[0-9]+\.[0-9]+\] '+re.escape(expected),line)]
        assert len(matches)==1,'Missing/duplicate owned synthetic failure log'
        self.receipt['expected_kernel_faults']=matches
        return super().kernel_errors([line for line in lines if line not in matches])
