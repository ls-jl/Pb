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
import collections
import json
import unittest
import license_headers as h


class NativeReview(unittest.TestCase):
    def test_exact_review(self):
        root=h.ROOT
        review=json.loads((root/'docs/licensing/native-bsd-review.json').read_bytes())
        survey=json.loads((root/'docs/licensing/chromium-attribution.json').read_bytes())
        self.assertEqual(review['baseline'],'646dd8460cd7d3fa0bf09d1fd8d20978fd74755f')
        self.assertEqual(collections.Counter(row['basis'] for row in review['files'].values()),
                         dict(feed=7,download=4,canvas=2,endpoint=2,catalog=2,startup=2))
        for path,row in review['files'].items():
            historical=survey['files'][path]
            self.assertEqual(historical['header'],'H3')
            self.assertEqual(historical['group'],'chromium-bsd-review')
            self.assertFalse(historical['snapshot'])
            self.assertIsNone(historical['longest_match'])
            self.assertEqual(historical['introduced'],row['introduced'])
            self.assertEqual(historical['sha256'],row['before'])
            self.assertTrue((root/review['evidence'][row['basis']]).is_file())
            original=(survey['headers']['H3']+'\n').encode()
            actual=(root/path).read_bytes()
            current=h.header(path).encode()
            self.assertTrue(actual.startswith(current))
            old=original+actual[len(current):]
            self.assertEqual(h.sha(old),historical['sha256'],path)
            self.assertEqual(h.native_header_change(path,old)[0],actual)
            self.assertEqual(h.native_header_change(path,actual)[0],actual)
            with self.assertRaises(ValueError):
                h.native_header_change(path,actual+b'// new code\n')

    def test_followup(self):
        review = h.bsd_followup()
        survey = json.loads((h.ROOT/'docs/licensing/chromium-attribution.json').read_bytes())
        self.assertEqual(review['chromium'], survey['chromium']['revision'])
        self.assertEqual([len(review[k]) for k in ('files','derived','held')], [30,4,156])
        previous = json.loads((h.ROOT/'docs/licensing/native-bsd-review.json').read_bytes())['files']
        expected = {p for p,v in survey['files'].items() if v['group']=='chromium-bsd-review'}
        import capsule_origin
        self.assertEqual(set(review['files']) | set(review['derived']) | set(review['held']),
                         expected - set(previous) - capsule_origin.PATHS)
        for name, row in review['derived'].items():
            source = survey['files'][name]
            self.assertEqual(row['sha256'], source['sha256'])
            self.assertEqual({k:row[k] for k in source['longest_match']}, source['longest_match'])
        for name, row in review['files'].items():
            source = survey['files'][name]
            self.assertEqual(source['header'], row['header'])
            self.assertEqual(source['introduced'], row['introduced'])
            self.assertEqual(source['snapshot'], bool(row.get('legacy_blob')))
            self.assertIsNone(source['longest_match'])
            data = (h.ROOT/name).read_bytes()
            notice = h.header(name).encode()
            self.assertTrue(data.startswith(notice))
            original = (survey['headers'][row['header']]+'\n').encode()+data[len(notice):]
            self.assertEqual(h.sha(original), source['sha256'], name)
            self.assertEqual(h.native_header_change(name,original)[0], data)
            with self.assertRaises(ValueError):
                h.native_header_change(name,data+b' ')

    def test_snapshot_boundary(self):
        review = h.snapshot_review()
        survey = json.loads((h.ROOT/'docs/licensing/chromium-attribution.json').read_bytes())
        expected = {p for p,v in h.bsd_followup()['held'].items() if v=='snapshot'}
        self.assertEqual([len(review[k]) for k in ('files','mixed','held')], [28,19,52])
        self.assertEqual(set(review['files']) | set(review['mixed']) | set(review['held']), expected)
        later = h.extension_review()
        eligible = {p for p, row in review['held'].items() if row['reason'] in ('extension','fixture')}
        self.assertEqual([len(later[k]) for k in ('files','mixed','held')], [9,16,12])
        self.assertEqual(set(later['files']) | set(later['mixed']) | set(later['held']), eligible)
        self.assertEqual(later['chromium'], review['chromium'])
        for name in expected:
            source = survey['files'][name]
            batch = later if name in eligible else review
            kind = next(k for k in ('files','mixed','held') if name in batch[k])
            row = batch[kind][name]
            self.assertEqual(row['snapshot'], source['introduced'])
            self.assertEqual(row['before'], source['sha256'])
            self.assertEqual(row['header'], source['header'])
            data = (h.ROOT/name).read_bytes()
            old = (survey['headers'][row['header']]+'\n').encode()
            if kind == 'held':
                self.assertEqual(h.sha(data), row['before'])
                continue
            if kind == 'mixed':
                prefix = old + h.scoped_notice(name, row)
                self.assertNotIn(b'SPDX-License-Identifier:', data)
                with self.assertRaises(ValueError):
                    h.convert(name, data, 'pb-original')
            else:
                prefix = h.header(name).encode()
            self.assertTrue(data.startswith(prefix), name)
            raw = old + data[len(prefix):]
            self.assertEqual(h.sha(raw), row['before'], name)
            for label, evidence in row.get('symbols', {}).items():
                line = raw.splitlines()[evidence['line']-1]
                if name in eligible:
                    self.assertEqual(h.sha(line), evidence['line_sha256'])
                    self.assertFalse(line.lstrip().startswith(b'#'))
                    if not label.startswith('main:'):
                        self.assertIn(label.split('::')[-1].encode(), line)
                else:
                    self.assertIn(label.encode(), line)
            for original in (raw, data):
                self.assertEqual(h.check_file(name, h.reviewed()[name], original), data)

    def test_other_bsd_files_unchanged(self):
        survey=json.loads((h.ROOT/'docs/licensing/chromium-attribution.json').read_bytes())
        import capsule_origin
        retained=set(survey['files'])-set(h.native_review())-capsule_origin.PATHS
        retained -= set(h.scoped_review())
        self.assertEqual(len(retained),98)
        for path in retained:
            self.assertEqual(h.sha((h.ROOT/path).read_bytes()),survey['files'][path]['sha256'],path)


if __name__=='__main__':unittest.main()
