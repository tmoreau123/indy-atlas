#!/usr/bin/env python3
"""Embed the reviewed public terrain-difficulty catalog in both offline clients."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def main():
    data = json.loads((ROOT / 'data/trail_difficulty.json').read_text())
    p = ROOT / 'index.html'
    html = p.read_text()
    payload = json.dumps(data, ensure_ascii=True, separators=(',', ':'), sort_keys=True).replace('<', '\\u003c')
    html, count = re.subn(r'const TRAIL_DIFFICULTY = .*?;\nconst FEED_DIRECTORY', lambda _: 'const TRAIL_DIFFICULTY = ' + payload + ';\nconst FEED_DIRECTORY', html, count=1)
    if count != 1:
        raise ValueError('Could not locate TRAIL_DIFFICULTY declaration')
    p.write_text(html)
    (ROOT / 'android/app/src/main/assets/index.html').write_text(html)

if __name__ == '__main__':
    main()
