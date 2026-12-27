/* VM-based client logic regression tests; no browser/DOM layout implied. */
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const html=fs.readFileSync(__dirname+'/../index.html','utf8');
const script=html.match(/<script>([\s\S]*?)<\/script>/)[1]
  .replace('mount();if(app){loadWeather();loadConditions();}','');
const elements={}, storage={};
const fake=(value='')=>({value,style:{},isConnected:true,removeAttribute(){},setAttribute(){},focus(){},scrollIntoView(){},textContent:'',querySelectorAll(){return[]}});
elements.importFile={addEventListener(){}};elements.setupStatus=fake();elements.setupError=fake();elements.crewName=fake('Weekend crew');elements.firstName=fake('Skier A');
elements.memberCount=fake('4');elements.firstPass=fake('base');
elements.setupNames=fake();const names=['Skier B','Skier C','Skier D'].map(fake),passes=['plus','base','base'].map(fake);
elements.setupNames.querySelectorAll=(selector)=>selector==='[data-name]'?names:selector==='select'?passes:[];
const doc={getElementById:id=>elements[id]||null,addEventListener(){},querySelectorAll(){return []}};
const ctx=vm.createContext({document:doc,window:{addEventListener(){},scrollTo(){}},URL,console,setTimeout,clearTimeout,setInterval:()=>1,Date,AbortController,
  location:{protocol:'file:'},localStorage:{getItem:k=>storage[k]||null,setItem:(k,v)=>{storage[k]=v}}});
vm.runInContext(script,ctx,{filename:'index.client.js'});
const run=src=>vm.runInContext(src,ctx);
const set=src=>{run(src)};
// Stub a real DOM rendering step while checking that the actual setup action reaches it.
set("var originalConditions=loadConditions; mount=function(){document.getElementById('cardGrid').innerHTML='cards rendered';}; loadWeather=async()=>{}; loadConditions=async()=>{};");
elements.cardGrid=fake();
run('onSetup({preventDefault(){}})');
assert.strictEqual(JSON.parse(storage.indy_atlas_east_v2).members.length,4);
assert.strictEqual(run('app.members[1].name'),'Skier B');
assert.strictEqual(elements.cardGrid.innerHTML,'cards rendered');
// Saved schema remains compatible with older versions and does not discard previous visits.
set("app.visits['cannon-mountain']=[{id:'old',memberId:app.members[0].id,date:'2026-12-20'}]");
assert.strictEqual(run("counts('cannon-mountain',app.members[0].id)"),1);
assert.strictEqual(run("normalize(JSON.parse(JSON.stringify(app))).visits['cannon-mountain'].length"),1);
// Manual report appears on cards if the provider's feed is unavailable.
set("app.reports['cannon-mountain']={trailsOpen:9,liftsOpen:2,surface:'Packed powder',updatedAt:new Date().toISOString()};");
assert.strictEqual(run("terrainFor(rby('cannon-mountain')).trails.open"),9);
assert.ok(run("cardHTML(rby('cannon-mountain'))").includes('9 /'));
assert.ok(run("cardHTML(rby('cannon-mountain'))").includes('Map ↗'));
assert.ok(run("mapHTML(rby('cannon-mountain'))").includes('cannonmt.com'));
// Optional hosted JSON snapshot feeds the auto terrain summary with a real timestamp.
const dt=new Date().toISOString();
ctx.fetch=async function(u){return {ok:true,async json(){return {schema:1,generatedAt:dt,reports:{'cannon-mountain':{
  trails:{open:13,total:97},lifts:{open:4,total:9},surface:'Machine groomed',freshness:'fresh',observedAt:dt
}}}}}};
set("app.reportSnapshotUrl='https://test.example/conditions.json'; loadConditions=originalConditions;");delete elements.cardGrid;
(async()=>{
 await run('loadConditions(true)');
 assert.strictEqual(run("terrainFor(rby('cannon-mountain')).trails.open"),13);
 assert.strictEqual(run("terrainFor(rby('cannon-mountain')).lifts.open"),4);
 assert.strictEqual(run("terrainFor(rby('cannon-mountain')).surface"),'Machine groomed');
 assert.ok(run('conditionsMessage').includes('1 terrain reports'));
 // Daily highs never replace the latest report or survive a date change.
 set("liveReports['cannon-mountain'].dailyTrailHigh={open:31,total:97,observedAt:new Date().toISOString()};liveReports['cannon-mountain'].trails.open=0");
 const card=run("cardHTML(rby('cannon-mountain'))");
 assert.ok(card.includes('31 / 97')&&card.includes('Latest report · 0 /'));
 assert.strictEqual(run("terrainValue(rby('cannon-mountain'),'trails')"),0);
 set("liveReports['cannon-mountain'].dailyTrailHigh.observedAt='2020-01-01T12:00:00Z'");
 assert.ok(!run("cardHTML(rby('cannon-mountain'))").includes('31 / 97'));
 // Missing required name cannot commit a new crew.
 set('app=null');names[2].value='';elements.setupError.style.display='none';
 run('onSetup({preventDefault(){}})');
 assert.strictEqual(run('app'),null);
 assert.strictEqual(elements.setupError.style.display,'block');
 assert.ok(elements.setupError.textContent.includes('person 4'));
 console.log('Client logic: PASS (4-person onboarding, validation, legacy visit state, map links, manual/hosted terrain)');
})().catch(e=>{console.error(e);process.exitCode=1});
