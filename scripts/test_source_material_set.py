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
import copy,hashlib,io,json,subprocess,tarfile,tempfile,zipfile
from pathlib import Path
import unittest
import verify_source_material_set as v
import verify_browser_source_closure as c


class Materials(unittest.TestCase):
    def test_filtered_archive_policy(self):
        root=Path(__file__).resolve().parents[1]
        files=json.loads((root/'docs/licensing/project-scope.json').read_bytes())['files']
        review={n:r['before'] for n,r in files.items() if r['scope']=='external'}
        tool=files[v.RETAINED]
        runtime={'platform':{'build':{'inputs':{v.RETAINED:tool['after']}}}}
        self.assertEqual(v.DRM_VERSIONS,{tool['before'],tool['after']})
        self.assertEqual(v.sha(root/v.RETAINED),tool['after'])
        contract={'source_inputs':{'LICENSE':v.sha(root/'LICENSE')}}
        omitted=v.exclusions(review,contract,runtime)
        self.assertEqual(len(omitted),17)
        self.assertNotIn(v.RETAINED,omitted)
        self.assertEqual(v.selected_inputs(contract,runtime),
                         {**contract['source_inputs'],v.RETAINED:tool['after']})
        with self.assertRaises(ValueError):
            v.selected_inputs({'source_inputs':{v.RETAINED:'0'*64}},runtime)
        with self.assertRaises(ValueError):v.exclusions(dict(review,extra='changed'),contract,runtime)
        with self.assertRaises(ValueError):v.exclusions(review,contract,{'platform':{'build':{'inputs':{}}}})
        for name,pin in omitted.items():
            with self.assertRaises(ValueError):v.exclusions(review,{'source_inputs':{name:pin}},runtime)
            with self.assertRaises(ValueError):v.exclusions(review,contract,dict(runtime,inputs=[pin]))
            with self.assertRaises(ValueError):v.exclusions(review,contract,dict(runtime,source='/old/'+name))

        revision='a'*40
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp)
            archive=work/'snapshot.zst'
            def write(rows):
                data=io.BytesIO()
                with tarfile.open(fileobj=data,mode='w',pax_headers={'comment':revision}) as t:
                    for name in rows:
                        raw=(root/rows[name]).read_bytes()
                        item=tarfile.TarInfo('project/'+name)
                        item.size=len(raw);t.addfile(item,io.BytesIO(raw))
                archive.write_bytes(subprocess.check_output(['zstd','-qc'],input=data.getvalue()))
            sources={n:n for n in ('LICENSE',v.RETAINED,'README.md')}
            write(sources)
            tree=v.archive_tree(archive,omitted,revision)
            policy=dict(project_revision=revision,amr_sha256='b'*64,omitted=omitted,
                        retained={v.RETAINED:tool['after']},files=len(tree),tree_sha256=v.fingerprint(tree))
            (work/v.SELECTION).write_text(json.dumps(policy))
            def check():
                return v.verify_selection(work,archive,contract,runtime,revision,'b'*64)
            self.assertEqual(check(),omitted)
            runtime['platform']['build']['inputs'][v.RETAINED]=tool['before']
            with self.assertRaisesRegex(ValueError,'Wrong project selection'):check()
            runtime['platform']['build']['inputs'][v.RETAINED]=tool['after']
            for name in sources:
                write({k:k for k in sources if k!=name})
                with self.assertRaises(ValueError):check()
            blocked=next(iter(omitted))
            for name,origin in [(blocked,'README.md'),('renamed',blocked)]:
                write({**sources,name:origin})
                with self.assertRaisesRegex(ValueError,'Excluded material'):check()
                with self.assertRaisesRegex(ValueError,'Excluded material'):
                    v.project_inputs(archive,{},omitted=omitted,nested=True)

    def test_excluded_fixture_copies_and_launch_inputs(self):
        import verify_public_archive as policy
        root=Path(__file__).resolve().parents[1]
        path='chromium/tests/fixtures/webgl-scene.js'
        tool=(root/v.RETAINED).read_bytes()
        for name,value in [(path,b'changed'),('renamed.js',(root/path).read_bytes()),
                           (v.RETAINED,b'changed'),('dump.c',tool),('old-dump.c',tool[-4285:]),
                           ('assets/browser-launch-contract.json',
                            json.dumps({'source_inputs':{path:'unverified'}}).encode())]:
            with zipfile.ZipFile(io.BytesIO(),'w') as z:
                z.writestr(name,value)
                with self.assertRaisesRegex(ValueError,'External'):
                    policy.verify_external_boundaries(z,policy.inventory(z))

    def test_snapshot_selection(self):
        data=dict(project_revision='b'*40,files={'project-bbbbbbbb.tar.zst':{}})
        self.assertEqual(v.project_archive(data),'project-bbbbbbbb.tar.zst')
        for rev in ('b'*8,'../outside','c'*40):
            with self.assertRaises(ValueError):v.project_archive(dict(data,project_revision=rev))
        data['files']['project-cccccccc.tar.zst']={}
        with self.assertRaises(ValueError):v.project_archive(data)

    def test_relink_chain(self):
        rows={}
        for key, changed in [('original',False),('modified',True)]:
            digest=('b' if changed else 'a')*64
            rows[key]=dict(new_amr_sha256='c'*64,kit_origin_amr='d'*64,
                           actual_sha256=digest,matches_new_browser=not changed,
                           replay=dict(amr_sha256='d'*64,objects=283,modified_source_allowed=changed,
                                       matches_original=not changed,pen_browser_sha256=digest))
        v.verify_replays(rows,'c'*64,'a'*64)
        for field,value in [('amr_sha256','f'*64),('objects',0),('modified_source_allowed',False),
                            ('matches_original',True),('pen_browser_sha256','e'*64)]:
            bad=copy.deepcopy(rows)
            bad['modified']['replay'][field]=value
            with self.assertRaises(ValueError):v.verify_replays(bad,'c'*64,'a'*64)

    def test_mali_scope(self):
        root=Path(__file__).resolve().parents[1]
        legal='assets/pb-legal/'
        files={}
        inputs={}
        def add(path,dst):
            files[dst]=(root/path).read_bytes()
            inputs[path]=hashlib.sha256(files[dst]).hexdigest()
        vendor=v.PREFIX+'share/licenses/mali/'
        for path in ('source.json','END_USER_LICENCE_AGREEMENT.txt','upstream-copyright'):
            add('licenses/mali/'+path,vendor+path)
        for path in ('LICENSE','LICENSES/Pb-Mali-Linking-Exception-1.0.txt'):
            add(path,legal+path)
        notice='licenses/frontend/NOTICE.txt'
        add(notice,legal+'texts/'+v.sha(root/notice)+'.txt')
        files[legal+'index.json']=json.dumps(dict(entries=[dict(sha256=h) for h in inputs.values()]))
        files['manifest.json']=json.dumps(dict(props=dict(browser_distribution_target='mali-only')))
        runtime=dict(distribution_variant='gpu-private',mpp_backend='direct',
                     runtime_features=dict(packaged_mali=True,experimental_mpp_plugin=False),
                     mali_redistribution=dict(source=json.loads(files[vendor+'source.json']),
                         grant='conditional-redistribution',kernel_modules_covered=False,
                         whole_runtime_release_accepted=False))
        def check(overrides):
            with zipfile.ZipFile(io.BytesIO(),'w') as z:
                for k,data in {**files,**overrides}.items():z.writestr(k,data)
                v.verify_gpu_notices(z,runtime,inputs)
        check({})
        for key,value in [('manifest.json','{"props":{"browser_distribution_target":"generic"}}'),
                          (vendor+'upstream-copyright','wrong'),(vendor+'END_USER_LICENCE_AGREEMENT.txt',''),
                          (legal+'LICENSE','changed'),('plugins/libv4l-rkmpp.so.1','legacy')]:
            with self.assertRaises(ValueError):check({key:value})

    def test_path_and_inventory_are_exact(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/'source').write_bytes(b'code')
            self.assertEqual(set(v.inventory(root)),{'source'})
            for name in ('../outside','/etc/passwd'):
                with self.assertRaises(ValueError):v.member(root,name)
            (root/'alias').symlink_to('source')
            with self.assertRaises(ValueError):v.inventory(root)

    def test_project_contract_must_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'source.zst'
            with file.open('wb') as f:
                p=subprocess.Popen(['zstd','-q','-c'],stdin=subprocess.PIPE,stdout=f)
                with tarfile.open(fileobj=p.stdin,mode='w|') as t:
                    r=tarfile.TarInfo('project/code');r.size=4;t.addfile(r,io.BytesIO(b'code'))
                p.stdin.close();self.assertEqual(p.wait(),0)
            v.project_inputs(file,{'code':hashlib.sha256(b'code').hexdigest()})
            with self.assertRaises(ValueError):
                v.project_inputs(file,{'code':hashlib.sha256(b'code').hexdigest()},'f'*40)
            with self.assertRaises(ValueError):v.project_inputs(file,{'code':'0'*64})
            with self.assertRaises(ValueError):v.project_inputs(file,{'missing':'0'*64})

    def test_aliases_cannot_escape_or_loop(self):
        with self.assertRaises(ValueError):c.resolve({'a':dict(link='../outside')},'a')
        with self.assertRaises(ValueError):c.resolve({'a':dict(link='b'),'b':dict(link='a')},'a')
        self.assertEqual(c.resolve({'a':dict(link='b'),'b':dict(sha256='hash')},'a'),dict(sha256='hash'))


if __name__=='__main__':unittest.main()
