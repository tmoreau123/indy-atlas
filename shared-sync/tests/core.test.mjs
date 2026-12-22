import test from 'node:test';
import assert from 'node:assert/strict';
import {randomId,visitKey,parseInvite,inviteLink,operation,reconcileOperation,legacyImportPreview,projectLegacyView,PendingQueue,SyncConflict} from '../core.mjs';
const gid='a'.repeat(32);
const key=visitKey('tim','cannon-mountain','2026-12-20');
const visit={memberId:'tim',resortId:'cannon-mountain',date:'2026-12-20',note:'Nice day',deleted:false};
const storage=()=>{let map=new Map();return{get length(){return map.size},key:i=>[...map.keys()][i],getItem:k=>map.get(k)||null,setItem:(k,v)=>map.set(k,v),removeItem:k=>map.delete(k)}};
test('date validation, deterministic ID, invite fragment only',()=>{
 assert.equal(key,'tim~cannon-mountain~2026-12-20');
 assert.throws(()=>visitKey('tim','cannon-mountain','2026-02-30'));
 assert.throws(()=>visitKey('tim~foo','cannon-mountain','2026-12-20'));
 let token=randomId(32),u=inviteLink('https://example.test/indy-atlas/',token);
 assert.equal(new URL(u).search,'');assert.equal(parseInvite(u),token);
 assert.equal(parseInvite(token),token);assert.throws(()=>parseInvite('short-code'));
});
test('new, replay, duplicate, conflict, stale revision and soft delete',()=>{
 const create=operation('visits',key,visit,0);
 assert.equal(reconcileOperation(create,null).revision,1);
 let current={...visit,lastOp:create.opId,revision:1};
 assert.equal(reconcileOperation(create,current).status,'already-applied');
 assert.equal(reconcileOperation(operation('visits',key,visit),current).status,'already-present');
 assert.throws(()=>reconcileOperation(operation('visits',key,{...visit,note:'different'}),current),SyncConflict);
 const remove=operation('visits',key,{...visit,deleted:true},1);
 assert.equal(reconcileOperation(remove,current).revision,2);
 current={...visit,deleted:true,lastOp:remove.opId,revision:2};
 assert.throws(()=>reconcileOperation(operation('visits',key,{...visit,note:'stale'},1),current),SyncConflict);
 assert.throws(()=>reconcileOperation(create,current),SyncConflict);
});
test('preserved local crew import, deterministic dedup and projected data',()=>{
 const legacy={version:2,groupName:'Ski family',members:[{id:'tim',name:'Tim',pass:'base',archived:false}],visits:{'cannon-mountain':[{...visit,id:'old1'}]},plans:{},favorites:['cannon-mountain'],savedFilters:[{id:'foo'}],reports:{private:true}};
 const before=JSON.stringify(legacy),p=legacyImportPreview(legacy);
 assert.equal(JSON.stringify(legacy),before);assert.deepEqual(p.counts,{members:1,visits:1,plans:0});
 const next=projectLegacyView(legacy,{name:'Shared'},[{id:'tim',name:'Tim',pass:'plus',archived:false}],[{id:key,...visit}],[]);
 assert.equal(next.groupName,'Shared');assert.equal(next.visits['cannon-mountain'][0].note,'Nice day');
 assert.deepEqual(next.savedFilters,legacy.savedFilters);assert.equal(JSON.stringify(legacy),before);
 const bad=JSON.parse(before);bad.visits['cannon-mountain'].push({...visit,id:'old2',note:'conflict'});
 assert.throws(()=>legacyImportPreview(bad),/Conflicting duplicate/);
});
test('pending records durable and isolated by account and group',()=>{
 const s=storage(),q=new PendingQueue(s,'user1',gid),other=new PendingQueue(s,'user2',gid);
 const op=operation('visits',key,visit);
 q.enqueue(op);q.enqueue(op);assert.equal(q.list().length,1);
 assert.equal(other.list().length,0);assert.equal(new PendingQueue(s,'user1',gid).list()[0].op.key,key);
 assert.throws(()=>q.enqueue(operation('visits',key,{...visit,note:'later'})),/unsynced/);
 q.fail(op.opId,'permission denied');assert.equal(q.list()[0].error,'permission denied');
 q.ack(op.opId);assert.equal(q.list().length,0);
});
