"""Test new self-publishing workflow and its refusal to present empty snapshots as live."""
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('build_site',ROOT/'scripts'/'build_site.py')
site=importlib.util.module_from_spec(spec)
spec.loader.exec_module(site)

class TestAutoPublish(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory()
  self.addCleanup(self.tmp.cleanup)
  self.root=Path(self.tmp.name)
  self.root.joinpath('icons').mkdir()
  for f in ('index.html','manifest.webmanifest','sw.js','.nojekyll'):
   self.root.joinpath(f).write_text('test')
  self.root.joinpath('icons','icon-192.png').write_bytes(b'png')
  site.ROOT=self.root
 def write(self,reports,stamp=None):
  import datetime as dt
  stamp=stamp or dt.datetime.now(dt.timezone.utc).isoformat()
  self.root.joinpath('conditions.json').write_text(json.dumps({'schema':1,'generatedAt':stamp,'reports':reports,'coverage':{}}))
 def test_success_packages_same_origin_json_for_pages(self):
  self.write({'cannon-mountain':{'trails':{'open':25,'total':97}}})
  site.main()
  self.assertEqual(json.loads((self.root/'_site/conditions.json').read_text())['reports']['cannon-mountain']['trails']['open'],25)
  self.assertEqual((self.root/'_site/index.html').read_text(),'test')
 def test_zero_actionable_data_does_not_deploy(self):
  self.write({'cannon-mountain':{'trails':{'open':None},'lifts':{'open':None}}})
  with self.assertRaisesRegex(ValueError,'no reported mountain conditions'):site.main()
  self.assertFalse((self.root/'_site').exists())
 def test_expired_snapshot_does_not_deploy(self):
  self.write({'cannon-mountain':{'surface':'Packed powder'}},'2026-01-01T00:00:00+00:00')
  with self.assertRaisesRegex(ValueError,'older than'):site.main()
  self.assertFalse((self.root/'_site').exists())
 def test_workflow_automatically_collects_and_deploys(self):
  wf=(ROOT/'.github/workflows/sync-conditions.yml').read_text()
  for expected in ('schedule:', 'push:', 'scripts/sync_conditions.py','scripts/build_site.py', 'actions/deploy-pages@v4', 'actions/upload-pages-artifact@v3', 'permissions:', 'pages: write'):
   self.assertIn(expected,wf)
  self.assertNotIn('git push',wf)
 def test_android_remote_conditions_injection_and_local_backup(self):
  main=(ROOT/'android/app/src/main/java/com/indyatlas/east/MainActivity.java').read_text()
  build=(ROOT/'android/app/build.gradle').read_text()
  wf=(ROOT/'.github/workflows/build-apk.yml').read_text()
  self.assertIn('BuildConfig.REPORTS_URL',main)
  self.assertIn('conditions.json',main)
  self.assertIn('getAssets().open(name)',main)
  self.assertIn('buildConfigField',build)
  self.assertIn('INDY_ATLAS_CONDITIONS_URL',wf)

if __name__=='__main__':unittest.main()
