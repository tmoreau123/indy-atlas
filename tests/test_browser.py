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
 def newpage(self,snapshot=GOOD_SNAPSHOT,viewport={'width':1370,'height':930},native_bridge=False):
  context=self.browser.new_context(viewport=viewport,accept_downloads=True)
  page=context.new_page();errors=[]
  if native_bridge: context.add_init_script('window.pinRequests=0; window.AndroidBridge={requestHomeScreenShortcut:()=>{window.pinRequests++;}};')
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

 def test_native_pin_button_on_welcome_and_dashboard(self):
  page,ctx,errors=self.newpage(viewport={'width':390,'height':844},native_bridge=True)
  try:
   page.locator('#pinHomeWelcome').click()
   self.assertEqual(page.evaluate('window.pinRequests'),1)
   self.setup(page,['Skier A'])
   self.assertEqual(page.locator('#installBtn').inner_text(),'Add to home screen')
   page.locator('#installBtn').click()
   self.assertEqual(page.evaluate('window.pinRequests'),2)
   self.assertFalse(errors,errors)
  finally:ctx.close()
  page,ctx,errors=self.newpage()
  try:
   self.assertFalse(page.locator('#pinHomeWelcome').is_visible())
   self.setup(page,['Skier A'])
   self.assertEqual(page.locator('#installBtn').inner_text(),'Install app')
  finally:ctx.close()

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

 def test_closing_report_keeps_daily_high_on_mobile(self):
  high=dict(open=31,total=97,observedAt=REPORT['observedAt'],provider='Test')
  row=dict(REPORT,trails=dict(open=0,total=97),dailyTrailHigh=high,operational='Closed')
  page,ctx,errors=self.newpage(dict(GOOD_SNAPSHOT,reports={'cannon-mountain':row}),viewport={'width':390,'height':844})
  try:
   self.setup(page,['Skier A'])
   card=page.locator('[data-resort="cannon-mountain"]')
   card.get_by_text('31 / 97',exact=True).wait_for(timeout=5000)
   self.assertIn('latest report · 0 / 97',card.inner_text().lower())
   self.assertTrue(card.evaluate('(c)=>c.scrollWidth<=c.clientWidth+1'))
   card.click()
   self.assertIn('31 / 97',page.locator('#detailOverlay').inner_text())
   self.assertFalse(errors,errors)
  finally:
   ctx.close()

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


 def test_trail_and_vertical_ranges_sort_presets_on_mobile(self):
  # Distinct counts and a deliberate primary-sort tie; stale and missing values
  # must not enter open-trail ranges. All numbers are synthetic test data.
  def report(trails,lifts,stale=False):
   return dict(REPORT,trails={'open':trails,'total':97},lifts={'open':lifts,'total':9},freshness='stale' if stale else 'fresh')
  snapshot=dict(GOOD_SNAPSHOT,reports={
   'cannon-mountain':report(5,3),'jay-peak-resort':report(5,6),
   'saddleback-mountain':report(10,4),'berkshire-east-mountain-resort':report(0,0),
   'big-moose':report(6,2,True),'belleayre-mountain':report(None,1)
  })
  page,ctx,errors=self.newpage(snapshot=snapshot,viewport={'width':390,'height':844})
  try:
   self.setup(page,['Skier A','Skier B'])
   page.locator('[data-resort="cannon-mountain"]').get_by_text('5 / 97',exact=True).wait_for(timeout=8000)
   page.locator('#filterPanel summary').click()
   def choose(group,value,checked=True):
    inp=page.locator(f'[data-filter-group="{group}"][value="{value}"]')
    inp.set_checked(checked)
   def ids():
    return page.locator('#cardGrid [data-resort]').evaluate_all('(cards)=>cards.map(r=>r.dataset.resort)')
   for value in ('0','1-5','6-10'):
    choose('trailRanges',value)
   page.locator('#sortBy').select_option('trails')
   page.locator('#sortThen').select_option('lifts')
   self.assertEqual(ids(),['saddleback-mountain','jay-peak-resort','cannon-mountain','berkshire-east-mountain-resort'])
   self.assertTrue(page.locator('#sortThen option[value="trails"]').is_disabled())
   choose('verticalRanges','1000-1499')
   choose('verticalRanges','2000-2499')
   self.assertEqual(len(ids()),4)
   choose('states','NH')
   choose('states','MA')
   choose('states','ME')
   self.assertEqual(ids(),['saddleback-mountain','cannon-mountain','berkshire-east-mountain-resort'])
   page.locator('[data-filter-min="minTrails"]').fill('5')
   self.assertEqual(ids(),['saddleback-mountain','cannon-mountain'])
   self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'),400)
   page.locator('#filterName').fill('Intervals and terrain')
   page.locator('#saveFilter').click()
   page.locator('#clearFilters').click()
   self.assertEqual(len(ids()),88)
   self.assertEqual(page.locator('#sortThen').input_value(),'none')
   page.locator('#savedFilter').select_option(label='Intervals and terrain')
   self.assertEqual(ids(),['saddleback-mountain','cannon-mountain'])
   self.assertEqual(page.locator('#sortBy').input_value(),'trails')
   self.assertEqual(page.locator('#sortThen').input_value(),'lifts')
   page.reload(wait_until='domcontentloaded')
   page.locator('[data-resort="cannon-mountain"]').wait_for(timeout=8000)
   self.assertEqual(ids(),['saddleback-mountain','cannon-mountain'])
   self.assertEqual(page.locator('#sortThen').input_value(),'lifts')
   self.assertTrue(page.locator('[data-filter-group="trailRanges"][value="0"]').is_checked())
   self.assertTrue(page.locator('[data-filter-group="verticalRanges"][value="1000-1499"]').is_checked())
   self.assertEqual(page.locator('[data-filter-min="minTrails"]').input_value(),'5')
   self.assertLessEqual(page.evaluate('document.documentElement.scrollWidth'),400)
   self.assertFalse(errors,errors)
  finally:ctx.close()


 def test_difficulty_catalog_detail_distinguishes_totals_and_live(self):
  page,ctx,errors=self.newpage(viewport={'width':390,'height':844})
  try:
   self.setup(page,['Skier A'])
   page.locator('#search').fill('Saddleback')
   card=page.locator('[data-resort="saddleback-mountain"]')
   self.assertIn('published trail counts',card.inner_text())
   self.assertIn('23',card.locator('.difficulty-values').inner_text())
   card.locator('.card-name').click()
   panel=page.locator('.difficulty-panel')
   self.assertTrue(panel.is_visible())
   self.assertIn('not currently open',panel.inner_text())
   self.assertIn('No verified live difficulty split',panel.inner_text())
   self.assertEqual(panel.locator('.difficulty-values').count(),2)
   self.assertTrue(panel.locator('a[href="https://www.saddlebackmaine.com/the-stats/"]').count())
   page.locator('#closeDetail').click()
   page.locator('#search').fill('Berkshire East')
   self.assertIn('published %',page.locator('[data-resort="berkshire-east-mountain-resort"]').inner_text())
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
