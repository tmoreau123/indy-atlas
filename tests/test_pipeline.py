"""Offline end-to-end feed collector tests with synthetic HTTP responses and a temporary output folder."""
import contextlib
import importlib.util
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPT=Path(__file__).resolve().parents[1]/'scripts'/'sync_conditions.py'
spec=importlib.util.spec_from_file_location('sync_for_pipeline',SCRIPT)
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)

def directory():
 return mod.ET.fromstring('''<mountain_feeds version="1"><feed><name>Cannon Mountain</name><url>https://icecoast.us/mountains/cannon/feed.xml</url></feed><feed><name>Jay Peak Resort</name><url>https://icecoast.us/mountains/jay-peak-resort/feed.xml</url></feed></mountain_feeds>''')

def doc(open_count=13):
 return mod.ET.fromstring(f'<mountain_feed><trails open="{open_count}" total="97"/><lifts open="4" total="10"/><conditions><surface_conditions>Powder</surface_conditions></conditions><freshness><status>fresh</status><observed_at>2026-12-22T10:00:00Z</observed_at></freshness></mountain_feed>')

class TestPipeline(unittest.TestCase):
 def temp_root(self):
  tmp=tempfile.TemporaryDirectory()
  p=Path(tmp.name);(p/'data').mkdir()
  (p/'data/resorts.json').write_text(json.dumps([{'id':'cannon-mountain','name':'Cannon Mountain'},{'id':'jay-peak-resort','name':'Jay Peak Resort'}]))
  (p/'conditions.json').write_text(json.dumps({'schema':1,'generatedAt':'2026-12-20T00:00:00Z','reports':{
   'cannon-mountain':{'trails':{'open':5,'total':97},'freshness':'fresh'},
   'jay-peak-resort':{'trails':{'open':8,'total':76},'freshness':'fresh'}
  }}))
  return tmp,p
 def test_successful_run_produces_counts_with_provider_provenance(self):
  tmp,root=self.temp_root()
  with tmp:
   def fake_read(url,*args,**kwargs):
    return directory() if url==mod.DIR else doc(13)
   with patch.object(mod,'ROOT',root),patch.object(mod,'read',side_effect=fake_read),contextlib.redirect_stdout(io.StringIO()):mod.main()
   result=json.loads((root/'conditions.json').read_text())
   self.assertEqual(result['count'],2)
   self.assertEqual(result['successful'],2)
   self.assertEqual(result['reports']['cannon-mountain']['trails']['open'],13)
   self.assertEqual(result['reports']['cannon-mountain']['provider'],'Icecoast')
 def test_partial_failure_retains_old_row_but_marks_stale(self):
  tmp,root=self.temp_root()
  with tmp:
   def fake_read(url,*args,**kwargs):
    if url==mod.DIR:return directory()
    if url.endswith('jay-peak-resort.xml') or url.endswith('jay-peak-resort/feed.xml'):raise TimeoutError('Timed out')
    return doc(13)
   with patch.object(mod,'ROOT',root),patch.object(mod,'read',side_effect=fake_read),contextlib.redirect_stdout(io.StringIO()):mod.main()
   result=json.loads((root/'conditions.json').read_text())
   self.assertEqual(result['failed'],1)
   self.assertEqual(result['reports']['jay-peak-resort']['trails']['open'],8)
   self.assertEqual(result['reports']['jay-peak-resort']['freshness'],'stale')
 def test_total_failure_does_not_replace_last_snapshot(self):
  tmp,root=self.temp_root()
  with tmp:
   previous=(root/'conditions.json').read_bytes()
   def fake_read(url,*args,**kwargs):
    if url==mod.DIR:return directory()
    raise TimeoutError('offline')
   with patch.object(mod,'ROOT',root),patch.object(mod,'read',side_effect=fake_read),contextlib.redirect_stdout(io.StringIO()):
    with self.assertRaises(SystemExit):mod.main()
   self.assertEqual((root/'conditions.json').read_bytes(),previous)
if __name__=='__main__':unittest.main()
