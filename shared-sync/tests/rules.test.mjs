import test,{before,after} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import {initializeTestEnvironment,assertFails,assertSucceeds} from '@firebase/rules-unit-testing';
import {doc,collectionGroup,collection,query,where,getDoc,getDocs,setDoc,updateDoc,deleteDoc,runTransaction,serverTimestamp,writeBatch,Timestamp} from 'firebase/firestore';
const gid='a'.repeat(32),gid2='c'.repeat(32),token='b'.repeat(64),token2='d'.repeat(64),token3='f'.repeat(64);
const verified={email:'person@example.test',email_verified:true};
const meta=(uid,revision=1,lastOp='1'.repeat(32))=>({revision,lastOp,updatedAt:serverTimestamp(),updatedBy:uid});
const access=(gid,uid,role,inviteId)=>({uid,groupId:gid,role,inviteId,joinedAt:serverTimestamp()});
const group=(ownerUid)=>({name:'Ski group',ownerUid,createdAt:serverTimestamp(),...meta(ownerUid)});
const member=(uid)=>({name:'Skier',pass:'base',archived:false,...meta(uid)});
const visit=(uid,resort='cannon-mountain',day='2026-12-20')=>({memberId:'skier',resortId:resort,date:day,note:'',deleted:false,...meta(uid)});
const invitation=(gid,uid,expiry=Date.now()+48*3600e3)=>({groupId:gid,createdBy:uid,createdAt:serverTimestamp(),expiresAt:Timestamp.fromMillis(expiry),revoked:false,consumedBy:null,consumedAt:null});
let env,owner,memberDb,outsider,unverified,otherDb;
before(async()=>{
 env=await initializeTestEnvironment({projectId:'demo-indy-atlas-sync',firestore:{rules:fs.readFileSync(new URL('../firestore.rules',import.meta.url),'utf8'),host:'127.0.0.1',port:8180}});
 await env.clearFirestore();
 owner=env.authenticatedContext('owner',verified).firestore();
 memberDb=env.authenticatedContext('member',verified).firestore();
 outsider=env.authenticatedContext('outsider',verified).firestore();
 otherDb=env.authenticatedContext('other',{email_verified:true}).firestore();
 unverified=env.authenticatedContext('unverified',{email_verified:false}).firestore();
});
after(async()=>{await env?.cleanup()});
async function bootstrap(db,gid,uid){
 const b=writeBatch(db);b.set(doc(db,'groups',gid),group(uid));
 b.set(doc(db,'groups',gid,'access',uid),access(gid,uid,'owner',null));return b.commit();
}
async function redeem(db,gid,token,uid){
 const b=writeBatch(db);b.set(doc(db,'groups',gid,'access',uid),access(gid,uid,'member',token));
 b.update(doc(db,'invites',token),{consumedBy:uid,consumedAt:serverTimestamp()});return b.commit();
}
test('S01 owner bootstrap, invite integrity, outsider and unverified denied, one-time redemption',async()=>{
 await assertFails(setDoc(doc(owner,'groups',gid),group('owner')));
 await assertFails(setDoc(doc(owner,'groups',gid,'access','owner'),access(gid,'owner','owner',null)));
 await assertSucceeds(bootstrap(owner,gid,'owner'));
 await assertSucceeds(bootstrap(otherDb,gid2,'other'));
 await assertFails(getDoc(doc(outsider,'groups',gid)));
 await assertFails(getDoc(doc(unverified,'groups',gid)));
 await assertFails(setDoc(doc(outsider,'groups',gid,'access','outsider'),access(gid,'outsider','owner',null)));
 await assertFails(setDoc(doc(outsider,'invites',token),invitation(gid,'outsider')));
 await assertFails(setDoc(doc(owner,'invites',token),invitation(gid,'owner',Date.now()-1000)));
 await assertSucceeds(setDoc(doc(owner,'invites',token),invitation(gid,'owner')));
 await assertFails(getDocs(collection(outsider,'invites')));
 await assertSucceeds(getDoc(doc(memberDb,'invites',token))); // exact bearer token only
 await assertFails(setDoc(doc(memberDb,'groups',gid,'access','member'),access(gid,'member','member',token)));
 await assertFails(updateDoc(doc(memberDb,'invites',token),{consumedBy:'member',consumedAt:serverTimestamp()}));
 await assertFails(redeem(memberDb,gid2,token,'member')); // wrong group
 await assertFails(redeem(unverified,gid,token,'unverified'));
 await assertSucceeds(redeem(memberDb,gid,token,'member'));
 await assertSucceeds(getDoc(doc(memberDb,'groups',gid)));
 await assertFails(getDoc(doc(memberDb,'groups',gid2)));
 await assertFails(redeem(outsider,gid,token,'outsider'));
 await assertFails(getDoc(doc(outsider,'invites',token)));
 await assertSucceeds(getDoc(doc(memberDb,'invites',token))); // own receipt/retry
 const groups=await assertSucceeds(getDocs(query(collectionGroup(memberDb,'access'),where('uid','==','member'))));
 assert.equal(groups.size,1); assert.equal(groups.docs[0].data().groupId,gid);
 await assertFails(getDocs(collectionGroup(memberDb,'access')));
});
test('S02 group members edit group name, roster, visits; outsiders and role escalation denied; revision prevents lost update',async()=>{
 await assertFails(updateDoc(doc(memberDb,'groups',gid,'access','member'),{role:'owner'}));
 await assertFails(updateDoc(doc(memberDb,'groups',gid),{ownerUid:'member',...meta('member',2,'2'.repeat(32))}));
 await assertSucceeds(updateDoc(doc(memberDb,'groups',gid),{name:'Renamed',...meta('member',2,'2'.repeat(32))}));
 await assertSucceeds(setDoc(doc(memberDb,'groups',gid,'members','skier'),member('member')));
 await assertFails(setDoc(doc(outsider,'groups',gid,'members','evil'),member('outsider')));
 await assertFails(deleteDoc(doc(memberDb,'groups',gid,'members','skier')));
 const id1='skier~cannon-mountain~2026-12-20',id2='skier~bretton-woods~2026-12-21';
 const r1=doc(owner,'groups',gid,'visits',id1),r2=doc(memberDb,'groups',gid,'visits',id2);
 await Promise.all([assertSucceeds(setDoc(r1,visit('owner'))),assertSucceeds(setDoc(r2,visit('member','bretton-woods','2026-12-21')))]);
 assert.equal((await getDocs(collection(memberDb,'groups',gid,'visits'))).size,2);
 await assertFails(setDoc(doc(memberDb,'groups',gid,'visits','duplicate-key'),visit('member')));
 await assertFails(getDocs(collection(outsider,'groups',gid,'visits')));
 await assertFails(updateDoc(doc(outsider,'groups',gid,'visits',id1),{note:'evil',...meta('outsider',2,'3'.repeat(32))}));
 await assertSucceeds(updateDoc(doc(memberDb,'groups',gid,'visits',id1),{note:'logged by friend',...meta('member',2,'3'.repeat(32))}));
 await assertFails(updateDoc(r1,{note:'stale overwrite',...meta('owner',2,'4'.repeat(32))}));
 await assertSucceeds(updateDoc(r1,{deleted:true,...meta('owner',3,'5'.repeat(32))}));
 await assertFails(deleteDoc(r1));
 await assertFails(updateDoc(r1,{deleted:false,...meta('owner',2,'6'.repeat(32))}));
 assert.equal((await getDoc(r1)).data().deleted,true);
});
test('S03 revoke invite and membership, no owner deletion',async()=>{
 await assertSucceeds(setDoc(doc(owner,'invites',token2),invitation(gid,'owner')));
 await assertSucceeds(updateDoc(doc(owner,'invites',token2),{revoked:true}));
 await assertFails(redeem(outsider,gid,token2,'outsider'));
 await assertFails(setDoc(doc(memberDb,'invites',token3),invitation(gid,'member')));
 await assertFails(deleteDoc(doc(memberDb,'groups',gid,'access','owner')));
 await assertFails(deleteDoc(doc(owner,'groups',gid,'access','owner')));
 await assertSucceeds(deleteDoc(doc(owner,'groups',gid,'access','member')));
 await assertFails(getDoc(doc(memberDb,'groups',gid)));
 await assertFails(updateDoc(doc(memberDb,'groups',gid,'members','skier'),{name:'revoked',...meta('member',2,'7'.repeat(32))}));
});
