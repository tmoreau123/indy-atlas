"""Public Ski NH and Ski Vermont resort reports, with conservative identity/time matching.
Do not infer open=0 from a closure notice or treat retrieval time as observation time.
"""
import datetime as dt
import re
import urllib.request
from html.parser import HTMLParser
from zoneinfo import ZoneInfo

EASTERN = ZoneInfo("America/New_York")
SOURCES = {"Ski NH": "https://www.skinh.com/conditions?resortType=AL",
           "Ski NH Nordic": "https://www.skinh.com/conditions?resortType=XC",
           "Ski Vermont": "https://skivermont.com/conditions"}
NH = {"Attitash Mountain":None,"Bretton Woods":None,"Cannon Mountain":"cannon-mountain",
"Cranmore Mountain Resort":None,"Crotched Mountain":None,"Dartmouth Skiway":"dartmouth-skiway",
"Gunstock Mountain Resort":None,"King Pine":"king-pine","Loon Mountain Resort":None,
"McIntyre Ski Area":"mcintyre-ski-area","Mount Sunapee":None,"Pats Peak":"pats-peak",
"Ragged Mountain Resort":"ragged-mountain","Tenney Mountain":"tenney-mountain",
"Waterville Valley Resort":"waterville-valley-resort","Whaleback Mountain":"whaleback-mountain",
"Wildcat Mountain":None}
NORDIC_NH = {
 "Eastman Cross Country":"eastman-cross-country",
 "Franconia Village XC Ski Center":"franconia-village-xc-ski-area",
 "Great Glen Trails":"great-glen-trails-outdoor-center",
 "Jackson Ski Touring Foundation":"jackson-xc"
}
VT = {"Bolton Valley":"bolton-valley-resort","Brattleboro Ski Hill":None,
"Bromley Mountain Resort":None,"Burke Mountain Resort":"burke-mountain",
"Jay Peak":"jay-peak-resort","Killington":None,"Lyndon Outing Club":None,"Mad River Glen":None,
"Magic Mountain":"magic-mountain","Middlebury Snowbowl":"middlebury-snowbowl",
"Mount Snow Resort":None,"Northeast Slopes":None,"Okemo":None,"Pico Mountain":None,"Quechee":None,
"Saskadena Six":"saskadena-six-ski-area","Smugglers’ Notch Resort":"smugglers-notch-resort",
"Stowe":None,"Stratton":None,"Sugarbush":None,"Blueberry Lake Nordic Center":None,
"Brattleboro Outing Club":None,"Camel's Hump Nordic Ski Area":None,
"Craftsbury Outdoor Center":None,"Grafton Trails & Outdoor Center":None,
"Jay Peak Cross Country":None,"Memphremagog Trails":None,"Mountain Top Resort":None,
"Prospect Mountain Nordic Ski Center":None,"Rikert Outdoor Center":"rikert-nordic-center",
"Stowe Cross Country":None,"Viking Nordic Center":None,
"von Trapp Family Lodge & Resort XC Ski Center":"trapp-family-lodge",
"Wild Wings Ski Touring Center":None,
"Woodstock Inn & Resort Nordic Center":"woodstock-nordic-center"}

class Blocks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts=[]; self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style","noscript","svg"): self.skip+=1
        elif not self.skip and tag in ("br","p","div","section","article","li","tr","h1","h2","h3","h4","h5","h6"): self.parts.append("\n")
    def handle_endtag(self,tag):
        if tag in ("script","style","noscript","svg"): self.skip=max(0,self.skip-1)
        elif not self.skip and tag in ("p","div","section","article","li","tr","h1","h2","h3","h4","h5","h6"): self.parts.append("\n")
    def handle_data(self,data):
        if not self.skip:self.parts.append(data)
    def lines(self):
        return [re.sub(r"\s+"," ",s).strip() for s in "".join(self.parts).replace("\xa0"," ").splitlines() if s.strip()]

def norm(s):
    return re.sub(r"\s+"," ",s).strip(" -:\u2013\u2014").casefold().replace("\u2019","'")

def observation(segment):
    m=re.search(r"Last Updated\s*:?\s*(\d{1,2})\.(\d{1,2})\.(20\d{2})\s*(\d{1,2}):(\d{2})\s*(am|pm)",segment,re.I)
    if m:
        mm,dd,yy,h,minute=map(int,m.groups()[:5])
        h=h%12+(12 if m.group(6).lower()=="pm" else 0)
        try:return dt.datetime(yy,mm,dd,h,minute,tzinfo=EASTERN)
        except ValueError:return None
    m=re.search(r"\b(20\d{2})-(\d{2})-(\d{2})\s+(\d{2}):(\d{2}):(\d{2})",segment)
    if m:
        try:return dt.datetime(*map(int,m.groups()),tzinfo=EASTERN)
        except ValueError:return None
    return None

def counts(s,noun):
    patterns=[rf"\b(\d{{1,3}})\s+of\s+(\d{{1,3}})\s+{noun}\b",
              rf"\b(\d{{1,3}})\s*/\s*(\d{{1,3}})\s+{noun}\b",
              rf"\b{noun.rstrip('s')}\s+Status:\s*open:\s*(\d{{1,3}}),?\s*total:\s*(\d{{1,3}})"]
    for pat in patterns:
        m=re.search(pat,s,re.I)
        if m:
            op,total=map(int,m.groups())
            if 0<=op<=total<=600:return {"open":op,"total":total}
    return {"open":None,"total":None}

def parse_one(segment,source,now):
    obs=observation(segment)
    if obs and (obs-now).total_seconds()>3600:return None
    age=(now-obs).total_seconds() if obs else None
    # Winter-status observations older than two weeks cannot describe current
    # resort operations. This avoids obsolete spring "Opening soon" notices.
    if age is not None and age>14*86400:return None
    freshness="fresh" if age is not None and -3600<=age<=86400 else "stale" if age is not None else "unavailable"
    trails,lifts=counts(segment,"Trails"),counts(segment,"Lifts")
    m=re.search(r"\bConditions\s*:\s*([A-Za-z][A-Za-z /&-]{2,55})(?=\s+(?:Last Updated|Last Check|New Snow|Snow Report|Snowfall|Base:)|$)",segment,re.I)
    surface=m.group(1).strip() if m else None
    if surface and surface.casefold() in ("report","unavailable","n/a"): surface=None
    m=re.search(r"\b(?:Reopen|Plan to Open)\s+(\d{1,2})/(\d{1,2})\b",segment,re.I)
    operational="Plans to reopen "+m.group(1)+"/"+m.group(2) if m else None
    if not operational and re.search(r"\bOpening Soon for Snow Sports\b",segment,re.I):
        operational="Opening soon; date not reported"
    if not any((trails["open"] is not None,lifts["open"] is not None,surface,operational)):
        return None
    return {"trails":trails,"lifts":lifts,"surface":surface,"operational":operational,
            "snowConditions":None,"snowfall":None,"snowfallUnit":None,"snowfallPeriod":None,
            "base":None,"baseUnit":None,"freshness":freshness,
            "observedAt":obs.astimezone(dt.timezone.utc).isoformat(timespec="seconds") if obs else None,
            "acceptedAt":now.astimezone(dt.timezone.utc).isoformat(timespec="seconds"),
            "provider":source,"providerUrl":SOURCES[source]}

def parse_page(html,source,now=None):
    now=now or dt.datetime.now(dt.timezone.utc)
    parser=Blocks();parser.feed(html)
    lines=parser.lines()
    alias={norm(k):v for k,v in ((NH | NORDIC_NH) if source.startswith("Ski NH") else VT).items()}
    positions=[(i,alias[norm(line)]) for i,line in enumerate(lines) if norm(line) in alias]
    reports={}
    for i,(pos,resort_id) in enumerate(positions):
        if not resort_id:continue
        end=positions[i+1][0] if i+1<len(positions) else min(len(lines),pos+35)
        segment=" ".join(lines[pos+1:min(end,pos+35)])
        row=parse_one(segment,source,now)
        if row and (resort_id not in reports or (row["observedAt"] or "")>(reports[resort_id]["observedAt"] or "")):
            reports[resort_id]=row
    return reports

def fetch_all():
    reports={};errors=[]
    for source,url in SOURCES.items():
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"IndyAtlas/10.2 (ski report client)","Accept":"text/html"})
            with urllib.request.urlopen(req,timeout=16) as response: raw=response.read(1300000)
            rows=parse_page(raw.decode("utf-8","replace"),source)
            reports.update(rows)
            print(f"{source}: {len(rows)} reports; {sum(bool(r.get('surface')) for r in rows.values())} surface",flush=True)
        except Exception as exc:
            errors.append(f"{source}: {type(exc).__name__} {str(exc)[:140]}")
    return reports,errors

def is_newer(x,y):
    if not x or not y:return bool(x and not y)
    try:
        a=dt.datetime.fromisoformat(x.replace("Z","+00:00"))
        b=dt.datetime.fromisoformat(y.replace("Z","+00:00"))
        return a>=b
    except (TypeError,ValueError):return False

def combine(base,incoming):
    """Merge only fresher counts. A web-page fetch is not a resort update timestamp."""
    if not base:
        out=incoming.copy()
        if (incoming.get("trails",{}).get("open") is not None or
            incoming.get("lifts",{}).get("open") is not None) and not incoming.get("observedAt"):
            out["terrainUnverified"]=True
        if incoming.get("surface"):
            out["surfaceUnverified"]=not bool(incoming.get("observedAt"))
            out["surfaceObservedAt"]=incoming.get("observedAt")
            out["surfaceSource"]=incoming.get("provider")
            out["surfaceSourceUrl"]=incoming.get("providerUrl")
        return out
    out=base.copy()
    newer=bool(incoming.get("observedAt") and is_newer(incoming["observedAt"],base.get("observedAt")))
    for field in ("trails","lifts"):
        add=incoming.get(field) or {};prev=out.get(field) or {}
        if add.get("open") is not None and (prev.get("open") is None or newer):
            out[field]=add
    for field in ("surface","snowConditions","operational"):
        if incoming.get(field) and (not out.get(field) or newer):
            out[field]=incoming[field]
    if incoming.get("surface") and (not base.get("surface") or newer):
        out["surfaceSource"]=incoming["provider"]
        out["surfaceSourceUrl"]=incoming["providerUrl"]
        out["surfaceObservedAt"]=incoming.get("observedAt")
        out["surfaceUnverified"]=not bool(incoming.get("observedAt"))
    # Preserve the trail observation time when an association reports only
    # surface or a reopening notice. Never make older counts appear freshly checked.
    count_updated=any(
        incoming.get(field,{}).get("open") is not None and
        (base.get(field,{}).get("open") is None or newer)
        for field in ("trails","lifts")
    )
    if incoming.get("operational") and (not base.get("operational") or newer):
        out["operationalObservedAt"]=incoming.get("observedAt")
        out["operationalSource"]=incoming.get("provider")
        out["operationalSourceUrl"]=incoming.get("providerUrl")
    if count_updated:
        out["terrainUnverified"]=not bool(incoming.get("observedAt"))
    if newer and count_updated:
        for field in ("freshness","observedAt","acceptedAt","provider","providerUrl"):
            out[field]=incoming[field]
    return out

if __name__=="__main__":
    rows,issues=fetch_all()
    print(f"Association probe: {len(rows)} report(s), {sum(bool(r.get('surface')) for r in rows.values())} surface(s), issues={issues}")
