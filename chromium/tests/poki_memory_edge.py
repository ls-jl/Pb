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
"""Nonblocking, phase-bracketed resource edges for the physical game driver."""
import copy
import math
import time


def finite(value):
    return type(value) in (int, float) and math.isfinite(value) and value >= 0


class ActiveMemoryEdge:
    """Only completed jobs with a fresh subsequent scene can certify an edge.

    The caller validates the original game context and supplies serial scene
    observations. The sampler must be read-only and independently time-bounded.
    Cancelling this object never kills a peer or authorizes a late job result.
    """
    fields = {'owner', 'begin', 'end', 'visible', 'tutorial_active', 'running'}

    def __init__(self, executor, sampler, owner, *, clock=time.monotonic,
                 max_seconds=3, max_age=2):
        if type(owner) is not dict or not owner or not finite(max_seconds) or not 0 < max_seconds <= 3 or \
                not finite(max_age) or not 0 < max_age <= 2:
            raise ValueError('Invalid active memory-edge owner or bounds')
        self.executor, self.sampler, self.clock = executor, sampler, clock
        self.owner = copy.deepcopy(owner)
        self.max_seconds, self.max_age = max_seconds, max_age
        self.future = None
        self.started = False
        self.before = self.after = self.last = self.job = None
        self.reason = ''

    def _observation(self, observation):
        if type(observation) is not dict or set(observation) != self.fields:
            return 'invalid_observation'
        if observation['owner'] != self.owner:
            return 'owner_changed'
        begin, end = observation['begin'], observation['end']
        if not finite(begin) or not finite(end) or begin > end or end-begin > 3 or \
                (self.last is not None and (begin < self.last['end'] or end-self.last['end'] > 3)):
            return 'invalid_observation_clock'
        if observation['visible'] is not True or observation['tutorial_active'] is not False or \
                observation['running'] is not True:
            return 'phase_changed'
        self.last = copy.deepcopy(observation)
        return ''

    def start(self, observation):
        if self.started:
            raise RuntimeError('Memory edge already started')
        self.started = True
        self.before = copy.deepcopy(observation)
        self.reason = self._observation(observation)
        if not self.reason:
            def collect():
                begin = self.clock()
                sample = self.sampler()
                return dict(begin=begin, end=self.clock(), sample=sample)
            self.future = self.executor.submit(collect)
        return self.result()

    def _complete_job(self):
        if self.job is not None or self.future is None or not self.future.done():
            return
        try:
            job = self.future.result()  # done() above: never wait on input control.
        except Exception:
            self.reason = self.reason or 'sampling_failed'
            return
        begin, end, sample = job['begin'], job['end'], job['sample']
        if not finite(begin) or not finite(end) or not self.before or \
                begin < self.before['end'] or end <= begin or end-begin > self.max_seconds:
            self.reason = self.reason or 'invalid_sampling_clock'
        elif begin-self.before['end'] >= self.max_age:
            self.reason = self.reason or 'stale_initial_observation'
        elif type(sample) is not dict:
            self.reason = self.reason or 'invalid_resource_sample'
        else:
            interval, at = sample.get('sampling_interval'), sample.get('at')
            if type(interval) is not list or len(interval) != 2 or not all(finite(v) for v in interval) or \
                    not begin <= interval[0] < interval[1] <= end or not finite(at) or \
                    not interval[0] <= at <= interval[1] or sample.get('precontrol_record_reused'):
                self.reason = self.reason or 'invalid_resource_sample'
        self.job = job

    def poll(self, observation):
        if not self.started:
            raise RuntimeError('Memory edge has not started')
        if self.after is not None:
            return self.result()
        reason = self._observation(observation)
        self.reason = self.reason or reason
        self._complete_job()
        if not self.reason and self.job is not None and observation['begin'] >= self.job['end']:
            if observation['end']-self.job['sample']['at'] >= self.max_age:
                self.reason = 'stale_resource_sample'
            else:
                self.after = copy.deepcopy(observation)
        return self.result()

    def cancel(self):
        self.reason = self.reason or 'cancelled'
        if self.future is not None:
            self.future.cancel()

    def drain(self, timeout=4):
        """After control has stopped, join a rejected job without accepting it."""
        if not finite(timeout) or not 0 < timeout <= 4:
            raise ValueError('Invalid memory-edge join bound')
        if self.future is not None and not self.future.done():
            try:
                self.future.result(timeout=timeout)
            except Exception:
                self.reason = self.reason or 'sampling_failed'
        self._complete_job()
        return self.result()

    def result(self):
        status = 'rejected' if self.reason else 'complete' if self.after is not None else 'pending'
        return dict(status=status, reason=self.reason, owner=copy.deepcopy(self.owner),
                    before=copy.deepcopy(self.before), after=copy.deepcopy(self.after),
                    job=copy.deepcopy(self.job))
