"""Public SKI NY region snow reports; source pages do not expose per-resort
observation timestamps. Do not label scrape time as a resort observation.
Only display a field if the resort's public page reported it.
"""
import datetime as dt
import re
import urllib.request
from association_reports import Blocks, norm

BASE="https://www.iskiny.com/mountains/snow-reports/"
REGIONS=("adirondacks-region/","catskills-region/","central-ny-region/",
         "hudson-valley-region/","western-ny-region/")
# Explicit name-to-Indy IDs; there is no loose string matching.
NAMES={
 "Gore Mt.":"gore-mountain","Maple Ski Ridge":"maple-ski-ridge",
 "Mt. Pisgah Recreation Center":"mt-pisgah","Mt. Van Hoevenberg XC":"mt-van-hoevenberg",
 "Titus Mt.":"titus-mountain","West Mountain":"west-mountain",
 "Whiteface Mt.":"whiteface-mountain","Belleayre Mt.":"belleayre-mountain",
 "Cazenovia Ski Club":"cazenovia-ski-club","Dry Hill Ski Area":"dry-hill-ski-area",
 "Greek Peak Mountain Resort":"greek-peak-mountain-resort",
 "Skaneateles Ski Club":"skaneateles-ski-club",
 "Snow Ridge Resort":"snow-ridge","Buffalo Ski Center":"buffalo-ski-club",
 "Hunt Hollow Ski Club":"hunt-hollow-ski-club",
 "Catamount Ski Area":"catamount-mountain-resort",
 "Peek'n Peak":"peek-n-peak","Peek 'n Peak Resort":"peek-n-peak",
 "Peek’n Peak Resort":"peek-n-peak","Swain Resort":"swain-resort",
}
ALIAS={norm(name):resort_id for name,resort_id in NAMES.items()}

def value_after(lines,label):
    target=label.casefold()
    for i,line in enumerate(lines):
        clean=line.strip()
        if clean.casefold().startswith(target):
            # The SKI NY production HTML renders paired <span> labels and
            # <span> values with no whitespace separator. Example:
            # "Surface ConditionsFrozen Granular / Loose Granular".
            inline=clean[len(label):].strip(" :\\t")
            if inline and inline not in ("-", "–", "N/A", "n/a"):
                return inline
            if inline in ("-", "–", "N/A", "n/a"):return None
            for next_line in lines[i+1:i+4]:
                value=next_line.strip()
                if value and value not in ("-", "–", "N/A", "n/a"):
                    return value
            break
    return None

def number_field(lines,label):
    v=value_after(lines,label)
    return int(v) if v and re.fullmatch(r"\d{1,3}",v) else None

def source_status(lines,name_idx):
    # Status is the short operational sentence preceding the Current Conditions header.
    for line in lines[name_idx+1:name_idx+5]:
        if norm(line)=="current conditions":break
        note=line.strip()
        if (re.search(r"\b(closed|reopen|plan to open|opening|delayed|temporarily)\b",note,re.I)
            and len(note)<=180):
            return note[:110]
    return None

def parse_region(html,url,now=None):
    now=now or dt.datetime.now(dt.timezone.utc)
    p=Blocks();p.feed(html)
    lines=p.lines()
    chunks=[];current=[]
    for line in lines:
        if norm(line)=="view mountain":
            chunks.append(current);current=[]
        else:current.append(line)
    rows={}
    for chunk in chunks:
        hits=[(i,ALIAS[norm(line)]) for i,line in enumerate(chunk) if norm(line) in ALIAS]
        if len(hits)!=1:continue
        i,resort_id=hits[0]
        section=chunk[i:]
        trails=number_field(section,"Trails Open")
        lifts=number_field(section,"Lifts Open: Day")
        surface=value_after(section,"Surface Conditions")
        if surface and (len(surface)>70 or norm(surface) in ("surface conditions","current conditions","hours","other conditions")):
            surface=None
        operational=source_status(chunk,i)
        if trails is None and lifts is None and not surface and not operational:continue
        # SKI NY pages do not publish an explicit report timestamp; count 0 is
        # an actual page value, but observation time must remain unverified.
        out={"trails":{"open":trails,"total":None},
             "lifts":{"open":lifts,"total":None},
             "surface":surface,"snowConditions":None,"operational":operational,
             "snowfall":None,"snowfallUnit":None,"snowfallPeriod":None,
             "base":None,"baseUnit":None,"freshness":"unavailable","observedAt":None,
             "acceptedAt":now.isoformat(timespec="seconds"),
             "provider":"SKI NY","providerUrl":url}
        rows[resort_id]=out
    return rows

def fetch_all():
    rows={}; errors=[]
    for region in REGIONS:
        url=BASE+region
        try:
            req=urllib.request.Request(url,headers={"User-Agent":"IndyAtlas/10.2 public report client","Accept":"text/html"})
            with urllib.request.urlopen(req,timeout=16) as response:raw=response.read(1400000)
            data=parse_region(raw.decode("utf-8","replace"),url)
            rows.update(data)
            print(f"SKI NY {region}: {len(data)} reports, {sum(bool(x.get('surface')) for x in data.values())} surface",flush=True)
        except Exception as exc:
            errors.append(f"{region}: {type(exc).__name__} {str(exc)[:120]}")
    return rows,errors

if __name__=="__main__":
    reports,issues=fetch_all()
    print(f"SKI NY probe: {len(reports)} reports; {sum(bool(x.get('surface')) for x in reports.values())} surfaces; errors={issues}")
