#!/usr/bin/env python3
"""Collect resort-reported aggregate conditions from Icecoast's public XML feeds.

Only current provider data can be reported as current; unknown is not zero.
The website is a static client and never requires visitors to supply credentials.
"""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import json
import re
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
API="https://api.icecoast.us/api/v1/feeds/mountains/"
DIRS=["https://api.icecoast.us/api/v1/feeds/mountains.xml",
      "https://icecoast.us/feeds/mountains.xml"]
UA="IndyAtlas/9 (ski trip planner; contact via GitHub repository)"
ALIASES={"cannon-mountain":"cannon","saddleback-mountain":"saddleback-mountain"}

def download(url):
    request=urllib.request.Request(url,headers={"User-Agent":UA,"Accept":"application/xml"})
    with urllib.request.urlopen(request,timeout=22) as response:
        return ET.fromstring(response.read(3000000))

def child(n,name):
    if n is None: return None
    x=n.find(name)
    return x.text.strip() if x is not None and x.text and x.text.strip() else None

def first(n,*names):
    for name in names:
        value=child(n,name)
        if value is not None: return value
    return None

def numeric(value):
    try:
        if value is None or str(value).strip()=="": return None
        number=float(value)
        return number if 0<=number<100000 else None
    except (ValueError,TypeError): return None

def counts(n):
    if n is None:return {"open":None,"total":None}
    def get(*names):
        for name in names:
            value=n.get(name) if name in n.attrib else child(n,name)
            number=numeric(value)
            if number is not None and number.is_integer():return int(number)
        return None
    a=get("open","open_count","open_trails","open_lifts")
    b=get("total","total_count","total_trails","total_lifts")
    return {"open":a if b is None or a is None or a<=b else None,"total":b}

def norm(s):
    s=(s or "").lower().replace("’","'").replace("&","and")
    s=re.sub(r"\bmt\.?\b","mount",s)
    s=re.sub(r"[^a-z0-9]+"," ",s)
    s=re.sub(r"\b(ski|resort|area|mountain|mount|winter|sports|the)\b"," ",s)
    return " ".join(s.split())

def resorts_from_app():
    html=(ROOT/"index.html").read_text(encoding="utf-8")
    marker="const RESORTS = "
    if marker not in html:raise ValueError("Resort registry missing from original dashboard")
    resorts,_=json.JSONDecoder().raw_decode(html.split(marker,1)[1].lstrip())
    if not isinstance(resorts,list) or len(resorts)<65:raise ValueError("Resort registry incomplete")
    return resorts

def feed_directory():
    errors=[]
    for url in DIRS:
        try:
            xml=download(url)
            if xml.tag!="mountain_feeds":raise ValueError("Invalid directory root")
            entries=[]
            for feed in xml.findall("feed"):
                name,url=child(feed,"name"),child(feed,"url")
                if not name or not url:continue
                u=urllib.parse.urlsplit(url)
                if u.netloc!="icecoast.us":continue
                hit=re.fullmatch(r"/mountains/([A-Za-z0-9_-]+)/feed\.xml",u.path)
                if hit:entries.append({"name":name,"slug":hit.group(1)})
            if not entries:raise ValueError("No directory entries")
            return entries
        except Exception as exc:
            errors.append(f"{url}: {type(exc).__name__} {exc}")
    raise RuntimeError("; ".join(errors))

def match(r,entries):
    alias=ALIASES.get(r["id"],r["id"])
    direct=[f for f in entries if f["slug"]==alias]
    if len(direct)==1:return direct[0]
    key=norm(r.get("name"))
    if key in {"","black","big","white","mountain"}:return None
    candidates=[f for f in entries if norm(f["name"])==key]
    return candidates[0] if len(candidates)==1 else None

def snapshot(xml,slug):
    if xml.tag!="mountain_feed":raise ValueError("Invalid mountain XML")
    conditions=xml.find("conditions")
    fresh=xml.find("freshness")
    snow=conditions.find("snowfall") if conditions is not None else None
    base=conditions.find("base_depth") if conditions is not None else None
    result={
        "trails":counts(xml.find("trails")),
        "lifts":counts(xml.find("lifts")),
        "operational":first(conditions,"operational_status"),
        "surface":first(conditions,"surface_conditions"),
        "snowConditions":first(conditions,"snow_conditions"),
        "snowfall":numeric(snow.text if snow is not None else None),
        "snowfallUnit":snow.get("unit") if snow is not None else None,
        "snowfallPeriod":snow.get("period") if snow is not None else None,
        "base":numeric(base.text if base is not None else None),
        "baseUnit":base.get("unit") if base is not None else None,
        "freshness":first(fresh,"status") or "unavailable",
        "observedAt":first(fresh,"observed_at"),
        "acceptedAt":first(fresh,"accepted_at"),
        "provider":"Icecoast",
        "providerUrl":"https://icecoast.us/mountains/"+slug,
    }
    if result["freshness"] not in {"fresh","retained","stale","unavailable"}:
        result["freshness"]="unavailable"
    return result

def fetch_one(item):
    rid,slug=item
    for url in (API+slug+".xml","https://icecoast.us/mountains/"+slug+"/feed.xml"):
        try:return rid,snapshot(download(url),slug),None
        except Exception as exc:last=f"{type(exc).__name__}: {exc}"
    return rid,None,last

def actionable(report):
    return (report["trails"]["open"] is not None or report["lifts"]["open"] is not None
            or bool(report.get("surface") or report.get("snowConditions") or report.get("operational")))

def main():
    resorts=resorts_from_app()
    entries=feed_directory()
    matched={r["id"]:f["slug"] for r in resorts if (f:=match(r,entries))}
    if not matched:raise RuntimeError("No safely matched resort feeds")
    target=ROOT/"conditions.json"
    prior={}
    try:
        prior_json=json.loads(target.read_text())
        if prior_json.get("schema")==1:prior=prior_json.get("reports",{})
    except (ValueError,OSError):pass
    rows={}
    failures=[]
    with ThreadPoolExecutor(max_workers=5) as pool:
        for rid,report,error in pool.map(fetch_one,matched.items()):
            if report:rows[rid]=report
            else:
                failures.append(f"{rid}: {error}")
                if rid in prior and isinstance(prior[rid],dict):
                    rows[rid]={**prior[rid],"freshness":"stale"}
    fresh_actionable=sum(actionable(x) for x in rows.values())
    if fresh_actionable==0 or len(failures)==len(matched):
        raise RuntimeError("No usable provider observations; declining to publish empty data")
    output={
        "schema":1,
        "generatedAt":datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "coverage":{
            "terrain":sum(x["trails"]["open"] is not None or x["lifts"]["open"] is not None for x in rows.values()),
            "surface":sum(bool(x.get("surface") or x.get("snowConditions")) for x in rows.values()),
            "actionable":fresh_actionable},
        "source":"Icecoast public mountain XML feeds",
        "sourceDocs":"https://icecoast.us/developers/feeds",
        "totalResorts":len(resorts),
        "matched":len(matched),
        "failed":len(failures),
        "count":len(rows),
        "reports":rows}
    target.write_text(json.dumps(output,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print(f"Directory={len(entries)}, matched={len(matched)}, reports={len(rows)}, actionable={fresh_actionable}; errors={len(failures)}")
    for error in failures[:6]:print("Provider error:",error)

if __name__=="__main__":main()
