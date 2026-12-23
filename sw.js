const CACHE = 'indy-atlas-26-27-v10.1-ranges-difficulty';
const SHELL = ['./index.html','./manifest.webmanifest','./icons/icon-192.png','./icons/icon-512.png'];
self.addEventListener('install', event => { event.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener('activate', event => { event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k=>k.startsWith('indy-atlas-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())); });
self.addEventListener('fetch', event => { const r=event.request; if(r.method!=='GET' || new URL(r.url).origin!==self.location.origin) return;
  if(new URL(r.url).pathname.endsWith('/conditions.json')) {
    event.respondWith((async()=>{const key=new URL('./conditions.json',self.location.href).href;const c=await caches.open(CACHE);
      try{const resp=await fetch(r,{cache:'no-store'});if(resp.ok){await c.put(key,resp.clone());return resp;}return (await c.match(key))||resp;}
      catch(error){return (await c.match(key))||new Response(JSON.stringify({schema:1,generatedAt:null,reports:{}}),{status:503,headers:{'Content-Type':'application/json'}});}
    })());return;
  }
  if(r.mode==='navigate') { event.respondWith(fetch(r).then(resp=>{const cp=resp.clone();caches.open(CACHE).then(c=>c.put('./index.html',cp));return resp}).catch(()=>caches.match('./index.html'))); return; }
  event.respondWith(caches.match(r).then(cached=>cached||fetch(r).then(resp=>{if(resp.ok) {const cp=resp.clone();caches.open(CACHE).then(c=>c.put(r,cp));}return resp})));
});