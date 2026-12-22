// Firebase browser client, intended for bundling into the PWA/Android WebView.
// Import only once. Public Firebase web configuration is allowed; do not add an
// admin SDK, service account, billing instrument, password, or invite here.
import { initializeApp } from 'firebase/app';
import {
  getAuth, setPersistence, browserLocalPersistence, inMemoryPersistence,
  createUserWithEmailAndPassword, signInWithEmailAndPassword, sendEmailVerification,
  sendPasswordResetEmail, signOut, onAuthStateChanged, reload, getIdToken,
  connectAuthEmulator
} from 'firebase/auth';
import {
  getFirestore, connectFirestoreEmulator, doc, collection, collectionGroup, query, where,
  writeBatch, serverTimestamp, Timestamp, getDoc, getDocs, runTransaction, onSnapshot
} from 'firebase/firestore';
import {
  randomId,groupId,cleanValues,operation,reconcileOperation,parseInvite,inviteLink,
  PendingQueue,SyncConflict,legacyImportPreview,comparePayload
} from './core.mjs';

function validConfig(config){
  return config&&['apiKey','authDomain','projectId','appId'].every(k=>typeof config[k]==='string'&&config[k].length>0);
}
function isTransient(e){
  return ['unavailable','deadline-exceeded','aborted','resource-exhausted','cancelled','unknown','auth/network-request-failed'].includes(e?.code);
}
export async function createSharedSync(config, {
  trustedDevice=false, storage=null, emulator=null
}={}){
  if(!validConfig(config))throw new Error('Shared group sync is not configured.');
  const firebase=initializeApp(config,emulator?'indy-atlas-shared-test-'+randomId():'indy-atlas-shared');
  const auth=getAuth(firebase);
  const db=getFirestore(firebase);
  // Emulator must be explicitly requested for local tests. Never use it in public builds.
  if(emulator){
    connectAuthEmulator(auth,'http://127.0.0.1:9199',{disableWarnings:true});
    connectFirestoreEmulator(db,'127.0.0.1',8180);
  }
  await setPersistence(auth,trustedDevice?browserLocalPersistence:inMemoryPersistence);
  // Persistent pending record data on trusted devices only. A private/shared
  // computer defaults to memory, and the UI must warn edits disappear on close.
  if(!storage){
    if(trustedDevice)storage=globalThis.localStorage;
    else{
      const records=new Map();
      storage={get length(){return records.size},key:i=>[...records.keys()][i],getItem:k=>records.get(k)||null,setItem:(k,v)=>records.set(k,v),removeItem:k=>records.delete(k)};
    }
  }
  function user(){
    const u=auth.currentUser;
    if(!u)throw new Error('Sign in to use a shared group.');
    if(!u.emailVerified)throw new Error('Verify your email, then refresh your sign-in.');
    return u;
  }
  function g(gid){return doc(db,'groups',groupId(gid));}
  function access(gid,uid){return doc(g(gid),'access',uid);}
  function invite(token){return doc(db,'invites',groupId(token));}
  function record(gid,op){return op.collection==='group'?g(gid):doc(g(gid),op.collection,op.key);}
  async function makeAccount(email,password){
    const result=await createUserWithEmailAndPassword(auth,email,password);
    await sendEmailVerification(result.user);return result.user;
  }
  async function refreshVerification(){
    if(!auth.currentUser)throw new Error('Sign in first');
    await reload(auth.currentUser);await getIdToken(auth.currentUser,true);
    return auth.currentUser.emailVerified;
  }
  async function createGroup(name,gid=randomId(),opId=randomId()){
    const u=user(), id=groupId(gid), values=cleanValues('group',id,{name});
    const batch=writeBatch(db);
    batch.set(g(id),{...values,ownerUid:u.uid,createdAt:serverTimestamp(),updatedAt:serverTimestamp(),updatedBy:u.uid,revision:1,lastOp:groupId(opId)});
    batch.set(access(id,u.uid),{uid:u.uid,groupId:id,role:'owner',inviteId:null,joinedAt:serverTimestamp()});
    await batch.commit();return id;
  }
  async function listGroups(){
    const u=user();
    const refs=await getDocs(query(collectionGroup(db,'access'),where('uid','==',u.uid)));
    const rows=await Promise.all(refs.docs.map(async r=>{
      const d=r.data(),snap=await getDoc(g(d.groupId));
      return snap.exists()?{id:d.groupId,name:snap.data().name,role:d.role}:null;
    }));
    return rows.filter(Boolean);
  }
  async function issueInvite(gid,hostedAppUri,{hours=48}={}){
    const u=user();
    if(!Number.isFinite(hours)||hours<=0||hours>167)throw new Error('Invites can expire in up to seven days');
    const token=randomId(32), expiresAt=Timestamp.fromMillis(Date.now()+hours*3600e3);
    const batch=writeBatch(db);
    batch.set(invite(token),{groupId:groupId(gid),createdBy:u.uid,createdAt:serverTimestamp(),expiresAt,revoked:false,consumedBy:null,consumedAt:null});
    await batch.commit();
    return {token,href:inviteLink(hostedAppUri,token),expiresAt:expiresAt.toDate()};
  }
  async function revokeInvite(token){
    user();return runTransaction(db,async tx=>{
      const ref=invite(parseInvite(token)),snap=await tx.get(ref);
      if(!snap.exists())throw new Error('Invite unavailable');
      if(snap.data().revoked)return false;
      tx.update(ref,{revoked:true});return true;
    });
  }
  async function joinGroup(invitation){
    const u=user(), token=parseInvite(invitation);
    return runTransaction(db,async tx=>{
      const ref=invite(token), snap=await tx.get(ref);
      if(!snap.exists())throw new Error('Invite unavailable');
      const d=snap.data(),gid=groupId(d.groupId);
      // We cannot directly get an access record that is missing and issuer is not
      // a member: rules forbid probing outsider membership paths. A consumed
      // invite belonging to us is readable and idempotently recoverable.
      if(d.consumedBy===u.uid){
        const membership=await tx.get(access(gid,u.uid));
        if(membership.exists())return gid;
        throw new Error('Previous membership has been revoked; request a new invite.');
      }
      if(d.revoked||d.consumedBy||d.expiresAt.toMillis()<=Date.now())throw new Error('Invite expired, revoked, or used');
      // Access CREATE only and invite consumption are enforced as a paired
      // transaction in the rules. Existing member must not use another invite.
      tx.set(access(gid,u.uid),{uid:u.uid,groupId:gid,role:'member',inviteId:token,joinedAt:serverTimestamp()});
      tx.update(ref,{consumedBy:u.uid,consumedAt:serverTimestamp()});return gid;
    });
  }
  async function revokeMember(gid,uid){
    user();const batch=writeBatch(db);batch.delete(access(gid,uid));await batch.commit();
  }
  async function apply(gid,op){
    const u=user(),validated=operation(op.collection,op.key,op.values,op.expectedRevision,op.opId);
    if(validated.collection==='group'&&validated.key!==gid)throw new Error('Group operation target mismatch');
    return runTransaction(db,async tx=>{
      const ref=record(gid,validated),snap=await tx.get(ref),current=snap.exists()?snap.data():null;
      const action=reconcileOperation(validated,current);
      if(action.status!=='apply')return action;
      const data={...validated.values,revision:action.revision,lastOp:validated.opId,updatedBy:u.uid,updatedAt:serverTimestamp()};
      if(validated.collection==='group')Object.assign(data,{ownerUid:current.ownerUid,createdAt:current.createdAt});
      tx.set(ref,data);return action;
    });
  }
  const running=new Map();
  function pending(gid){return new PendingQueue(storage,user().uid,groupId(gid));}
  function queue(gid,op){return pending(gid).enqueue(op);}
  async function flush(gid){
    const u=user(), key=u.uid+'|'+groupId(gid);
    if(running.has(key))return running.get(key);
    const task=(async()=>{
      const q=pending(gid),results=[];
      for(const row of q.list()){
        if(row.error)continue;
        if(auth.currentUser?.uid!==u.uid)break; // never replay pending edits under another login
        try{const receipt=await apply(gid,row.op);q.ack(row.op.opId);results.push({op:row.op,...receipt});}
        catch(e){
          if(isTransient(e)){results.push({op:row.op,status:'offline-or-retryable',error:e.message});break;}
          q.fail(row.op.opId,e.message);
          results.push({op:row.op,status:e instanceof SyncConflict?'conflict':'failed',error:e.message,current:e.current||null});
        }
      }return results;
    })();
    running.set(key,task);
    try{return await task}finally{running.delete(key);}
  }
  // Caller initiates only after displaying a preview and receiving explicit
  // confirmation. Import operations are separately queued and replayable, so
  // interruptions do not overwrite the legacy backup. Import to an empty
  // newly-created group; do not send invites until owner reviews all results.
  function queueMigration(gid,legacy){
    user();const preview=legacyImportPreview(legacy);
    const q=pending(gid);
    for(const op of preview.operations){
      const prior=q.list().find(row=>row.op.collection===op.collection&&row.op.key===op.key);
      if(prior){
        if(prior.op.expectedRevision===0&&comparePayload(op.collection,op.key,prior.op.values,op.values))continue;
        throw new SyncConflict('A different pending edit conflicts with this import',op.key,prior.op.values);
      }
      q.enqueue(op);
    }
    return preview.counts;
  }
  function subscribeGroup(gid,onChange,onError){
    const u=user(),id=groupId(gid), refs=[g(id),collection(g(id),'members'),collection(g(id),'visits'),collection(g(id),'plans')];
    const keys=['group','members','visits','plans'],seen=new Set(),state={};
    let stopped=false;const cleanups=[];
    const stop=()=>{if(stopped)return;stopped=true;for(const cancel of cleanups)cancel();};
    function error(e){stop();if(onError)onError(e);}
    function update(i,snapshot){
      if(stopped)return;
      if(auth.currentUser?.uid!==u.uid){error(new Error('Sign-in changed'));return;}
      state[keys[i]]=i===0?(snapshot.exists()?{id:snapshot.id,...snapshot.data()}:null):snapshot.docs.map(d=>({id:d.id,...d.data()}));
      state[keys[i]+'FromCache']=snapshot.metadata.fromCache;seen.add(i);
      if(seen.size===4&&state.group)onChange({...state});
    }
    refs.forEach((ref,i)=>cleanups.push(onSnapshot(ref,{includeMetadataChanges:true},s=>update(i,s),error)));
    // Membership must be continuously observed: if revoked, clear the shared
    // view and stop listeners, even if other queries currently hold caches.
    cleanups.push(onSnapshot(access(id,u.uid),{includeMetadataChanges:true},s=>{
      if(!stopped&&!s.metadata.fromCache&&!s.exists())error(new Error('Group access removed'));
    },error));
    cleanups.push(onAuthStateChanged(auth,v=>{if(!stopped&&v?.uid!==u.uid)error(new Error('Signed out of shared group'));}));
    return stop;
  }
  return {
    auth, makeAccount, refreshVerification, signIn:(email,password)=>signInWithEmailAndPassword(auth,email,password),
    resendVerification:()=>{if(!auth.currentUser)throw new Error('Sign in first');return sendEmailVerification(auth.currentUser)},
    resetPassword:email=>sendPasswordResetEmail(auth,email), signOut:()=>signOut(auth),
    onAuth:fn=>onAuthStateChanged(auth,fn),
    createGroup,listGroups,issueInvite,revokeInvite,joinGroup,revokeMember,
    subscribeGroup,apply,queue,pending,flush,queueMigration
  }
}
