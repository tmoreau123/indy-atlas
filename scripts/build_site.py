#!/usr/bin/env python3
"""Assemble a deployable, static, installable Indy Atlas site.

Provider outages cannot make the dashboard disappear. An unavailable feed is
published as unknown, never as zero trails open or as a current observation.
"""
from datetime import datetime,timezone
from pathlib import Path
import json
import struct
import shutil
import zlib

ROOT=Path(__file__).resolve().parents[1]
SITE=ROOT/"_site"

def png(size):
    rgb=b"\x0b\x4b\x5a"
    data=b"".join(b"\x00"+rgb*size for _ in range(size))
    def chunk(name,data):
        return struct.pack(">I",len(data))+name+data+struct.pack(">I",zlib.crc32(name+data)&0xffffffff)
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">2I5B",size,size,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(data,9))+chunk(b"IEND",b"")

def main():
    html=(ROOT/"index.html").read_text(encoding="utf-8")
    if "indy_atlas_east_v2" not in html or "const RESORTS = " not in html:
        raise RuntimeError("Refusing to deploy an incomplete dashboard")
    if SITE.exists():shutil.rmtree(SITE)
    SITE.mkdir(parents=True)
    (SITE/"icons").mkdir()
    (SITE/"index.html").write_text(html,encoding="utf-8")
    (SITE/".nojekyll").write_text("",encoding="utf-8")
    manifest={
      "name":"Indy Atlas – East Coast Ski Conditions",
      "short_name":"Indy Atlas",
      "start_url":"./","scope":"./","display":"standalone",
      "background_color":"#071c2a","theme_color":"#0f9c92",
      "icons":[{"src":f"./icons/icon-{size}.png","type":"image/png","sizes":f"{size}x{size}"} for size in (192,512)]}
    (SITE/"manifest.webmanifest").write_text(json.dumps(manifest,indent=2),encoding="utf-8")
    for size in (192,512):
        (SITE/f"icons/icon-{size}.png").write_bytes(png(size))
    service_worker="""const CACHE='indy-atlas-release-v9-20261222';
self.addEventListener('install',e=>e.waitUntil(self.skipWaiting()));
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));
self.addEventListener('fetch',e=>{
 const url=new URL(e.request.url);
 if(url.pathname.endsWith('/conditions.json'))return; // Always fresh network request.
 if(e.request.mode==='navigate'){
   e.respondWith(fetch(e.request).catch(()=>caches.match('./index.html')));
 }
});
"""
    (SITE/"sw.js").write_text(service_worker,encoding="utf-8")
    try:
        source=json.loads((ROOT/"conditions.json").read_text(encoding="utf-8"))
        if source.get("schema")!=1 or not isinstance(source.get("reports"),dict):
            raise ValueError("Invalid conditions snapshot schema")
    except (OSError,ValueError):
        source={"schema":1,"generatedAt":None,"count":0,"reports":{},"status":"unavailable"}
    actual=sum(x.get("trails",{}).get("open") is not None or x.get("lifts",{}).get("open") is not None or x.get("surface") for x in source["reports"].values())
    if not actual:source["status"]="unavailable"
    (SITE/"conditions.json").write_text(json.dumps(source,indent=2)+"\n",encoding="utf-8")
    print(f"Staged Indy Atlas website. Provider reports={len(source['reports'])}; actionable={actual}")
    if not actual:print("WARNING: no actionable provider conditions; dashboard will clearly display unavailable")
if __name__=="__main__":main()
