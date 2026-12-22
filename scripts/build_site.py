#!/usr/bin/env python3
"""Package only the public site files after verifying that the collector produced actionable current data."""
import datetime as dt
import json
import shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def main():
    source=json.loads((ROOT/'conditions.json').read_text())
    date=dt.datetime.fromisoformat(source['generatedAt'].replace('Z','+00:00'))
    age=(dt.datetime.now(dt.timezone.utc)-date).total_seconds()
    if source.get('schema')!=1 or not 0<=age<=10800:
        raise ValueError('Conditions snapshot missing or older than 3 hours')
    reports=source.get('reports',{})
    if not reports or not any(
      r.get('trails',{}).get('open') is not None or r.get('lifts',{}).get('open') is not None
      or r.get('surface') or r.get('snowConditions') or r.get('operational')
      for r in reports.values()):
        raise ValueError('Snapshot has no reported mountain conditions: will not deploy blank data')
    public=ROOT/'_site'
    if public.exists():shutil.rmtree(public)
    public.mkdir()
    for name in ('index.html','conditions.json','manifest.webmanifest','sw.js','.nojekyll'):
        shutil.copy2(ROOT/name,public/name)
    shutil.copytree(ROOT/'icons',public/'icons')
    print(f'Validated and staged {len(reports)} resort feed records; {source.get("coverage",{})}')

if __name__=='__main__':main()
