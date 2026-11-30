"""Offline infrastructure boundaries. Never calls AWS, Docker or model training."""
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import yaml

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'loanwise-infra/runtime'),str(ROOT/'loanwise-infra/scripts'),str(ROOT/'loanwise-backend')]
from release_bundle import FILES,FILES_BY_VERSION,CONFIGS,digest,verify_extract,settings_paths
from prepare_release import package
from prepare_context import prepare
from sdk_download import download

class InfrastructureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.bundle=Path(cls.temp.name)/'bundle.tar.gz'
        cls.result=package(cls.bundle,'controlled-fixture')
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def test_release_contains_only_model_and_aggregates(self):
        with tarfile.open(self.bundle) as archive:
            self.assertEqual(set(archive.getnames()),set(FILES)|{'manifest.json'})
            self.assertFalse(any('data/' in name or 'ids.csv' in name for name in archive.getnames()))
        with tempfile.TemporaryDirectory() as tmp:
            root=verify_extract(self.bundle,self.result['bundle_sha256'],'controlled-fixture',Path(tmp)/'release')
            self.assertEqual(digest(root/'models/cleaned_v1/random_forest.joblib'),json.loads((root/'models/cleaned_v1/final_selection.json').read_text())['artifact_sha256'])

    def test_tamper_or_wrong_release_rejected_before_loading(self):
        for sha,release in [('0'*64,'controlled-fixture'),(self.result['bundle_sha256'],'wrong-release')]:
            with tempfile.TemporaryDirectory() as tmp,self.assertRaises(ValueError):
                verify_extract(self.bundle,sha,release,Path(tmp)/'release')

    def test_archive_traversal_symlink_and_duplicates_rejected(self):
        for name,kind in [('../escape','file'),('models/random_forest.joblib','link'),('manifest.json','file')]:
            with tempfile.TemporaryDirectory() as tmp:
                target=Path(tmp)/'bad.tar.gz'
                with tarfile.open(self.bundle) as original,tarfile.open(target,'w:gz') as archive:
                    for member in original.getmembers():archive.addfile(member,original.extractfile(member))
                    member=tarfile.TarInfo(name)
                    if kind=='link':member.type=tarfile.SYMTYPE;member.linkname='/etc/passwd';archive.addfile(member)
                    else:member.size=1;archive.addfile(member,io.BytesIO(b'x'))
                with self.assertRaises(ValueError):verify_extract(target,digest(target),'controlled-fixture',Path(tmp)/'release')

    def test_context_excludes_private_resources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'context';prepare(root)
            files=[str(p.relative_to(root)) for p in root.rglob('*') if p.is_file()]
            self.assertTrue(files)
            self.assertFalse(any(name.startswith(('data/','models/','reports/','.venv/')) or name.endswith('.env') for name in files))
            self.assertTrue((root/'loanwise-infra/Dockerfile.dockerignore').is_file())

    def test_sdk_gets_exact_object_version_and_fails_unversioned(self):
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as tmp:
            s3=Mock();s3.get_object.return_value={'VersionId':'pinned','ContentLength':3,'Body':io.BytesIO(b'abc')}
            download(s3,'private-fixture','controlled-fixture','pinned',Path(tmp)/'bundle')
            s3.get_object.assert_called_once_with(Bucket='private-fixture',Key='releases/controlled-fixture/bundle.tar.gz',VersionId='pinned')
            for version in ['', 'null']:
                with self.assertRaises(ValueError):download(s3,'private-fixture','controlled-fixture',version,Path(tmp)/'unused')

    def test_cloud_entrypoint_rejects_local_bypass(self):
        with patch.dict(os.environ,{'LOANWISE_ENV':'development','LOANWISE_AUTH_MODE':'local-development'}),patch('subprocess.run') as run:
            with self.assertRaises(RuntimeError):
                self.load_handler()
            run.assert_not_called()

    def load_handler(self):
        spec=importlib.util.spec_from_file_location('fixture_lambda_handler',ROOT/'loanwise-infra/runtime/lambda_handler.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module.handler

    def test_cold_start_loads_once_and_health_is_minimal(self):
        import joblib
        env={'LOANWISE_ENV':'production','LOANWISE_AUTH_MODE':'cognito',
             'LOANWISE_COGNITO_ISSUER':'https://cognito-idp.eu-west-1.amazonaws.com/eu-west-1_Fixture',
             'LOANWISE_COGNITO_CLIENT_ID':'fixtureclient','LOANWISE_FRONTEND_ORIGINS':'https://fixture.example',
             'LOANWISE_MODEL_VERSION':'cleaned_v1','LOANWISE_RELEASE_ID':'controlled-fixture','LOANWISE_BUNDLE_SHA256':self.result['bundle_sha256']}
        def fixture_fetch(args,**kwargs):shutil.copyfile(self.bundle,args[-1])
        def event(path):
            return {'version':'2.0','rawPath':path,'rawQueryString':'','headers':{'host':'fixture.example'},'requestContext':{'http':{'method':'GET','path':path,'sourceIp':'192.0.2.1','protocol':'HTTP/1.1'},'stage':'$default','requestId':'fixture'},'isBase64Encoded':False}
        with patch.dict(os.environ,env),patch('subprocess.run',side_effect=fixture_fetch) as fetch,patch('joblib.load',wraps=joblib.load) as load:
            handler=self.load_handler()
            for _ in range(2):
                response=handler(event('/health'),None)
                self.assertEqual(response['statusCode'],200)
                self.assertEqual(json.loads(response['body']),{'api':{'available':True}})
            self.assertEqual(handler(event('/dashboard'),None)['statusCode'],401)
            self.assertEqual(load.call_count,1);self.assertEqual(fetch.call_count,1)

    def test_spa_rewrites_only_known_frontend_routes(self):
        template=yaml.safe_load((ROOT/'loanwise-infra/templates/04-frontend.yaml').read_text())
        resources=template['Resources'];config=resources['Distribution']['Properties']['DistributionConfig']
        self.assertNotIn('CustomErrorResponses',config)
        code=resources['RouteRewrite']['Properties']['FunctionCode']
        script=code+"\nfor (const [uri,expected] of [['/dashboard','/index.html'],['/dashboard/','/index.html'],['/auth/callback','/index.html'],['/api/missing','/api/missing'],['/assets/missing.js','/assets/missing.js'],['/unknown','/unknown']]) { if(handler({request:{method:'GET',uri}}).uri!==expected) throw Error(uri) }"
        subprocess.run(['node','--input-type=commonjs','-e',script],check=True)

    def test_numbered_cognito_preserves_existing_design(self):
        self.assertEqual((ROOT/'loanwise-infra/templates/05-cognito.yaml').read_bytes(),(ROOT/'loanwise-infra/templates/cognito.yaml').read_bytes())

    def test_source_zip_exact_allowlist_no_private_globbing(self):
        import zipfile
        from package_source import package as source_package
        from source_files import SOURCE_FILES
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/'source.zip';source_package(output)
            with zipfile.ZipFile(output) as archive:
                self.assertEqual(set(archive.namelist()),set(SOURCE_FILES))
                self.assertIn('loanwise-backend/loanwise/cleaned_modeling.py',archive.namelist())
                self.assertIn('loanwise-backend/loanwise/cleaning_rules_v1.json',archive.namelist())
                self.assertFalse(any(name.startswith(('data/','models/','reports/','config/')) or name.endswith(('.env','.joblib')) for name in archive.namelist()))

    def test_wrong_model_version_fails_before_deserialization(self):
        import joblib
        with tempfile.TemporaryDirectory() as tmp,patch('joblib.load') as loaded:
            with self.assertRaises(ValueError):verify_extract(self.bundle,self.result['bundle_sha256'],'controlled-fixture',Path(tmp)/'release','original')
            loaded.assert_not_called()

    def test_original_rollback_bundle_and_active_settings_are_explicit(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle=Path(tmp)/'original.tar.gz';result=package(bundle,'rollback-fixture','original')
            root=verify_extract(bundle,result['bundle_sha256'],'rollback-fixture',Path(tmp)/'release','original')
            self.assertFalse((root/'models/cleaned_v1/random_forest.joblib').exists())
            config=settings_paths(root,'original')
            self.assertEqual(Path(config['LOANWISE_ACTIVE_MODEL_CONFIG']),(root/'config/original_model.json').resolve())
            with self.assertRaises(ValueError):settings_paths(root,'cleaned_v1')

    def test_cleaned_bundle_bindings_reject_hash_consistent_wrong_config(self):
        # Rebuild an internally consistent outer manifest after changing threshold:
        # a pinned outer archive alone must not permit an unsupported selection.
        with tempfile.TemporaryDirectory() as tmp:
            bundle=Path(tmp)/'bad.tar.gz'
            with tarfile.open(self.bundle) as source:
                contents={member.name:source.extractfile(member).read() for member in source.getmembers()}
            config=json.loads(contents['config/active_model.json']);config['threshold']=.4
            contents['config/active_model.json']=json.dumps(config).encode()
            manifest=json.loads(contents['manifest.json']);manifest['files']['config/active_model.json']=hashlib.sha256(contents['config/active_model.json']).hexdigest()
            contents['manifest.json']=json.dumps(manifest).encode()
            with tarfile.open(bundle,'w:gz') as target:
                for name,data in contents.items():
                    member=tarfile.TarInfo(name);member.size=len(data);target.addfile(member,io.BytesIO(data))
            with self.assertRaises(ValueError):verify_extract(bundle,digest(bundle),'controlled-fixture',Path(tmp)/'release')

    def test_both_extracted_releases_in_isolated_packaged_source(self):
        # Separate subprocess imports ONLY generated allowlisted source. It cannot
        # accidentally resolve missing frozen modules from the workspace backend.
        with tempfile.TemporaryDirectory() as tmp:
            context=Path(tmp)/'context';prepare(context)
            for version in ['cleaned_v1','original']:
                bundle=Path(tmp)/(version+'.tar.gz');result=package(bundle,'offline-'+version,version)
                program="""import json,sys
from smoke_release import smoke_release
print(json.dumps(smoke_release(*sys.argv[1:5],examples=sys.argv[5])))
"""
                env={key:os.environ[key] for key in os.environ if not key.startswith(('LOANWISE_','AWS_','VITE_'))}
                env['PYTHONPATH']=str(context/'loanwise-backend')+os.pathsep+str(context/'loanwise-infra/runtime')
                env['MPLCONFIGDIR']='/private/tmp/loanwise-matplotlib'
                command=[sys.executable,'-c',program,str(bundle),result['bundle_sha256'],'offline-'+version,version,str(context/'loanwise-backend/examples')]
                completed=subprocess.run(command,env=env,cwd=context,capture_output=True,text=True,check=True)
                summary=json.loads(completed.stdout)
                self.assertEqual(summary['model_version'],version)
                self.assertTrue(summary['saved_metrics_match'])
                self.assertEqual([row['review_flag'] for row in summary['synthetic_cases']],[True,False])

if __name__=='__main__':unittest.main()
