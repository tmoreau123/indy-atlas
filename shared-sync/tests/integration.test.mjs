// Exercises the actual client adapter with two independent signed-in identities.
// Firebase Auth+Firestore demo emulators only; no real email or production writes.
import test from 'node:test';
import assert from 'node:assert/strict';
import {deleteApp} from 'firebase/app';
import {applyActionCode} from 'firebase/auth';
import {createSharedSync} from '../client.mjs';
import {visitKey,operation} from '../core.mjs';
const config={apiKey:'demo-no-real-key',authDomain:'demo-indy-atlas-sync.firebaseapp.com',projectId:'demo-indy-atlas-sync',appId:'1:123:web:demo'};
async function verifiedClient(email){
  const c=await createSharedSync(config,{emulator:true});
  await c.makeAccount(email,'A-demo-password-12345!');
  assert.equal(await c.refreshVerification(),false);
  const res=await fetch('http://127.0.0.1:9199/emulator/v1/projects/demo-indy-atlas-sync/oobCodes');
  const json=await res.json();
  const code=json.oobCodes.find(x=>x.email===email&&x.requestType==='VERIFY_EMAIL');
  assert.ok(code,'emulator issued confirmation without real email');
  await applyActionCode(c.auth,code.oobCode);
  assert.equal(await c.refreshVerification(),true);
  return c;
}
function waitFor(c,gid,predicate){
  return new Promise((resolve,reject)=>{
    let stop=()=>{};let timer=setTimeout(()=>{stop();reject(new Error('Timed out waiting for shared snapshot'));},8000);
    stop=c.subscribeGroup(gid,state=>{
      if(!predicate(state))return;
      clearTimeout(timer);stop();resolve(state);
    },err=>{clearTimeout(timer);stop();reject(err)});
  });
}
test('actual adapter: verified signup, private invite, member discovery, migration, realtime and queued conflicts',async()=>{
 const owner=await verifiedClient('owner-adapter@example.test');
 const friend=await verifiedClient('friend-adapter@example.test');
 const outsider=await verifiedClient('outsider-adapter@example.test');
 try{
   const gid=await owner.createGroup('Adapter test crew');
   assert.equal((await owner.listGroups())[0].id,gid);
   const legacy={groupName:'Old local crew',members:[{id:'skier',name:'Ski Friend',pass:'base',archived:false}],visits:{},plans:{}};
   owner.queueMigration(gid,legacy);
   assert.equal((await owner.flush(gid))[0].status,'apply');
   assert.equal(owner.pending(gid).list().length,0);
   const invitation=await owner.issueInvite(gid,'https://example.test/indy-atlas/');
   assert.equal(await friend.joinGroup(invitation.href),gid);
   assert.equal(await friend.joinGroup(invitation.href),gid); // idempotent receipt
   await assert.rejects(outsider.joinGroup(invitation.href));
   assert.equal((await friend.listGroups())[0].name,'Adapter test crew');
   const a={memberId:'skier',resortId:'cannon-mountain',date:'2026-12-20',note:'A',deleted:false};
   const b={...a,date:'2026-12-21',note:'B'};
   const keyA=visitKey(a.memberId,a.resortId,a.date),keyB=visitKey(b.memberId,b.resortId,b.date);
   const listener=waitFor(friend,gid,s=>s.visits.length===2);
   owner.queue(gid,operation('visits',keyA,a));
   friend.queue(gid,operation('visits',keyB,b));
   const receipts=await Promise.all([owner.flush(gid),friend.flush(gid)]);
   assert.deepEqual(receipts.map(x=>x[0].status),['apply','apply']);
   const state=await listener;
   assert.equal(state.visits.length,2);
   assert.equal(state.members.length,1);
   await friend.apply(gid,operation('visits',keyA,{...a,note:'Changed by friend'},1));
   owner.queue(gid,operation('visits',keyA,{...a,note:'Stale local edit'},1));
   const conflict=await owner.flush(gid);
   assert.equal(conflict[0].status,'conflict');assert.ok(owner.pending(gid).list()[0].error);
   const latest=await waitFor(owner,gid,s=>s.visits.some(v=>v.id===keyA&&v.note==='Changed by friend'));
   assert.equal(latest.visits.find(v=>v.id===keyA).revision,2);
   await owner.revokeMember(gid,friend.auth.currentUser.uid);
   assert.deepEqual(await friend.listGroups(),[]);
   await assert.rejects(friend.apply(gid,operation('visits',keyB,{...b,note:'Revoked edit'},1)));
 }finally{
   for(const c of [owner,friend,outsider]){await c.signOut();await deleteApp(c.auth.app);}
 }
});
