import datetime as dt
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from ny_reports import parse_region
NOW=dt.datetime(2026,12,23,23,0,tzinfo=dt.timezone.utc)
class NYReportsTests(unittest.TestCase):
 def test_surface_and_counts(self):
  html="""<h4>Gore Mt.</h4><p>We will be closed and reopen Friday</p><h4>Current Conditions</h4>
  <p>Surface Conditions</p><p>Frozen Granular / Loose Granular</p>
  <p>Lifts Open: Day</p><p>0</p><p>Trails Open</p><p>0</p><a>View Mountain</a>
  <h4>Greek Peak Mountain Resort</h4><p>Open</p><h4>Current Conditions</h4>
  <p>Surface Conditions</p><p>Machine Groomed / Packed Powder</p>
  <p>Lifts Open: Day</p><p>2</p><p>Trails Open</p><p>8</p><a>View Mountain</a>"""
  r=parse_region(html,"https://www.iskiny.com/mountains/snow-reports/central-ny-region/",NOW)
  self.assertEqual(r["gore-mountain"]["surface"],"Frozen Granular / Loose Granular")
  self.assertEqual(r["gore-mountain"]["trails"]["open"],0)
  self.assertEqual(r["greek-peak-mountain-resort"]["trails"]["open"],8)
  self.assertEqual(r["greek-peak-mountain-resort"]["lifts"]["open"],2)
  self.assertIsNone(r["greek-peak-mountain-resort"]["observedAt"])
  self.assertEqual(r["greek-peak-mountain-resort"]["freshness"],"unavailable")
 def test_actual_public_html_inline_label_values(self):
  html="""<h4>Gore Mt.</h4><p>We will be closed Thursday</p><div>Current Conditions</div>
  <div>Surface ConditionsFrozen Granular / Loose Granular</div>
  <div>Lifts Open: Day0</div><div>Trails Open0</div><a>View Mountain</a>
  <h4>Mt. Van Hoevenberg XC</h4><div>Surface ConditionsMachine Groomed</div>
  <div>Lifts Open: Day-</div><div>Trails Open0</div><a>View Mountain</a>"""
  rows=parse_region(html,"https://www.iskiny.com/mountains/snow-reports/adirondacks-region/",NOW)
  self.assertEqual(rows["gore-mountain"]["surface"],"Frozen Granular / Loose Granular")
  self.assertEqual(rows["gore-mountain"]["trails"]["open"],0)
  self.assertEqual(rows["gore-mountain"]["lifts"]["open"],0)
  self.assertEqual(rows["mt-van-hoevenberg"]["surface"],"Machine Groomed")
  self.assertIsNone(rows["mt-van-hoevenberg"]["lifts"]["open"])
 def test_dont_infer_unrelated_resort(self):
  html="""<h4>Hunter Mt.</h4><p>Open</p><p>Trails Open</p><p>8</p><a>View Mountain</a>"""
  self.assertEqual(parse_region(html,"https://www.iskiny.com/mountains/snow-reports/catskills-region/",NOW),{})
 def test_skip_missing_fields(self):
  html="""<h4>Whiteface Mt.</h4><p>Contact us for details</p><a>View Mountain</a>"""
  self.assertEqual(parse_region(html,"https://www.iskiny.com/mountains/snow-reports/adirondacks-region/",NOW),{})
