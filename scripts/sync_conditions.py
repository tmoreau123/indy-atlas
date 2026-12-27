#!/usr/bin/env python3
"""Indy Atlas optional no-key report snapshot builder. Uses documented Icecoast public XML feeds.
Not a scraper: /api/v1/feeds/mountains.xml + per-resort documented feeds only.
Unknown and stale fields are not converted to zeros or current observations.
"""
import concurrent.futures
import datetime as dt
import json
import os
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from zoneinfo import ZoneInfo

EASTERN = ZoneInfo("America/New_York")

ROOT = Path(__file__).resolve().parents[1]
DIR = 'https://api.icecoast.us/api/v1/feeds/mountains.xml'
API = 'https://api.icecoast.us/api/v1/feeds/mountains/'
PUBLIC_DIR = 'https://icecoast.us/feeds/mountains.xml'
PUBLIC_API = 'https://icecoast.us/mountains/'
UA = 'IndyAtlas/9 (documented public-feed client; GitHub Pages ski dashboard)'


def read(url, timeout=18):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/xml'})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        content = response.read(3000000)
    return ET.fromstring(content)


def text(n, path):
    if n is None:
        return None
    e = n.find(path)
    return e.text.strip() if e is not None and e.text and e.text.strip() else None


def first(n, paths):
    for p in paths:
        v = text(n, p)
        if v is not None:
            return v
    return None


def number(v):
    if v is None or v == '':
        return None
    try:
        n = float(v)
        return n if n >= 0 and n < 100000 else None
    except ValueError:
        return None


def integer(v):
    n = number(v)
    return int(n) if n is not None and n.is_integer() else None


def attr_or_child(n, field_names):
    if n is None:
        return None
    for f in field_names:
        if f in n.attrib and n.attrib[f] != '':
            return n.attrib[f]
        t = text(n, f)
        if t is not None:
            return t
    return None


def count(n):
    if n is None:
        return {'open': None, 'total': None}
    return {
        'open': integer(attr_or_child(n, ('open','open_count','open_trails','open_lifts'))),
        'total': integer(attr_or_child(n, ('total','total_count','total_trails','total_lifts')))
    }


def normalize_name(name):
    s = (name or '').lower().replace('’',"'").replace('&','and')
    s = re.sub(r'\bmt\.?\b', 'mount', s)
    s = re.sub(r'[^a-z0-9]+',' ',s)
    s = re.sub(r'\b(ski|resort|area|mountain|mount|winter|sports|the)\b',' ',s)
    return ' '.join(s.split())


# Very conservative aliases. Do not guess whether a different mountain with a similar name is identical.
ALIASES = {'saddleback-mountain':'saddleback-mountain', 'cannon-mountain':'cannon'}


def locate(resort, directory):
    by_slug = {e['slug']:e for e in directory}
    alias = ALIASES.get(resort['id'])
    if alias in by_slug:
        return by_slug[alias]
    if resort['id'] in by_slug:
        return by_slug[resort['id']]
    normalized = normalize_name(resort['name'])
    if normalized in {'black','big','white','mountain'}: return None
    exact = [d for d in directory if normalize_name(d['name']) == normalized]
    if len(exact) == 1:
        return exact[0]
    # A differing prefix can match two distinct resorts. Leave such matches unavailable.
    return None


def parse_feed(root):
    if root.tag != 'mountain_feed':
        raise ValueError('Unexpected feed root '+root.tag)
    fn = root.find('freshness')
    cond = root.find('conditions')
    snowfall = cond.find('snowfall') if cond is not None else None
    base = cond.find('base_depth') if cond is not None else None
    traces = {'trails':count(root.find('trails')),'lifts':count(root.find('lifts'))}
    out = {
      **traces,
      'operational': first(cond,['operational_status']),
      'surface': first(cond,['surface_conditions']),
      'snowConditions': first(cond,['snow_conditions']),
      'snowfall': number(snowfall.text.strip() if snowfall is not None and snowfall.text else None),
      'snowfallUnit': snowfall.get('unit') if snowfall is not None else None,
      'snowfallPeriod': snowfall.get('period') if snowfall is not None else None,
      'base': number(base.text.strip() if base is not None and base.text else None),
      'baseUnit': base.get('unit') if base is not None else None,
      'freshness': text(fn,'status') or 'unavailable',
      'observedAt': text(fn,'observed_at'),
      'acceptedAt': text(fn,'accepted_at'),
      'provider': 'Icecoast',
      'providerUrl': None,
    }
    if out['freshness'] not in {'fresh','retained','stale','unavailable'}:
        out['freshness'] = 'unavailable'
    for category in ('trails','lifts'):
        c=out[category]
        if c['total'] is not None and c['open'] is not None and c['open'] > c['total']:
            c['open'] = None  # inconsistent counts are unknown
    return out


def daily_trail_high(previous, observations, now):
    """Keep a single positive observation, never a sum or an inferred all-day zero."""
    best = None
    for point in [previous.get('dailyTrailHigh'), *(
        {**(row.get('trails') or {}), 'observedAt': row.get('observedAt'),
         'provider': row.get('provider')}
        for row in observations
        if row.get('freshness') == 'fresh' and not row.get('terrainUnverified')
    )]:
        if not isinstance(point, dict):
            continue
        count, total = point.get('open'), point.get('total')
        if type(count) is not int or count <= 0:
            continue
        if total is not None and (type(total) is not int or count > total):
            continue
        try:
            stamp = dt.datetime.fromisoformat(point['observedAt'])
        except (KeyError, TypeError, ValueError):
            continue
        if not stamp.tzinfo or stamp > now or stamp.astimezone(EASTERN).date() != now.astimezone(EASTERN).date():
            continue
        if best is None or count > best['open']:
            best = {key: point.get(key) for key in ('open','total','observedAt','provider')}
    return best


def main():
    resorts=json.loads((ROOT/'data/resorts.json').read_text())
    now=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')
    try:
        try:
            directory_xml=read(DIR)
        except (OSError, ValueError, ET.ParseError):
            directory_xml=read(PUBLIC_DIR)
        entries=[]
        for feed in directory_xml.findall('feed'):
            name=text(feed,'name')
            u=text(feed,'url')
            if not name or not u:
                continue
            path=urllib.parse.urlsplit(u).path
            hit=re.fullmatch(r'/mountains/([A-Za-z0-9_-]{1,160})/feed\.xml',path)
            if not hit:continue
            slug=hit.group(1)
            entries.append({'name':name,'slug':slug})
        if len(entries)<1:
            raise ValueError('No documented feeds found in directory')
    except Exception as exc:
        # Do not silently overwrite a previous valid snapshot with empty current data.
        raise SystemExit('Feed directory unavailable: '+str(exc))
    jobs={}
    for r in resorts:
        entry=locate(r,entries)
        if entry:
            jobs[r['id']]=entry['slug']
    print(f'Directory: {len(entries)} feeds; matched {len(jobs)}/{len(resorts)} Indy destinations',flush=True)
    rows={}
    def work(pair):
        id, slug=pair
        try:
            try:
                document=read(API+slug+'.xml')
            except (OSError, ValueError, ET.ParseError):
                document=read(PUBLIC_API+slug+'/feed.xml')
            out=parse_feed(document)
            out['providerUrl']='https://icecoast.us/mountains/'+slug
            return id,out,None
        except Exception as e:
            return id,None,str(e)
    # Retain old rows when an individual upstream feed fails, but mark them stale.
    previous={}
    target=ROOT/'conditions.json'
    if target.exists():
        try:
            old=json.loads(target.read_text())
            if old.get('schema')==1 and isinstance(old.get('reports'),dict):
                previous=old['reports']
        except (ValueError,OSError):
            pass
    errors=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for id, data, err in ex.map(work,jobs.items()):
            if data:
                rows[id]=data
            else:
                errors.append((id,err))
                prior=previous.get(id)
                if isinstance(prior,dict):
                    retained={**prior, 'freshness':'stale', 'snapshotError':'Previous report retained after upstream feed failure'}
                    rows[id]=retained
    # Capture source timestamps before merging. A newer lift-only observation
    # must never re-date yesterday's trails.
    observations = {rid: [row] for rid,row in rows.items()}
    # Add current public state-association observations (nonfatal if source unavailable).
    # The association pages supplement public XML: no API key or manual entry.
    association_added = False
    try:
        from association_reports import fetch_all as fetch_association_reports, combine as merge_public_report
        secondary, secondary_errors = fetch_association_reports()
        approved_ids = {r['id'] for r in resorts}
        for resort_id, report in secondary.items():
            if resort_id in approved_ids:
                observations.setdefault(resort_id, []).append(report)
                rows[resort_id] = merge_public_report(rows.get(resort_id), report)
                association_added = True
        print(f'Association merged: {len(secondary)} reports; errors={secondary_errors}',flush=True)
    except Exception as exc:
        print(f'Nonfatal association feed error: {type(exc).__name__} {str(exc)[:180]}',flush=True)
    # SKI NY publishes additional public alpine reports, including actual
    # surface descriptions. Missing resort timestamps are kept unverified.
    try:
        from ny_reports import fetch_all as fetch_new_york_reports
        ny_rows,ny_errors = fetch_new_york_reports()
        for resort_id,report in ny_rows.items():
            if resort_id in approved_ids:
                observations.setdefault(resort_id, []).append(report)
                rows[resort_id] = merge_public_report(rows.get(resort_id),report)
                association_added = True
        print(f'SKI NY merged: {len(ny_rows)} reports; errors={ny_errors}',flush=True)
    except Exception as exc:
        print(f'Nonfatal SKI NY feed failure: {type(exc).__name__} {str(exc)[:160]}',flush=True)
    # Supplement only with dated public source data when crawl policy permits.
    try:
        from skicentral_reports import fetch_all as fetch_skicentral_reports
        supplemental,supplement_errors=fetch_skicentral_reports()
        for resort_id,report in supplemental.items():
            if resort_id in approved_ids:
                observations.setdefault(resort_id, []).append(report)
                rows[resort_id]=merge_public_report(rows.get(resort_id),report)
                association_added=True
        print(f'SkiCentral merged: {len(supplemental)} reports; errors={supplement_errors}',flush=True)
    except Exception as exc:
        print(f'Nonfatal SkiCentral feed failure: {type(exc).__name__} {str(exc)[:160]}',flush=True)
    if not rows or (len(errors)==len(jobs) and not association_added):
        # A fully failed source should not rewrite the snapshot timestamp as current.
        raise SystemExit('All matched feeds failed: prior snapshot unchanged')
    collected = dt.datetime.now(dt.timezone.utc)
    for rid, row in rows.items():
        high = daily_trail_high(previous.get(rid) or {}, observations.get(rid, []), collected)
        row.pop('dailyTrailHigh', None)
        if high:
            row['dailyTrailHigh'] = high
    terrain=sum(1 for x in rows.values() if x.get('trails',{}).get('open') is not None or x.get('lifts',{}).get('open') is not None)
    surface=sum(1 for x in rows.values() if x.get('surface') or x.get('snowConditions'))
    actionable=sum(1 for x in rows.values() if x.get('trails',{}).get('open') is not None or x.get('lifts',{}).get('open') is not None or x.get('surface') or x.get('snowConditions') or x.get('operational'))
    # A mountain identity/feed record without operational observations is not a condition report.
    if actionable==0:
        raise SystemExit('No actionable mountain conditions in source feeds; refusing empty deployment')
    output={'schema':1,'generatedAt':now, 'coverage':{'terrain':terrain,'surface':surface,'actionable':actionable},
            'source':'Icecoast XML + Ski NH, Ski Vermont, SKI NY and permitted SkiCentral state reports',
            'sourceDocs':'https://icecoast.us/docs/reference/feeds/directory',
            'count':len(rows),'successful':len(rows)-len(errors), 'matched':len(jobs),
            'failed':len(errors),'totalResorts':len(resorts),'reports':rows}
    target.write_text(json.dumps(output,indent=2,sort_keys=True)+'\n')
    print(f'Wrote {len(rows)} feed records: {terrain} terrain counts, {surface} surface, {actionable} actionable; errors={len(errors)}')
    for id,err in errors[:5]: print(f'  {id}: {err}')

if __name__=='__main__':main()
