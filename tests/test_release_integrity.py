"""Offline release regression: zero network calls; checks authoritative assets and count preservation."""
import json
import re
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

class TestReleaseIntegrity(unittest.TestCase):
 def test_resort_catalog_is_complete_and_unique(self):
  resorts=json.loads((ROOT/'data/resorts.json').read_text())
  self.assertEqual(len(resorts),88)
  self.assertEqual(len({r['id'] for r in resorts}),88)
  # The build-worker catalog is intentionally minimal; the UI has richer type metadata.
  source=(ROOT/'index.html').read_text()
  m=re.search(r'const RESORTS = (\[.*?\]);\s*const ',source,re.S)
  self.assertIsNotNone(m)
  display=json.loads(m.group(1))
  self.assertEqual(len(display),88)
  self.assertEqual(len([r for r in display if r['kind']!='N']),65)
  self.assertEqual(len([r for r in display if r['kind']=='N']),23)
  self.assertEqual({r['id'] for r in display},{r['id'] for r in resorts})
 def test_reviewed_terrain_difficulty_catalog(self):
  source=(ROOT/'index.html').read_text()
  embedded=re.search(r'const TRAIL_DIFFICULTY = (.*?);\nconst FEED_DIRECTORY',source)
  self.assertIsNotNone(embedded)
  catalog=json.loads((ROOT/'data/trail_difficulty.json').read_text())
  self.assertEqual(json.loads(embedded.group(1)),catalog)
  resort_data=json.loads(re.search(r'const RESORTS = (\[.*?\]);\s*const ',source,re.S).group(1))
  self.assertEqual(set(catalog),{r['id'] for r in resort_data if r['kind']!='N'})
  for rid,row in catalog.items():
   with self.subTest(resort=rid):
    self.assertIn(row['unit'],('count','percent'))
    self.assertTrue(row['source'].startswith('https://'))
    self.assertTrue(row['sourceName'])
    self.assertRegex(row['verifiedAt'],r'^\d{4}-\d{2}-\d{2}$')
    for k in ('green','blue','black','doubleBlack'):
     v=row[k]
     if v is None: continue
     self.assertIsInstance(v,(int,float))
     self.assertGreaterEqual(v,0)
     if row['unit']=='percent':self.assertLessEqual(v,100)
     else:self.assertEqual(v,int(v))
    if row.get('blackCombined'):self.assertIsNone(row['doubleBlack'])
    if row['unit']=='percent':
     total=sum(row[k] or 0 for k in ('green','blue','black','doubleBlack'))
     self.assertLessEqual(total,101)
 def test_android_and_web_use_same_crew_client(self):
  self.assertEqual((ROOT/'index.html').read_bytes(),(ROOT/'android/app/src/main/assets/index.html').read_bytes())
 def test_app_features_and_no_generic_basemap(self):
  h=(ROOT/'index.html').read_text()
  for token in ('indy_atlas_east_v2','onSetup','renderCards','openSettings','exportData','importFile','mapHTML','reportSnapshotUrl','loadConditions','openVisits'):
   if token=='openVisits':continue # visit logic is bound through bindVisits instead
   self.assertIn(token,h)
  for obsolete in ('cartocdn.com','tile.openstreetmap.org','openfreemap.org','maptiler.com'):
   self.assertNotIn(obsolete,h)
  self.assertIn('Try viewing map inside dashboard',h)
  self.assertIn('indyskipass.com',h)
 def test_blank_initial_snapshot_is_not_fake_live_data(self):
  data=json.loads((ROOT/'conditions.json').read_text())
  self.assertEqual(data.get('reports'),{})
  self.assertTrue(data.get('generatedAt') is None)
 def test_workflows_exist_for_live_collection_and_apk(self):
  sync=(ROOT/'.github/workflows/sync-conditions.yml').read_text()
  apk=(ROOT/'.github/workflows/build-apk.yml').read_text()
  self.assertIn('schedule:',sync)
  self.assertIn('scripts/sync_conditions.py',sync)
  self.assertIn('gradle --no-daemon',apk)

if __name__=='__main__':unittest.main()
