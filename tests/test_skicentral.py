import datetime as dt
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from skicentral_reports import parse_page
NOW=dt.datetime(2026,12,24,5,0,tzinfo=dt.timezone.utc)
class SkiCentralTests(unittest.TestCase):
 def test_report(self):
  html="""<a>Cannon Mountain</a><div>2180 ft vertical, 9 lifts, 98 trails</div>
  <p>Last updated 2026-12-23 15:28:00</p>
  <div>Base-Depth | Runs-Open | Percent-Open</div>
  <p>5-16\" | 15 | 15%</p><div>Primary Surface Conditions: | Machine Groomed</div>
  <p>see full report</p>
  <a>Waterville Valley</a><p>Last updated 2026-12-23 07:41:00</p>
  <p>Primary Surface Conditions: | Packed Powder</p><p>see full report</p>"""
  rows=parse_page(html,"newhampshire",NOW)
  self.assertEqual(rows["cannon-mountain"]["surface"],"Machine Groomed")
  self.assertEqual(rows["waterville-valley-resort"]["surface"],"Packed Powder")
  self.assertEqual(rows["cannon-mountain"]["freshness"],"fresh")
  self.assertIsNone(rows["cannon-mountain"]["trails"]["open"])
 def test_three_day_cutoff(self):
  html="""<a>Cannon Mountain</a><p>Last updated 2026-12-20 12:00:00</p><div>Primary Surface Conditions: | Machine Groomed</div>"""
  self.assertEqual(parse_page(html,"newhampshire",NOW),{})
 def test_old_report_rejected(self):
  html="""<a>Cannon Mountain</a><p>Last updated 2026-03-23 12:00:00</p><div>Primary Surface Conditions: | Machine Groomed</div>"""
  self.assertEqual(parse_page(html,"newhampshire",NOW),{})
 def test_unknown_name_ignored(self):
  html="""<a>Loon Mountain</a><p>Last updated 2026-12-23 12:00:00</p><div>Primary Surface Conditions: | Powder</div>"""
  self.assertEqual(parse_page(html,"newhampshire",NOW),{})
