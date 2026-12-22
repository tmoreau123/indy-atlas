// Pure validated shared-ledger data helpers; no network and no credentials.
const SLUG = /^[A-Za-z0-9_-]{1,100}$/;
const LONG_ID = /^[a-f0-9]{32,64}$/;
const DATE = /^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$/;
const PLAN_STATUS = new Set(['planned','requested','confirmed']);
const COLLECTIONS = new Set(['members','visits','plans','group']);
export class SyncConflict extends Error {
  constructor(message, key, current = null) {
    super(message); this.name='SyncConflict'; this.code='sync-conflict'; this.key=key; this.current=current;
  }
}
export function randomId(bytes=16) {
  if (![16,32].includes(bytes)) throw new Error('Use a 128- or 256-bit ID');
  return [...globalThis.crypto.getRandomValues(new Uint8Array(bytes))].map(n=>n.toString(16).padStart(2,'0')).join('');
}
function assert(condition,message){if(!condition)throw new Error(message)}
export function groupId(s){ assert(typeof s==='string'&&LONG_ID.test(s),'Invalid group ID'); return s; }
export function slug(s){ assert(typeof s==='string'&&SLUG.test(s),'Invalid record ID'); return s; }
export function date(s){assert(typeof s==='string'&&DATE.test(s)&&new Date(s+'T00:00:00.000Z').toISOString().slice(0,10)===s,'Invalid calendar date');return s}
function string(s,limit,required=false){assert(typeof s==='string'&&s.length<=limit&&(!required||s.trim().length>0),'Invalid text length');return s;}
function bool(s){assert(typeof s==='boolean','Expected true/false');return s}
export function visitKey(memberId,resortId,isoDay){return [slug(memberId),slug(resortId),date(isoDay)].join('~')}
export function parseInvite(input){
  const trimmed=String(input||'').trim();
  if (LONG_ID.test(trimmed)) return trimmed;
  // Invite is in the URL fragment, not a query parameter or path.
  try{const u=new URL(trimmed); const params=new URLSearchParams(u.hash.slice(1));return groupId(params.get('join'))}
  catch(_){throw new Error('Paste a valid private invite link or code.')}
}
export function inviteLink(hostedAppUri,token){
  const u=new URL(hostedAppUri); assert(u.protocol==='https:','Invite destination must use HTTPS');
  u.hash=new URLSearchParams({join:groupId(token)}).toString();return u.toString();
}
export function cleanValues(collection,key,input){
  const d=input||{};
  switch(collection){
    case 'group': groupId(key); return {name:string(d.name,90,true)};
    case 'members':
      slug(key); assert(d.pass==='base'||d.pass==='plus','Invalid pass type');
      return {name:string(d.name,70,true),pass:d.pass,archived:bool(d.archived)};
    case 'visits': {
      const memberId=slug(d.memberId),resortId=slug(d.resortId),day=date(d.date);
      assert(key===visitKey(memberId,resortId,day),'Visit key mismatch');
      return {memberId,resortId,date:day,note:string(d.note,200),deleted:bool(d.deleted)};
    }
    case 'plans':
      slug(key); assert(PLAN_STATUS.has(d.status),'Invalid plan status');
      return {memberId:slug(d.memberId),resortId:slug(d.resortId),date:date(d.date),status:d.status,deleted:bool(d.deleted)};
    default: throw new Error('Unknown collection');
  }
}
export function operation(collection,key,values,expectedRevision=0,opId=randomId()){
  assert(COLLECTIONS.has(collection),'Unknown collection'); groupId(opId);
  assert(Number.isSafeInteger(expectedRevision)&&expectedRevision>=0,'Invalid expected revision');
  const v=cleanValues(collection,key,values);
  if(expectedRevision===0 && ('deleted' in v))assert(v.deleted===false,'Cannot create a deleted record');
  assert(collection!=='group'||expectedRevision>0,'Create a group with createGroup()');
  return Object.freeze({collection,key,values:Object.freeze(v),expectedRevision,opId});
}
export function comparePayload(collection,key,current,requested){
  if(!current)return false;
  return JSON.stringify(cleanValues(collection,key,current))===JSON.stringify(cleanValues(collection,key,requested));
}
export function reconcileOperation(op,current){
  op=operation(op.collection,op.key,op.values,op.expectedRevision,op.opId);
  if(current?.lastOp===op.opId){
    if(comparePayload(op.collection,op.key,current,op.values))return {status:'already-applied'};
    throw new SyncConflict('Operation ID reused with different content',op.key,current);
  }
  if(op.expectedRevision===0){
    if(!current)return {status:'apply',revision:1};
    // Duplicate visit import or a lost response of a create is idempotent
    // only when the entire logical record matches. Never overwrite differing notes.
    if(comparePayload(op.collection,op.key,current,op.values))return {status:'already-present'};
    throw new SyncConflict('A record with this ID already exists. Review it before making another edit.',op.key,current);
  }
  if(!current||current.revision!==op.expectedRevision)
    throw new SyncConflict('This record changed on another device. Reload and review before retrying.',op.key,current);
  return {status:'apply',revision:op.expectedRevision+1};
}
// Creates a migration preview only, preserving original object and private preferences.
// Do not call from app startup or silently publish existing users' local data.
export function legacyImportPreview(legacy){
  assert(legacy&&Array.isArray(legacy.members)&&legacy.members.length,'No valid local crew to import');
  const groupName=string(String(legacy.groupName||'My ski crew'),90,true);
  const ops=[],members=new Set(),seen=new Map();
  for(const m of legacy.members){
    const id=slug(m.id);assert(!members.has(id),'Duplicate legacy member ID');
    members.add(id);ops.push(operation('members',id,{name:m.name,pass:m.pass,archived:!!m.archived}));
  }
  function append(collection,key,v){
    assert(members.has(v.memberId),'Legacy visit/plan refers to missing crew member');
    const k=collection+'|'+key;const op=operation(collection,key,v);
    if(seen.has(k)){
      assert(comparePayload(collection,key,seen.get(k).values,op.values),'Conflicting duplicate local records: review the backup first');
      return;
    }
    seen.set(k,op);ops.push(op);
  }
  for(const [resort,records] of Object.entries(legacy.visits||{})){
    assert(Array.isArray(records),'Invalid legacy visit list');
    for(const v of records)append('visits',visitKey(v.memberId,resort,v.date),{memberId:v.memberId,resortId:resort,date:v.date,note:v.note||'',deleted:false});
  }
  for(const [resort,records] of Object.entries(legacy.plans||{})){
    assert(Array.isArray(records),'Invalid legacy plan list');
    for(const v of records)append('plans',slug(v.id),{memberId:v.memberId,resortId:resort,date:v.date,status:v.status,deleted:false});
  }
  return {groupName,operations:ops,counts:{members:members.size,visits:ops.filter(x=>x.collection==='visits').length,plans:ops.filter(x=>x.collection==='plans').length}};
}
// Separate cloud view for existing UI; keep the existing legacy local dashboard and
// export backup untouched. Never place access tokens or sync state in export.
export function projectLegacyView(privatePreferences, group, members, visits, plans){
  assert(group&&typeof group.name==='string','Group unavailable');
  assert(privatePreferences&&typeof privatePreferences==='object','Local preferences required');
  const memberRows=members.map(m=>({id:m.id,...cleanValues('members',m.id,m)}));
  function bucket(rows,collection){
    const out={};
    for(const r of rows){const v=cleanValues(collection,r.id,r);if(v.deleted)continue;
      const {resortId,deleted,...base}=v;
      (out[resortId]||=[]).push({id:r.id,...base});
    }return out;
  }
  return {...privatePreferences,groupName:group.name,members:memberRows,visits:bucket(visits,'visits'),plans:bucket(plans,'plans')};
}
// Durable per-account/group operation queue. A single uncommitted edit per
// record is allowed; other records may be edited offline. No automatic replay
// of conflicts or auth/permission failures.
export class PendingQueue {
  constructor(storage, uid, gid) {
    assert(storage&&typeof storage.getItem==='function'&&typeof storage.setItem==='function','Storage not available');
    assert(typeof uid==='string'&&uid.length>0,'Sign-in required');
    this.storage=storage;this.key='indy_atlas_pending_v1|'+encodeURIComponent(uid)+'|'+groupId(gid)+'|';
  }
  read(){
    const rows=[];
    for(let i=0;i<this.storage.length;i++){
      const key=this.storage.key(i);
      if(!key?.startsWith(this.key))continue;
      const raw=this.storage.getItem(key);
      if(raw)rows.push(JSON.parse(raw));
    }
    return rows.sort((a,b)=>a.queuedAt-b.queuedAt||a.op.opId.localeCompare(b.op.opId));
  }
  enqueue(op){
    const validated=operation(op.collection,op.key,op.values,op.expectedRevision,op.opId);
    const rows=this.read();
    if(rows.some(x=>x.op.opId===validated.opId)){
      const old=rows.find(x=>x.op.opId===validated.opId).op;
      assert(JSON.stringify(old)===JSON.stringify(validated),'Operation ID reused');return old;
    }
    assert(!rows.some(x=>x.op.collection===validated.collection&&x.op.key===validated.key),'This record already has an unsynced edit; sync or resolve it first.');
    this.storage.setItem(this.key+validated.opId,JSON.stringify({op:validated,error:null,queuedAt:Date.now()}));return validated;
  }
  ack(id){this.storage.removeItem(this.key+groupId(id))}
  fail(id,error){
    const key=this.key+groupId(id), raw=this.storage.getItem(key);
    if(raw)this.storage.setItem(key,JSON.stringify({...JSON.parse(raw),error:String(error)}));
  }
  discard(id){this.ack(id)} // only after explicit in-app user confirmation
  list(){return this.read()}
}
