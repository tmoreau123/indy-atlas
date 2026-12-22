"""Real Chromium end-to-end smoke/regression tests with synthetic API fixtures.
Does not assert success of external provider network calls or compiled Android APK.
"""
import datetime as dt
import functools
import http.server
import json
import os
import threading
import unittest
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
REPORT={
 'trails':{'open':13,'total':97},'lifts':{'open':4,'total':9},
 'surface':'Packed powder','snowConditions':'Groomed',
 'freshness':'fresh','observedAt':dt.datetime.now(dt.timezone.utc).isoformat(),
 'provider':'Icecoast','providerUrl':'https://icecoast.us/mountains/cannon'
}
GOOD_SNAPSHOT={'schema':1,'generatedAt':dt.datetime.now(dt.timezone.utc).isoformat(),
 'source':'Synthetic fixture (test only)','reports':{'cannon-mountain':REPORT}}

class QuietServer(http.server.SimpleHTTPRequestHandler):
 def log_message(self,*args):pass

class BrowserTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  handler=functools.partial(QuietServer,directory=str(ROOT))
  cls.server=http.server.ThreadingHTTPServer(('127.0.0.1',0),handler)
  cls.port=cls.server.server_address[1]
  cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True)
  cls.thread.start()
  cls.pw=sync_playwright().start()
  cls.browser=cls.pw.chromium.launch(headless=True,**({'executable_path':os.environ['CHROMIUM_PATH']} if os.environ.get('CHROMIUM_PATH') else {}),args=['--no-sandbox','--disable-dev-shm-usage'])
  # This container may enforce an enterprise URLBlocklist preventing any navigation.
  # A blocked browser is an unverified test, never a pass.
  probe=cls.browser.new_page()
  try:
   probe.goto('data:text/html,<h1>probe</h1>',timeout=8000)
  except Exception as exc:
   probe.close()
   cls.browser.close();cls.pw.stop();cls.server.shutdown();cls.server.server_close()
   raise unittest.SkipTest('Chromium navigation restricted by host policy: '+str(exc).split('\n')[0])
  else:
   probe.close()
 @classmethod
 def tearDownClass(cls):
  cls.browser.close();cls.pw.stop();cls.server.shutdown();cls.server.server_close()
 def newpage(self,snapshot=GOOD_SNAPSHOT,viewport={'width':1370,'height':930}):
  context=self.browser.new_context(viewport=viewport,accept_downloads=True)
  page=context.new_page();errors=[]
  page.on('pageerror',lambda e:errors.append(str(e)))
  def route(req):
   if req.request.url.endswith('/conditions.json') or '/conditions.json?' in req.request.url:
    req.fulfill(status=200,content_type='application/json',body=json.dumps(snapshot or {'schema':1,'generatedAt':None,'reports':{}}))
   else: req.abort()
  page.route('**/conditions.json*',route)
  page.route('https://api.icecoast.us/**',lambda req:req.abort())
  page.route('https://api.open-meteo.com/**',lambda req:req.abort())
  page.goto(f'http://127.0.0.1:{self.port}/index.html',wait_until='domcontentloaded')
  return page,context,errors
 def setup(self,page,people):
  page.locator('#crewName').fill('East test crew')
  page.locator('#firstName').fill(people[0])
  page.locator('#memberCount').select_option(str(len(people)))
  for i,name in enumerate(people[1:]):page.locator('[data-name]').nth(i).fill(name)
  page.locator('#createBtn').click()
  page.locator('#cardGrid .resort-card').first.wait_for(timeout=7000)

 def test_four_person_setup_and_auto_snapshot_map_and_persistence(self):
  page,ctx,errors=self.newpage()
  try:
   self.setup(page,['Skier A','Skier B','Skier C','Skier D'])
   self.assertEqual(page.locator('#cardGrid .resort-card').count(),65)
   self.assertEqual(page.locator('#groupCard .avatar').count(),4)
   page.locator('#search').fill('Cannon')
   page.wait_for_timeout(180)
   card=page.locator('[data-resort="cannon-mountain"]')
   self.assertEqual(card.count(),1)
   self.assertIn('13 / 97',card.inner_text())
   self.assertIn('4 / 9',card.inner_text())
   self.assertIn('Packed powder',card.inner_text())
   self.assertIn('Map ↗',card.inner_text())
   self.assertTrue(card.locator('a.map-quick').get_attribute('href').startswith('https://www.cannonmt.com/'))
   card.locator('.card-name').click()
   page.locator('#detailOverlay').wait_for()
   page.get_by_role('button',name='⌖ Trail maps').click()
   self.assertIn('Resort trail map and open runs',page.locator('#detailOverlay').inner_text())
   self.assertIn('cannonmt.com',page.locator('#detailOverlay a').evaluate_all('(as)=>as.map(a=>a.href).join("|")'))
   page.locator('#closeDetail').click()
   page.locator('#manageTop').click()
   page.locator('#settingsReportUrl').fill('https://example.github.io/indy/conditions.json')
   page.locator('#saveSettings').click()
   self.assertEqual(page.evaluate('JSON.parse(localStorage.getItem("indy_atlas_east_v2")).reportSnapshotUrl'),'https://example.github.io/indy/conditions.json')
   page.reload(wait_until='domcontentloaded')
   self.assertEqual(page.locator('#groupCard .avatar').count(),4)
   self.assertEqual(page.locator('#cardGrid .resort-card').count(),1) # Saved search survives reload in v10
   self.assertFalse(errors,errors)
  finally:ctx.close()

 def test_missing_name_validation(self):
  page,ctx,errors=self.newpage(snapshot=None)
  try:
   page.locator('#firstName').fill('Test')
   page.locator('#memberCount').select_option('4')
   page.locator('[data-name]').nth(0).fill('Other')
   page.locator('#createBtn').click()
   self.assertTrue(page.locator('#setupError').is_visible())
   self.assertTrue(page.locator('#setupForm').is_visible())
   self.assertEqual(page.locator('#firstName').input_value(),'Test')
   self.assertFalse(errors,errors)
  finally:ctx.close()

 def test_manual_fallback_and_mobile(self):
  page,ctx,errors=self.newpage(snapshot=None,viewport={'width':390,'height':844})
  try:
   self.setup(page,['Ski A','Ski B','Ski C','Ski D'])
   page.locator('#search').fill('Cannon')
   page.locator('[data-resort="cannon-mountain"] .card-name').click()
   self.assertTrue(page.locator('#reportForm').is_visible())
   page.locator('#reportForm input[name="trailsOpen"]').fill('8')
   page.locator('#reportForm input[name="liftsOpen"]').fill('3')
   page.locator('#reportForm select[name="surface"]').select_option('Packed powder')
   page.locator('#reportForm button[type="submit"]').click()
   page.locator('#closeDetail').click()
   self.assertIn('8 /',page.locator('[data-resort="cannon-mountain"]').inner_text())
   self.assertIn('Packed powder',page.locator('[data-resort="cannon-mountain"]').inner_text())
   width=page.evaluate('document.documentElement.scrollWidth'),
   self.assertLessEqual(width[0],400)
   self.assertFalse(errors,errors)
  finally:ctx.close()


 def test_multifilter_saved_profile_and_mobile_modal(self):
  page,ctx,errors=self.newpage(viewport={'width':390,'height':844})
  try:
   self.setup(page,['Skier A','Skier B','Skier C','Skier D'])
   page.locator('#filterPanel summary').click()
   page.locator('[data-filter-group="states"][value="NH"]').check()
   page.locator('[data-filter-group="states"][value="VT"]').check()
   page.locator('[data-filter-min="minTrails"]').fill('10')
   page.locator('[data-resort="cannon-mountain"]').wait_for(timeout=8000)
   self.assertEqual(page.locator('#cardGrid .resort-card').count(),1)
   page.locator('#filterName').fill('Weekend ski')
   page.locator('#saveFilter').click()
   page.locator('#clearFilters').click()
   self.assertEqual(page.locator('#cardGrid .resort-card').count(),88)
   page.locator('#savedFilter').select_option(label='Weekend ski')
   self.assertEqual(page.locator('#cardGrid .resort-card').count(),1)
   page.reload(wait_until='domcontentloaded')
   page.locator('[data-resort="cannon-mountain"]').wait_for(timeout=8000)
   self.assertEqual(page.locator('#cardGrid .resort-card').count(),1)
   page.locator('[data-resort="cannon-mountain"] [data-open-map]').click()
   self.assertTrue(page.locator('#closeDetail').is_visible())
   self.assertTrue(page.locator('#closeDetailBottom').is_visible())
   box=page.locator('#detailOverlay .modal').bounding_box()
   self.assertGreaterEqual(box['y'],0)
   self.assertLessEqual(box['y']+box['height'],844)
   page.locator('#closeDetailBottom').click()
   self.assertFalse(page.locator('#detailOverlay').count())
   self.assertFalse(errors,errors)
  finally:ctx.close()


 def test_visit_export_import_preserves_data(self):
  page,ctx,errors=self.newpage()
  try:
   self.setup(page,['Skier A','Skier B','Skier C','Skier D'])
   page.locator('#search').fill('Cannon')
   page.locator('[data-resort="cannon-mountain"] .card-name').click()
   page.get_by_role('button',name='✓ Visits & plans').click()
   page.locator('#visitForm input[name="skier"]').first.check()
   page.locator('#visitForm button[type="submit"]').click()
   page.locator('#closeDetail').click()
   with page.expect_download() as info:
    page.locator('#exportBtn').click()
   path=info.value.path()
   data=json.loads(path.read_text())
   self.assertEqual(len(data['members']),4)
   self.assertEqual(len(data['visits']['cannon-mountain']),1)
   page.on('dialog',lambda dialog: dialog.accept())
   page.locator('#importFile').set_input_files(path)
   page.locator('[data-resort="cannon-mountain"]').wait_for(timeout=8000)
   self.assertEqual(page.evaluate('JSON.parse(localStorage.getItem("indy_atlas_east_v2")).visits["cannon-mountain"].length'),1)
   self.assertFalse(errors,errors)
  finally:ctx.close()

if __name__=='__main__':unittest.main()
