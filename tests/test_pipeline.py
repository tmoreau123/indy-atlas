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
 def test_two_collections_preserve_peak_in_snapshot(self):
  tmp,root=self.temp_root()
  blocked={name:None for name in ('association_reports','ny_reports','skicentral_reports')}
  with tmp, patch.dict('sys.modules',blocked), patch.object(mod,'ROOT',root), contextlib.redirect_stdout(io.StringIO()):
   for n in [31,0]:
    def fake_read(url,*args,**kwargs):
     if url==mod.DIR:return directory()
     xml=doc(n)
     xml.find('freshness/observed_at').text=mod.dt.datetime.now(mod.dt.timezone.utc).isoformat()
     return xml
    with patch.object(mod,'read',side_effect=fake_read):mod.main()
    row=json.loads((root/'conditions.json').read_text())['reports']['cannon-mountain']
    self.assertEqual(row['trails']['open'],n)
    self.assertEqual(row['dailyTrailHigh']['open'],31)

 def test_daily_high_survives_closing_and_resets_at_eastern_midnight(self):
  now=mod.dt.datetime.fromisoformat('2026-12-27T02:00:00Z')
  def report(n,stamp,**extra):
   return dict({'trails':{'open':n,'total':97},'observedAt':stamp,'freshness':'fresh','provider':'Test'},**extra)
  noon=report(31,'2026-12-26T12:00:00-05:00')
  closing=report(0,'2026-12-26T16:00:00-05:00')
  peak=mod.daily_trail_high({},[noon,closing],now)
  self.assertEqual(peak['open'],31)
  self.assertEqual(peak['observedAt'],noon['observedAt'])
  old={'dailyTrailHigh':peak}
  for rows in ([],[closing],[report(9,'2026-12-26T19:00:00-05:00')]):
   self.assertEqual(mod.daily_trail_high(old,rows,now),peak)
  self.assertEqual(mod.daily_trail_high(old,[report(40,'2026-12-27T01:00:00Z')],now)['open'],40)
  self.assertIsNone(mod.daily_trail_high(old,[closing],now+mod.dt.timedelta(hours=3)))
  self.assertEqual(closing['trails']['open'],0)
  self.assertIsNone(mod.daily_trail_high({},[closing,report(11,None),report(33,'invalid'),
   report(7,'2026-12-27T03:00:00Z'),report(99,noon['observedAt']),
   dict(noon,freshness='stale'),dict(noon,terrainUnverified=True)],now))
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
