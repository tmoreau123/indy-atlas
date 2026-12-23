/* v10: exercise actual filter predicates and profile persistence in the client VM. */
const fs=require('fs'),vm=require('vm'),assert=require('assert');
const html=fs.readFileSync(__dirname+'/../index.html','utf8');
const script=html.match(/<script>([\s\S]*?)<\/script>/)[1].replace('mount();if(app){loadWeather();loadConditions();}','');
const storage={};
const ctx=vm.createContext({document:{getElementById:id=>id==='importFile'?{addEventListener(){}}:null,addEventListener(){}},window:{addEventListener(){}},URL,console,setTimeout,clearTimeout,setInterval:()=>1,Date,AbortController,location:{protocol:'file:'},localStorage:{getItem:k=>storage[k]||null,setItem:(k,v)=>storage[k]=v}});
vm.runInContext(script,ctx);const run=s=>vm.runInContext(s,ctx);
run("app=normalize({members:[{id:'a',name:'Skier A',pass:'base'},{id:'b',name:'Skier B',pass:'plus'}],visits:{'cannon-mountain':[{id:'legacy',memberId:'a',date:'2026-12-21'}]}});restoreFilterPreferences()");
assert.equal(run('filtered().length'),65,'default alpine retains 65');
assert.equal(run("app.visits['cannon-mountain'].length"),1);
const now=new Date().toISOString();
ctx.stamp=now;
run("liveReports={'cannon-mountain':{trails:{open:15,total:30},lifts:{open:3,total:5},freshness:'fresh',observedAt:stamp},'jay-peak-resort':{trails:{open:20,total:80},lifts:{open:6,total:8},freshness:'fresh',observedAt:stamp},'saddleback-mountain':{trails:{open:30,total:50},lifts:{open:4,total:6},freshness:'stale',observedAt:stamp}};conditionsUpdatedAt=Date.now();conditionsOrigin='hosted snapshot';filterState.states=['NH','VT'];filterState.minTrails=10;");
assert.equal(run('filtered().map(x=>x.id).sort().join(",")'),'cannon-mountain,jay-peak-resort');
run("filterState.minPercent=40");assert.equal(run('filtered().map(x=>x.id).join(",")'),'cannon-mountain');
run("filterState.minPercent=null;filterState.progress=['notvisited'];");assert.equal(run('filtered().map(x=>x.id).join(",")'),'jay-peak-resort');
run("filterState.progress=['visited','notvisited'];filterState.minLifts=4;");assert.equal(run('filtered().map(x=>x.id).join(",")'),'jay-peak-resort');
run("filterState.states=['NH','VT','ME'];filterState.includeOlder=true;filterState.minLifts=null;sortBy='trails';");assert.equal(run("filtered().map(r=>r.id).join(',')"),'saddleback-mountain,jay-peak-resort,cannon-mountain');
run("filterState.includeOlder=false;conditionsUpdatedAt=Date.now()-5*3600000;");assert.equal(run('filtered().length'),0,'old snapshot excluded');
run("conditionsUpdatedAt=Date.now();filterState.freshOnly=true;search='';sortBy='trails';var profile=createFilterProfile('NH and VT terrain')");
assert.ok(run('profile.id'));assert.equal(run("createFilterProfile('NH and VT terrain')"),null);
run('clearFilters()');assert.equal(run('filtered().length'),88);
run('app=normalize(JSON.parse(localStorage.getItem(STORAGE_KEY)));restoreFilterPreferences();applyFilterProfile(app.filterProfiles[0].id);');
assert.equal(run('filtered().map(r=>r.id).join(",")'),'jay-peak-resort,cannon-mountain');
assert.equal(run('app.members.length'),2);assert.equal(run("app.visits['cannon-mountain'].length"),1);
run('deleteFilterProfile(app.filterProfiles[0].id)');assert.equal(run('app.filterProfiles.length'),0);
run("filterState=normalizeFilters({states:['NH','XXX'],disciplines:['invalid'],minTrails:-1,minPercent:1000,includeOlder:'false'})");
assert.equal(run("filterState.states.join(',')"),'NH');assert.equal(run('filterState.minTrails'),null);assert.equal(run('filterState.minPercent'),null);
// v10.1: partition every integer without overlap/gaps and preserve explicit zero.
for(const [group,bins,max,min] of [
 ['trailRanges',['0','1-5','6-10','11-20','21-30','31-50','51-75','76-100','101+'],250,0],
 ['verticalRanges',['1-499','500-999','1000-1499','1500-1999','2000-2499','2500-2999','3000+'],5000,1]
]){
 ctx.group=group;ctx.bins=bins;
 for(let n=min;n<=max;n++){ctx.n=n;assert.equal(run('bins.filter(id=>rangeMatches(group,[id],n)).length'),1,group+' '+n+' belongs to exactly one bin');}
 for(const v of [null,undefined,NaN,-1,'5']){ctx.n=v;assert.equal(run('rangeMatches(group,bins,n)'),false,group+' rejects missing/invalid '+v);}
 assert.equal(run('rangeMatches(group,[],null)'),true,'unselected range imposes no restriction');
}
for(const [group,bin,ends] of [
 ['trailRanges','0',[0,0]],['trailRanges','1-5',[1,5]],['trailRanges','6-10',[6,10]],
 ['trailRanges','11-20',[11,20]],['trailRanges','21-30',[21,30]],['trailRanges','31-50',[31,50]],
 ['trailRanges','51-75',[51,75]],['trailRanges','76-100',[76,100]],['trailRanges','101+',[101,500]],
 ['verticalRanges','1-499',[1,499]],['verticalRanges','500-999',[500,999]],
 ['verticalRanges','1000-1499',[1000,1499]],['verticalRanges','1500-1999',[1500,1999]],
 ['verticalRanges','2000-2499',[2000,2499]],['verticalRanges','2500-2999',[2500,2999]],
 ['verticalRanges','3000+',[3000,5000]]
]){
 ctx.group=group;ctx.bin=bin;ctx.ends=ends;
 assert.equal(run('ends.every(n=>rangeMatches(group,[bin],n))'),true,group+' '+bin+' endpoints inclusive');
}
run(`clearFilters();filterState.disciplines=['A'];conditionsUpdatedAt=Date.now();conditionsOrigin='hosted snapshot';
 liveReports={
 'cannon-mountain':{trails:{open:5,total:97},lifts:{open:3,total:9},freshness:'fresh',observedAt:stamp},
 'jay-peak-resort':{trails:{open:5,total:80},lifts:{open:6,total:8},freshness:'fresh',observedAt:stamp},
 'saddleback-mountain':{trails:{open:10,total:50},lifts:{open:4,total:6},freshness:'fresh',observedAt:stamp},
 'berkshire-east-mountain-resort':{trails:{open:0,total:45},lifts:{open:0,total:6},freshness:'fresh',observedAt:stamp},
 'big-moose':{trails:{open:6,total:20},lifts:{open:2,total:4},freshness:'stale',observedAt:stamp},
 'belleayre-mountain':{trails:{open:null,total:50},lifts:{open:1,total:5},freshness:'fresh',observedAt:stamp}
 };filterState.trailRanges=['0','1-5','6-10'];sortBy='trails';sortThen='lifts';`);
const ids=()=>run("filtered().map(r=>r.id).join(',')");
assert.equal(ids(),'saddleback-mountain,jay-peak-resort,cannon-mountain,berkshire-east-mountain-resort','multi-range OR, known zero, stale and missing excluded; lifts break trail ties');
run("sortBy='lifts';sortThen='trails'");
assert.equal(ids(),'jay-peak-resort,saddleback-mountain,cannon-mountain,berkshire-east-mountain-resort','reverse primary and secondary sort');
run("filterState.verticalRanges=['1000-1499','2000-2499'];filterState.states=['NH','MA','ME'];");
assert.equal(ids(),'saddleback-mountain,cannon-mountain,berkshire-east-mountain-resort','range groups AND, including different vertical bins and states');
run("filterState.minTrails=5");
assert.equal(ids(),'saddleback-mountain,cannon-mountain','legacy exact minimum narrows ranges');
run("filterState.minTrails=null;filterState.states=[];filterState.verticalRanges=[];filterState.trailRanges=['6-10'];filterState.includeOlder=true");
assert.equal(ids(),'saddleback-mountain,big-moose','stale data only included with opt-in');
run("filterState.includeOlder=false;filterState.trailRanges=['0']");
assert.equal(ids(),'berkshire-east-mountain-resort','zero range is explicit observed zero, not unknown');
run("conditionsUpdatedAt=Date.now()-5*3600000");
assert.equal(ids(),'','aged hosted snapshots excluded even from explicit zero');
run("conditionsUpdatedAt=Date.now();filterState.trailRanges=[];filterState.disciplines=[];filterState.verticalRanges=['1-499']");
assert.equal(run("filtered().every(r=>r.vertical>=1&&r.vertical<=499)"),true,'no-downhill/unknown vertical excluded');
assert.ok(run('filtered().length')>0);
run("filterState=normalizeFilters({trailRanges:['0','1-5','0','invalid'],verticalRanges:['1000-1499','invalid'],minTrails:3,minVertical:1001});sortBy='trails';sortThen='lifts';var rangeProfile=createFilterProfile('Ranges and tie-break');");
assert.equal(run('profile.filters.trailRanges.length'),0,'old profile without ranges defaults to any');
assert.equal(run("rangeProfile.filters.trailRanges.join(',')"),'0,1-5');
assert.equal(run("rangeProfile.filters.verticalRanges.join(',')"),'1000-1499');
assert.equal(run('rangeProfile.filters.minVertical'),1001);
assert.equal(run('rangeProfile.sortThen'),'lifts');
run("clearFilters();app=normalize(JSON.parse(localStorage.getItem(STORAGE_KEY)));restoreFilterPreferences();applyFilterProfile(app.filterProfiles[0].id);");
assert.equal(run("filterState.trailRanges.join(',')"),'0,1-5');
assert.equal(run("filterState.verticalRanges.join(',')"),'1000-1499');
assert.equal(run('filterState.minTrails'),3);
assert.equal(run('filterState.minVertical'),1001);
assert.equal(run("sortBy+' '+sortThen"),'trails lifts');
run("app=normalize(JSON.parse(localStorage.getItem(STORAGE_KEY)));restoreFilterPreferences();");
assert.equal(run("sortBy+' '+sortThen"),'trails lifts','active sorting survives reload');
assert.equal(run("filterState.trailRanges.join(',')"),'0,1-5');
assert.equal(run("normalizeSecondary('trails','trails')"),'none');
run("var oldApp=normalize({members:[{id:'a',name:'A'}],activeFilters:{minTrails:7,minVertical:1234},filterSort:'lifts',filterProfiles:[{id:'a',name:'Old',filters:{minTrails:7,minVertical:1234},sort:'lifts'}]})");
assert.equal(run('oldApp.activeFilters.minTrails'),7);
assert.equal(run('oldApp.activeFilters.minVertical'),1234);
assert.equal(run('oldApp.activeFilters.trailRanges.length'),0);
assert.equal(run('oldApp.filterSortThen'),'none');
assert.equal(run('oldApp.filterProfiles[0].sortThen'),'none');
console.log('Ranges: PASS (all integer endpoints, OR/AND, unknown and stale, zero, vertical, secondary sorting, presets and old backups)');
let exported=null;ctx.window.AndroidBridge={exportBackup:(data,name)=>{exported={data:JSON.parse(data),name}}};run('exportData()');assert.equal(exported.data.members.length,2);assert.equal(exported.data.visits['cannon-mountain'].length,1);assert.ok(exported.name.endsWith('.json'));assert.ok(html.includes('rel="manifest"'));assert.ok(html.includes("navigator.serviceWorker.register('./sw.js')"));
console.log('Filters: PASS (OR/AND, trail/lift thresholds, percentages, missing/stale data, sorting, saved presets, persistence, migration, install hooks)');
