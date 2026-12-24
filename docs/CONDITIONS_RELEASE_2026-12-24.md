# Indy Atlas v10.2 — Automatic Conditions Coverage, December 23/24 2026

## Production outcome
- Main branch release: `c9d332e3564f45183e3abc32e5d61e1acab9f035`.
- Public hosted dashboard: https://tmoreau123.github.io/indy-atlas/
- Hosted conditions workflow is fully automatic every two hours. Pages publishes the validated report JSON and website together, and the client polls every 15 minutes while visible.
- **Live successful pipeline:** https://github.com/tmoreau123/indy-atlas/actions/runs/51513565259
- **Browser regression:** https://github.com/tmoreau123/indy-atlas/actions/runs/51513565296
- **Android debug APK compile:** https://github.com/tmoreau123/indy-atlas/actions/runs/51513565258

## Actual live source coverage (Dec 23 11:59 PM ET / Dec 24 UTC)
- 88 East/Mid-Atlantic Indy destinations cataloged.
- 69 report records; 68 with actionable observations.
- 63 include reported trails or lift counts, versus 55 from the original Icecoast-only production feed.
- 22 include published surface/snow-condition descriptions, versus zero originally.
- Fetch errors: 0 in the successful integration test run.
- Still unavailable: 25 without reported trail/lift count, 66 without reported surface; 20 without actionable operational observations.
- No 0, open/closed, snowfall, or trail-status data are invented when source values are absent.

## Source adapters and fidelity
1. Public Icecoast XML mountain directory and keyless per-mountain reports.
2. Public Ski NH alpine and Nordic reports (including specific operator closure/reopening notices).
3. Public Ski Vermont reports.
4. SKI NY five regional public condition pages; no resort observation timestamps, so counts are explicitly marked *unverified* rather than automatically fresh.
5. SkiCentral state reports where robot/crawl policy permits retrieval. Only actual dated observations no more than 72h old are considered for secondary surface/operational data. Dated SkiCentral observations never overwrite newer resort-reported Icecoast counts without verified superiority.

Resort websites are authoritative. Open/total aggregates are not individual named trail-status overlays; official resort maps remain linked. Cross-origin map iframe limitations are handled by opening the official report externally.

## Verification / release disposition
- Live fetch → normalization → freshness/identity validation → Pages deployment: PASS.
- Client smoke, 4-person onboarding, filters, map handling, browser regression: PASS in the referenced GitHub CI.
- Android APK compilation: PASS in GitHub CI. Actual Android handset installation and usability: NOT VERIFIED.
- Feed accuracy against every official resort at the exact same observation time: NOT VERIFIED. Third-party providers may disagree; do not represent 100% coverage or authoritative live updates for unsupported resorts.
- **Conditional production release:** users can use automated reports without manual entry where published; unsupported fields are identified as unavailable rather than faked.

## Preservation and rollback
- Existing `index.html` and `android/app/src/main/assets/index.html` remain byte-identical.
- Device-local storage key `indy_atlas_east_v2` and all existing crew/visit history schemas preserved; no migrations or deletion.
- The pre-enhancement v10.2 source remains available from commit `947d46aa1a5166c8fedc2cec847425ec92e9e511`.
- Only public ski-condition data, source URLs and timestamps are published; no user identities, signing keys, or private crew records are collected or transmitted.
