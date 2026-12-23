## v10.2 Android launcher update

The native APK now offers **Add to home screen** both before setup and in the dashboard. This requests a real Android launcher shortcut, with launcher confirmation where supported. It is not a Chrome installation. Test APKs may have different signing certificates: export an optional crew backup, then uninstall the previous APK if Android refuses an update. Import the JSON after installing. A permanent private release signing key is required for seamless future updates; never publish the key. Shared cloud groups are not active in this build.

# Indy Atlas v10.1 — Automated East Coast Indy Pass dashboard

**Release v10 candidate (December 22, 2026):** multi-facet saved filters, improved resort maps, compact mobile layout, web installability, native adaptive launcher and system bar handling. The v9 collector fetched 55 terrain reports on GitHub; Pages publishing and physical-device acceptance still require validation. No API key, paid map provider, or user-entered trail counts are required for supported mountains.

## v10.1: selectable ranges, two-level sorting, terrain mix

- Check any combination of open-trail intervals (0, 1–5, 6–10, 11–20, 21–30, 31–50, 51–75, 76–100, 101+) and vertical-drop intervals (under 500 ft through 3,000+ ft). Ranges are inclusive and do not overlap. Unknown open counts and missing vertical are not treated as zero.
- Sort by most open trails or lifts, then optionally tie-break by the other metric. Missing or stale terrain sorts after known terrain by default. Saved filters remember both sorts and all selections; earlier custom minimums are preserved.
- The terrain mix shows published green/beginner, blue/intermediate, black/advanced and double-black information. Exact published trail counts and terrain percentages are visibly distinguished; combined advanced categories are marked, missing values remain unknown. The source and date are available in mountain details. The Icecoast public feed does not provide live trail-level difficulty data, so current open trails by rating are not estimated.
- Maintain the sourced catalog in `data/trail_difficulty.json` and run `python scripts/embed_difficulty.py` to update both clients. Static terrain mix is independent of the automated trail/lift report.
- Android package remains unchanged, versionCode 4/versionName 1.3.0. Export a backup before replacing test APKs; signing keys may differ. Hosted website updates without reinstalling.

## What runs by itself

After **one-time publishing** to GitHub Pages, the workflow `.github/workflows/sync-conditions.yml` automatically:

1. Starts on the first push to `main` and again every two hours; no one clicks *Refresh data*.
2. Fetches the free [Icecoast public mountain XML feeds](https://icecoast.us/developers/feeds) on GitHub's runner, not in the visitor's browser. No browser CORS or API key is involved.
3. Matches resorts conservatively, normalizes open/total trails and lifts, measured snowfall/surface, and **original observation times**. Missing stays unknown and stale stays stale. Only a subset of resorts may publish these data.
4. Validates data integrity and refuses to label an empty feed directory as live snow conditions.
5. Deploys both site and `conditions.json` in one **GitHub Pages artifact**. The HTML loads this JSON from its own website origin; every 15 minutes while open, or when the tab becomes visible, it refreshes automatically.
6. Separately, modeled snow forecasts load via Open-Meteo for all 88 destinations when network allows. Forecast estimates are never passed off as resort observations.

The native Android debug APK project is included. Its GitHub build workflow **injects the public hosted JSON URL automatically** at APK compilation; WebView retrieves the same published snapshot through its internal same-origin asset bridge, without a browser CORS error or pasting a URL.

## One-time setup to make live updates actually happen (free)

1. The source is committed in this public repository, including the workflow and Android build.
2. In the repository's **Settings → Pages**, set **Source: GitHub Actions**. Do **not** select `Deploy from a branch`—v10 publishes via the workflow itself.
3. Once files are committed on `main`, the **Auto-collect & publish ski conditions** workflow will start automatically. If the Pages source was set after the initial commit, use **Actions → Auto-collect & publish ski conditions → Run workflow** **once** to bootstrap it. This is initialization, **not a recurring manual task**.
4. After a successful deployment, your dashboard will be at `https://tmoreau123.github.io/indy-atlas/` (adjust if you used a different repo name). Check its header for the count of fresh terrain reports and timestamp. If no currently available Icecoast reports contain actionable conditions, the collector deliberately blocks deployment and displays the failure in Actions—rather than fabricating open trails.
5. Android: **Build test APK** is also triggered on push, or can be run under Actions. Download the `indy-atlas-debug-apk` workflow artifact and install the APK after testing it. This is a **test APK**, not signed for Play Store distribution.

**After setup there is no need to look anything up or update trail counts.** The site and Android app check automatically. The only unavoidable limitation is that a resort which does not publicly provide a usable feed cannot have its actual open trails calculated by the dashboard. Its official resort map/report is linked, and unknown remains unknown.

## Standalone HTML is different

`index.html` can be opened locally for visit tracking, but **downloaded `file://` HTML is not the intended live-data deployment**. Browser restrictions may block fetching other websites, and its bundled `conditions.json` intentionally starts empty. Use the GitHub Pages URL or installed hosted PWA for fully automatic refreshes. Optional Android standalone access has an automatic hosted data URL only when built using the included GitHub workflow.

## v10 improvements

- Filters combine OR within a category and AND across categories, with multiple states, ski disciplines, visit/booking/pass status, trail and lift minimums, open percentage, model snowfall and vertical. Unknown data never counts as zero. Terrain thresholds default to fresh reports; optional older/manual reports are marked in the UI.
- Named filter presets, active filter selections and sorting persist in local device storage and JSON backup. Clear filters does not clear visit records.
- Clicking Map opens the map tab. Verified resort-linked interactive viewers and static resort-published previews are distinguished; unsupported embeds open the resort website. Named trail statuses are not fabricated.
- Compact cards and modal scrolling, explicit close/back buttons, Android system-bar safe insets and hardware-back dismissal.
- Adaptive, round and themed Android app icons; web manifest and service-worker registration allow browser installation after successful Pages publication.
- Shared private group synchronization is a separately approved Firebase workstream, not active in this version. No crew information is sent to any server by v10.

## All previously approved features retained

- 88 Indy East and Mid-Atlantic listings, 65 alpine/mixed plus 23 Nordic, with cards, filtering and details.
- Create 1–10-person crew on first run, rename/add/archive users, visits tracked independently with two included visits per partner (Allied discounts distinguished).
- Resort-owned map and snow-report links, inline embed only when permitted by the mountain. Map tiles from CARTO/OSM/OpenFreeMap are not required.
- Condition tiles and lift counts, resort surface and snow-report timestamps, 48-hour modeled snowfall, upcoming 72-hour forecast.
- Hours and reservation/check-in guide, manual notes as optional fallback, favorites, visit history and plans.
- Crew information stays on device in the **unchanged** `localStorage` key `indy_atlas_east_v2`; exported JSON backups and imports remain compatible. Publishing a public website never uploads crew names/visits.

## Maintenance and known constraints

- GitHub scheduled workflows can be delayed. GitHub may disable scheduled workflows after 60 days of repository inactivity; monitor the site's *last updated* status, or have a repository owner maintain the project periodically. [GitHub documentation](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows).
- Icecoast XML feeds only contain **aggregate** open trail/lift counts, not each named trail's open/closed status. Resort's own interactive map is linked wherever curated; embedding may be blocked by site security policies. Individual trail statuses through a separate paid/credentialed API are **not** included.
- Provider recency is based on the observation timestamp, not just the most recent successful workflow run. The header distinguishes **fresh** trail reports from merely received terrain records. No report is not the same as a closed resort.
- The repository contains the complete source and workflows. Initial publish, browser E2E, and APK compile must be verified in the configured repository. **Do not label production PASS until those tests have succeeded.**
- This is a third-party planning dashboard, not affiliated with Indy Pass. Official reservation rules, hours and day-of mountain conditions may change.

## Project files and tests

- `index.html`: full dashboard for website + Android asset.
- `scripts/sync_conditions.py`: documented public-feed aggregator, timestamps and safe matching.
- `scripts/build_site.py`: deployment integrity gate and minimal published asset assembly.
- `.github/workflows/sync-conditions.yml`: autonomous collection and site deployment.
- `.github/workflows/build-apk.yml`, `android/`: Android test APK building with automatic report URL.
- `tests/`: parser, integration, autopublish, client VM, UI E2E (blocked in this container).

Run `python -m unittest discover -s tests -p 'test_*.py' -v` and `node tests/client_smoke.cjs`; testing synthetic reports does not replace live validation.
