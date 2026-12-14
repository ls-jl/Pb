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
"""Observed running/flight admission, bound to one retained game observer."""
import copy
import math
import re
import uuid

from poki_phase_probe import prove_predicates,scoped_move_constants


class BoundPokiPhase:
    # These are the two actually observed movement phases, not every integer
    # admitted by the game's predicates. Undefined modes remain unknown.
    labels={2:'running',3:'flight'}
    menus={'HomeUI','SaveMe','pnl_content (Game Over)'}

    def __init__(self,session,unique_context,binding,proof):
        if type(session) is not str or not re.fullmatch(r'[0-9a-f]{32}',session) or \
                type(unique_context) is not str or not 1<=len(unique_context)<=256 or \
                type(binding) is not str or not re.fullmatch(r'[0-9a-f]{32}',binding):
            raise ValueError('Invalid bound game phase owner')
        if type(proof) is not dict or proof.get('status')!='proved_pure' or \
                proof.get('kind')!='pc-named-phase-predicates-v1' or proof.get('domain')!=[0,64] or \
                proof.get('constants')!={'MoveState.IDLE':1,'MoveState.DYING':10} or \
                proof.get('active_modes')!=list(range(2,10)) or proof.get('death_modes')!=list(range(10,65)) or \
                proof.get('overlap_modes')!=[] or proof.get('guards')!={}:
            raise ValueError('Unverified game phase semantics')
        hashes=proof.get('fingerprints',{})
        if set(hashes)!={'getIsAliveAndActive','getIsDeathOrDying'} or any(
                type(v) is not str or not re.fullmatch(r'[0-9a-f]{64}',v)
                for v in [*hashes.values(),proof.get('parser_sha256')]):
            raise ValueError('Missing game phase fingerprints')
        self.session,self.unique_context,self.binding=session,unique_context,binding
        self.proof=copy.deepcopy(proof)

    def classify(self,scene):
        def reject(reason):return dict(active=False,phase='unknown',reason=reason)
        if type(scene) is not dict:return reject('invalid_phase_observation')
        evidence=scene.get('phaseEvidence')
        if type(evidence) is not dict or evidence.get('binding')!=self.binding:return reject('phase_owner_changed')
        if any(evidence.get(key) is not True for key in
                ('queries_same','enum_same','script_enabled','component_enabled','controller_active')):
            return reject('phase_identity_or_liveness_changed')
        scale=evidence.get('time_scale')
        if type(scale) not in (int,float) or not math.isfinite(scale) or scale!=1:return reject('paused_or_unknown_clock')
        if scene.get('hidden') is not False or scene.get('focused') is not True:return reject('not_foreground')
        if scene.get('tutorial',{}).get('active') is not False:return reject('tutorial_or_unknown')
        menus=scene.get('ui')
        if type(menus) is not list or len(menus)!=len(self.menus) or \
                any(type(row) is not dict for row in menus) or {row.get('name') for row in menus}!=self.menus or \
                any(row.get('active') is not False for row in menus):
            return reject('menu_or_unknown')
        mode=scene.get('runner',{}).get('move')
        if type(mode) is not int or type(evidence.get('mode')) is not int or mode!=evidence['mode']:
            return reject('mode_observation_mismatch')
        if mode in self.proof['death_modes']:return reject('death_or_dying')
        if mode not in self.labels:return reject('unobserved_mode')
        return dict(active=True,phase=self.labels[mode],reason='')

    def metadata(self):
        return dict(session=self.session,context_unique_id=self.unique_context,binding=self.binding,
            observed_modes=dict(self.labels),proof=copy.deepcopy(self.proof),
            limits='Original query references and retained enum values are checked per sample; lexical scopes are inspected at initial bind only.')

    def observation_seconds(self,scene):
        clocks=[scene[key] for key in ('observedTime','device_observed_ms') if key in scene]
        if not clocks or any(type(value) not in (int,float) or not math.isfinite(value) or value<0 for value in clocks) or \
                any(value!=clocks[0] for value in clocks):
            raise ValueError('Missing or inconsistent original game clock')
        return clocks[0]/1000


def bind_sampler_phase(sampler,session):
    client=sampler.client
    reply=client.call('Runtime.callFunctionOn',dict(objectId=sampler.object_id,
        functionDeclaration='function(){return this.phaseMetadata()}',returnByValue=True,silent=True))
    metadata=reply.get('result',{}).get('value')
    if reply.get('exceptionDetails') or type(metadata) is not dict:raise RuntimeError('Original phase methods unavailable')
    sources=metadata.pop('sources',None)
    initial=prove_predicates(sources)
    hashes=initial.get('fingerprints',{})
    if set(hashes)!={'getIsAliveAndActive','getIsDeathOrDying'}:raise RuntimeError('Missing original phase methods')
    binding=uuid.uuid4().hex;models=[]

    def attach(enum_id,constants):
        proof=prove_predicates(sources,constants)
        model=BoundPokiPhase(session,sampler.unique_context,binding,proof)
        result=client.call('Runtime.callFunctionOn',dict(objectId=sampler.object_id,
            functionDeclaration='function(e,c,t){return this.bindPhaseEnum(e,c,t)}',
            arguments=[dict(objectId=enum_id),dict(value=proof['constants']),dict(value=binding)],
            returnByValue=True,silent=True))
        if result.get('exceptionDetails') or result.get('result',{}).get('value') is not True:
            raise RuntimeError('Original phase or shared enum changed')
        if models and models[0].proof!=proof:raise RuntimeError('Query enum semantics differ')
        models.append(model)

    # Both functions must resolve to the very same enum object. The observer's
    # second bind rejects equal-looking values from a different lexical object.
    for name in ('getIsAliveAndActive','getIsDeathOrDying'):
        count=len(models)
        scoped_move_constants(client,sampler.unique_context,hashes[name],query_name=name,on_enum=attach)
        if len(models)!=count+1:raise RuntimeError('Original query enum binding unavailable')
    return models[-1]
