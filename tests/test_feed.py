"""Offline parser regression tests. Synthetic samples only; not proof of a live Icecoast feed."""
import importlib.util
import unittest
from pathlib import Path

SCRIPT=Path(__file__).resolve().parents[1]/'scripts'/'sync_conditions.py'
spec=importlib.util.spec_from_file_location('sync_conditions',SCRIPT)
feed=importlib.util.module_from_spec(spec)
spec.loader.exec_module(feed)

GOOD='''<?xml version="1.0"?><mountain_feed><name>Example Mountain</name>
<trails open="13" total="47"/><lifts><open>3</open><total>5</total></lifts>
<conditions><operational_status>open</operational_status><surface_conditions>Packed powder</surface_conditions><snowfall unit="in" period="24h">5.2</snowfall><base_depth unit="in">24</base_depth></conditions>
<freshness><status>fresh</status><observed_at>2026-12-22T09:30:00Z</observed_at></freshness></mountain_feed>'''

class TestFeed(unittest.TestCase):
    def test_valid_counts_units_and_timestamp(self):
        xml=feed.ET.fromstring(GOOD)
        v=feed.parse_feed(xml)
        self.assertEqual(v['trails'],{'open':13,'total':47})
        self.assertEqual(v['lifts'],{'open':3,'total':5})
        self.assertEqual(v['surface'],'Packed powder')
        self.assertEqual(v['snowfall'],5.2)
        self.assertEqual(v['snowfallPeriod'],'24h')
        self.assertEqual(v['observedAt'],'2026-12-22T09:30:00Z')

    def test_missing_values_remain_unknown_not_closed(self):
        v=feed.parse_feed(feed.ET.fromstring('<mountain_feed><trails total="24"/></mountain_feed>'))
        self.assertIsNone(v['trails']['open'])
        self.assertEqual(v['trails']['total'],24)
        self.assertIsNone(v['lifts']['open'])
        self.assertIsNone(v['surface'])

    def test_inconsistent_open_count_is_unknown(self):
        v=feed.parse_feed(feed.ET.fromstring('<mountain_feed><trails total="10" open="44"/></mountain_feed>'))
        self.assertIsNone(v['trails']['open'])

    def test_name_match_is_conservative(self):
        items=[{'name':'Ragged Mountain','slug':'ragged-mountain'}, {'name':'Black Mountain of Maine','slug':'black-mountain-of-maine'}, {'name':'Black Mountain Ski Area','slug':'black-mountain-ski-area'}]
        self.assertEqual(feed.locate({'id':'ragged-mountain','name':'Ragged Mountain Resort'},items)['slug'],'ragged-mountain')
        self.assertIsNone(feed.locate({'id':'other','name':'Black Mountain'},items))

    def test_reject_unexpected_document(self):
        with self.assertRaisesRegex(ValueError,'Unexpected'):
            feed.parse_feed(feed.ET.fromstring('<html/>'))

if __name__=='__main__': unittest.main()
