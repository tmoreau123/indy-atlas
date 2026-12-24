import datetime as dt
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from association_reports import parse_page,combine
NOW=dt.datetime(2026,12,23,23,0,tzinfo=dt.timezone.utc)
class AssociationTests(unittest.TestCase):
 def test_new_hampshire(self):
  html="""<h3>Bretton Woods</h3><p>27 of 103 Trails</p><h3>Cannon Mountain</h3><p>Reopen 12/26</p><p>Last Updated: 12.23.2026 3:28pm</p><h3>King Pine</h3><p>3 of 17 Trails</p><p>2 of 6 Lifts</p><p>Conditions: Machine Groomed</p><p>Last Updated: 12.23.2026 5:25am</p><h3>Waterville Valley Resort</h3><p>Reopen 12/26</p><p>Last Updated: 12.23.2026 7:41am</p>"""
  rows=parse_page(html,"Ski NH",NOW)
  self.assertEqual(len(rows),3)
  self.assertEqual(rows["king-pine"]["trails"],{"open":3,"total":17})
  self.assertEqual(rows["king-pine"]["lifts"],{"open":2,"total":6})
  self.assertEqual(rows["king-pine"]["surface"],"Machine Groomed")
  self.assertEqual(rows["cannon-mountain"]["operational"],"Plans to reopen 12/26")
  self.assertIsNone(rows["cannon-mountain"]["trails"]["open"])
 def test_vermont_and_nordic(self):
  html="""<h4>Bolton Valley</h4><p>2 / 6 Lifts</p><p>2 / 71 Trails</p><p>2026-12-23 06:40:00</p><h4>Jay Peak</h4><p>4 / 9 Lifts</p><p>5 / 81 Trails</p><p>2026-12-23 06:40:00</p><h4>Rikert Outdoor Center</h4><p>5.3km KM Open</p><p>Trail Status: open: 6, total: 54</p><p>2026-12-23 16:20:00</p>"""
  rows=parse_page(html,"Ski Vermont",NOW)
  self.assertEqual(rows["bolton-valley-resort"]["trails"]["open"],2)
  self.assertEqual(rows["rikert-nordic-center"]["trails"],{"open":6,"total":54})
  self.assertTrue(rows["jay-peak-resort"]["observedAt"].endswith("+00:00"))
 def test_no_imaginary_status(self):
  self.assertEqual(parse_page("<h3>Cannon Mountain</h3><p>Something else</p>","Ski NH",NOW),{})
 def test_nordic_current_and_obsolete(self):
  html="""<h3>Great Glen Trails</h3><p>Reopen 12/26</p><p>Last Updated: 12.23.2026 1:13pm</p>
  <h3>Eastman Cross Country</h3><p>Opening Soon for Snow Sports</p><p>Last Updated: 03.16.2026 1:59pm</p>"""
  rows=parse_page(html,"Ski NH Nordic",NOW)
  self.assertIn("great-glen-trails-outdoor-center",rows)
  self.assertIn("reopen",rows["great-glen-trails-outdoor-center"]["operational"].lower())
  self.assertNotIn("eastman-cross-country",rows)
 def test_surface_source_timestamp_is_preserved(self):
  old={"trails":{"open":10,"total":20},"lifts":{"open":2,"total":4},
       "surface":None,"observedAt":"2026-12-23T22:00:00+00:00","provider":"Icecoast"}
  incoming={"trails":{"open":None,"total":None},"lifts":{"open":None,"total":None},
           "surface":"Packed Powder","observedAt":"2026-12-23T20:00:00+00:00",
           "provider":"SkiCentral","providerUrl":"https://www.skicentral.com/"}
  row=combine(old,incoming)
  self.assertEqual(row["trails"]["open"],10)
  self.assertEqual(row["surface"],"Packed Powder")
  self.assertEqual(row["surfaceSource"],"SkiCentral")
  self.assertEqual(row["surfaceObservedAt"],"2026-12-23T20:00:00+00:00")
 def test_unverified_counts_do_not_masquerade_as_fresh(self):
  old={"trails":{"open":None,"total":30},"lifts":{"open":None,"total":6},
       "surface":None,"observedAt":"2026-12-23T21:00:00+00:00",
       "provider":"Icecoast","freshness":"fresh"}
  newer={"trails":{"open":0,"total":None},"lifts":{"open":0,"total":None},
         "surface":"Machine Groomed","observedAt":None,"provider":"SKI NY",
         "providerUrl":"https://www.iskiny.com/mountains/snow-reports/adirondacks-region/",
         "freshness":"unavailable"}
  row=combine(old,newer)
  self.assertEqual(row["trails"]["open"],0)
  self.assertTrue(row["terrainUnverified"])
  self.assertTrue(row["surfaceUnverified"])
 def test_merge_preserves_newer_counts(self):
  old={"trails":{"open":20,"total":30},"lifts":{"open":4,"total":6},
       "surface":None,"observedAt":"2026-12-23T21:00:00+00:00",
       "provider":"Icecoast","freshness":"fresh"}
  add={"trails":{"open":10,"total":30},"lifts":{"open":3,"total":6},
       "surface":"Machine Groomed","observedAt":"2026-12-23T22:00:00+00:00",
       "provider":"Ski NH","providerUrl":"https://www.skinh.com/conditions",
       "freshness":"fresh","acceptedAt":"2026-12-23T23:00:00+00:00"}
  r=combine(old,add)
  self.assertEqual(r["trails"]["open"],10)
  self.assertEqual(r["surface"],"Machine Groomed")
  add["observedAt"]="2026-12-22T22:00:00+00:00"
  self.assertEqual(combine(old,add)["trails"]["open"],20)
