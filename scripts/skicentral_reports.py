"""Supplementary public SkiCentral state snow reports.

Read-only best-effort state pages, never private endpoints and never user data.
Use explicit state/name identities and original report timestamps.
No guessing of trail counts from percent-open or status labels.
"""
import datetime as dt
import re
import urllib.request
import urllib.robotparser
from zoneinfo import ZoneInfo
from association_reports import Blocks, norm

EASTERN=ZoneInfo("America/New_York")
STATES=("newhampshire","maine","vermont","newyork","massachusetts","connecticut",
        "pennsylvania","westvirginia","virginia","northcarolina","newjersey",
        "tennessee","maryland")
BASE="https://www.skicentral.com/"
NAMES={
 "newhampshire":{"Cannon Mountain":"cannon-mountain","Black Mountain":"black-mountain-ski-area",
                "Waterville Valley":"waterville-valley-resort","Dartmouth Skiway":"dartmouth-skiway",
                "King Pine":"king-pine","Ragged Mountain":"ragged-mountain",
                "Pats Peak":"pats-peak","Tenney Mountain":"tenney-mountain",
                "Whaleback Mountain":"whaleback-mountain"},
 "maine":{"Big Squaw Mountain":"big-moose","Bigrock Mountain":"big-rock-mountain",
          "Black Mountain of Maine":"black-mountain-of-maine","Camden Snow Bowl":"camden-snow-bowl",
          "Lost Valley":"lost-valley","Mt. Abram Ski Resort":"mt-abram",
          "Saddleback Ski Area":"saddleback-mountain"},
 "vermont":{"Bolton Valley":"bolton-valley-resort","Burke Mountain":"burke-mountain",
            "Jay Peak":"jay-peak-resort","Magic Mountain":"magic-mountain",
            "Middlebury Snowbowl":"middlebury-snowbowl",
            "Saskadena Six":"saskadena-six-ski-area","Smugglers Notch":"smugglers-notch-resort"},
 "newyork":{"Belleayre Mountain":"belleayre-mountain","Gore Mountain":"gore-mountain",
            "Whiteface Mountain":"whiteface-mountain","Greek Peak":"greek-peak-mountain-resort",
            "Snow Ridge":"snow-ridge","Swain Resort":"swain-resort",
            "Titus Mountain":"titus-mountain","West Mountain":"west-mountain",
            "Peek 'n Peak":"peek-n-peak"},
 "massachusetts":{"Berkshire East":"berkshire-east-mountain-resort",
                  "Bousquet Mountain":"bousquet-mountain",
                  "Catamount Ski Area":"catamount-mountain-resort"},
 "connecticut":{"Mohawk Mountain":"mohawk-mountain","Powder Ridge":"powder-ridge"},
 "pennsylvania":{"Montage Mountain":"montage-mountain",
                 "Shawnee Mountain":"shawnee-mountain-ski-area","Ski Big Bear":"ski-big-bear",
                 "Bear Creek Ski & Recreation Area":"bear-creek","Blue Knob Ski Resort":"blue-knob-all-season-resort",
                 "Ski SawMill":"ski-sawmill","Spring Mountain":"spring-mountain-adventures"},
 "westvirginia":{"Canaan Valley":"canaan-valley","Winterplace":"winterplace-ski-resort",
                 "White Grass Ski Touring Center":"white-grass-ski-touring"},
 "virginia":{"Bryce Resort":"bryce-resort","Massanutten":"massanutten-resort",
             "Wintergreen":"wintergreen"},
 "northcarolina":{"Cataloochee":"cataloochee-ski-area",
                 "Hatley Pointe":"hatley-pointe"},
 "newjersey":{"Winter4Kids":"winter4kids"},
 "tennessee":{"Ober Mountain":"ober-mountain"},
 "maryland":{"Wisp":"wisp"}
}
STAMP=re.compile(r"Last updated\s*(20\d{2}-\d\d-\d\d)\s+(\d\d:\d\d:\d\d)",re.I)
FIELD=re.compile(r"Primary Surface Conditions\s*:?\s*(?:\|\s*)?(.+)",re.I)
SURFACE_BAD={"", "-", "–", "n/a", "unknown", "conditions", "none"}
def surface_value(lines):
    for i,line in enumerate(lines):
        m=FIELD.search(line)
        if m:
            candidate=m.group(1).strip(" |:\\t")
            if candidate.lower() not in SURFACE_BAD and len(candidate)<=70:
                return candidate
            if i+1<len(lines):
                candidate=lines[i+1].strip(" |:\\t")
                if candidate.lower() not in SURFACE_BAD and len(candidate)<=70:
                    return candidate
    return None

def parse_page(html,state,now=None):
    now=now or dt.datetime.now(dt.timezone.utc)
    p=Blocks();p.feed(html)
    lines=p.lines()
    aliases={norm(k):v for k,v in NAMES.get(state,{}).items()}
    found=[(i,aliases[norm(x)]) for i,x in enumerate(lines) if norm(x) in aliases]
    rows={}
    for j,(i,rid) in enumerate(found):
        end=found[j+1][0] if j+1<len(found) else len(lines)
        subset=lines[i+1:min(i+60,end)]
        s=" ".join(subset)
        m=STAMP.search(s)
        if not m:continue
        try:
            observed=dt.datetime.fromisoformat(m.group(1)+"T"+m.group(2)).replace(tzinfo=EASTERN)
        except ValueError:
            continue
        age=(now-observed.astimezone(dt.timezone.utc)).total_seconds()
        if not -3600<=age<=72*3600:continue
        # Only confirmed published surface/state values, never inferred from weather.
        surface=surface_value(subset)
        closed=bool(re.search(r"\bClosed for Snow Sports\b",s,re.I))
        reopening=next((line.strip(" |:")[:120] for line in subset if "Plan To Open" in line),None)
        operational=("Closed for snow sports" if closed else None)
        if reopening:operational=("Closed; "+reopening) if closed else reopening
        if not (surface or operational):continue
        stamp=observed.astimezone(dt.timezone.utc).isoformat(timespec="seconds")
        rows[rid]={"trails":{"open":None,"total":None},"lifts":{"open":None,"total":None},
          "surface":surface,"snowConditions":None,"operational":operational,
          "snowfall":None,"snowfallUnit":None,"snowfallPeriod":None,
          "base":None,"baseUnit":None,"freshness":"fresh" if age<=24*3600 else "stale",
          "observedAt":stamp,"acceptedAt":now.isoformat(timespec="seconds"),
          "provider":"SkiCentral","providerUrl":BASE+state+"-skireport.html"}
    return rows

def fetch_all():
    parser=urllib.robotparser.RobotFileParser()
    parser.set_url(BASE+"robots.txt")
    try:parser.read()
    except Exception as exc:
        # Do not run against a source if crawl-policy availability is unknown.
        return {},["SkiCentral robots policy unavailable: "+str(exc)[:120]]
    rows={};issues=[]
    for state in STATES:
        url=BASE+state+"-skireport.html"
        if not parser.can_fetch("IndyAtlas",url):
            issues.append(state+": robots policy disallows read");continue
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"IndyAtlas/10.2 personal ski report client","Accept":"text/html"})
            with urllib.request.urlopen(req,timeout=12) as response:raw=response.read(1400000)
            results=parse_page(raw.decode("utf-8","replace"),state)
            rows.update(results)
            print(f"SkiCentral {state}: {len(results)} resort statuses, {sum(bool(r.get('surface')) for r in results.values())} surfaces",flush=True)
        except Exception as exc:
            issues.append(state+": "+type(exc).__name__+" "+str(exc)[:90])
    return rows,issues

if __name__=="__main__":
    reports,issues=fetch_all()
    print(f"SkiCentral probe: {len(reports)} reports; {sum(bool(x.get('surface')) for x in reports.values())} surfaces; issues={issues}")
