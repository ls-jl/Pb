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
import unittest
from native_privacy_storage_checks import validate_site_storage,validate_third_party,validate_first_party
from native_profile_checks import completed_marker_write


class PrivacyStorageChecks(unittest.TestCase):
    def test_existing_marker_is_not_completed_async_write(self):
        pending=dict(db='base',clicks=1,completedWrites=0)
        self.assertEqual(pending['db'],'base')  # Old value-only predicate passes.
        self.assertFalse(completed_marker_write(pending,'base'))
        done=dict(pending,completedWrites=1)
        self.assertTrue(completed_marker_write(done,'base'))
        for value in (None,{},dict(done,db='old'),dict(done,clicks=True),dict(done,clicks=2),
                dict(done,completedWrites=True),dict(done,completedWrites='1'),dict(done,completedWrites=2)):
            with self.subTest(value=value):self.assertFalse(completed_marker_write(value,'base'))

    def test_secure_registered_worker_and_cache_are_both_required(self):
        value={'secure':True,'cacheMarker':'base','cacheKeys':['pen-profile-cache'],'workers':['http://127.0.0.1:49153/']}
        validate_site_storage(value,'base')
        for key,wrong in (('secure',False),('cacheMarker',None),('cacheKeys',[]),('workers',[])):
            with self.subTest(key=key),self.assertRaises(AssertionError):validate_site_storage(dict(value,**{key:wrong}),'base')
        empty={'secure':True,'cacheMarker':None,'cacheKeys':[],'workers':[]}
        validate_site_storage(empty,None)
        with self.assertRaises(AssertionError):validate_site_storage(dict(empty,workers=value['workers']),None)

    def test_label_or_dom_cookie_alone_does_not_prove_network_blocking(self):
        value={'thirdParty':{'secure':True,'attempted':True,'attemptValue':'fixture','read':False,'sent':False,
                            'blockedRead':False,'blockedSent':False}}
        validate_third_party(value,False)
        for key in ('read','sent','blockedRead','blockedSent'):
            with self.subTest(key=key),self.assertRaises(AssertionError):validate_third_party({'thirdParty':dict(value['thirdParty'],**{key:True})},False)
        with self.assertRaises(AssertionError):validate_third_party({'thirdParty':dict(value['thirdParty'],error=True)},False)
        with self.assertRaises(AssertionError):validate_third_party(value,False,False)

    def test_first_party_server_cookie_and_request_cookie_must_both_match(self):
        for marker in ('base','named','guest',None):
            result=dict(profile=marker,server=marker,set=None,attempted=False,attemptValue=None,serverAcknowledged=None,serverVisibleToScript=False)
            value=dict(secure=True,cookie=marker,firstParty=result)
            validate_first_party(value,marker)
            for key in result:
                missing=dict(result);missing.pop(key)
                with self.subTest(key=key,marker=marker),self.assertRaises(AssertionError):
                    validate_first_party(dict(value,firstParty=missing),marker)
            for key,wrong in (('profile','blocked'),('server','blocked'),('set','base'),('attempted',1),('serverVisibleToScript',True)):
                with self.subTest(key=key),self.assertRaises(AssertionError):
                    validate_first_party(dict(value,firstParty=dict(result,**{key:wrong})),marker)
            for key in ('secure','cookie'):
                missing=dict(value);missing.pop(key)
                with self.assertRaises(AssertionError):validate_first_party(missing,marker)

    def test_blocked_server_write_needs_real_ack_and_final_absence(self):
        result=dict(profile=None,server=None,set=None,attempted=True,attemptValue='blocked',serverAcknowledged='blocked',serverVisibleToScript=False)
        value=dict(secure=True,cookie=None,firstParty=result)
        validate_first_party(value,None,True,'blocked')
        for key in ('attemptValue','serverAcknowledged'):
            with self.assertRaises(AssertionError):
                validate_first_party(dict(value,firstParty=dict(result,**{key:None})),None,True,'blocked')
        with self.assertRaises(AssertionError):validate_first_party(value,None,True)
        with self.assertRaises(AssertionError):validate_first_party(value,None)
        for key in ('profile','server'):
            with self.assertRaises(AssertionError):
                validate_first_party(dict(value,firstParty=dict(result,**{key:'blocked'})),None,True,'blocked')


if __name__=='__main__':unittest.main()
