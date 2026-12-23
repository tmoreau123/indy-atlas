# Indy Atlas v9 QA — 2026-12-22

## Acceptance and observed results

| Scenario | Result | Evidence / caveat |
| --- | --- | --- |
| Keep v8 mountain and crew functionality | PASS in Node simulation | 88 unique resorts; 65 alpine/mixed; 4-person creation, missing name handling, legacy visit state, manually entered reports, map links and hosted condition parsing. |
| Parse public resort XML without inventing unavailable values | PASS with XML fixtures | Valid counts, absent/invalid totals, staleness, units; ambiguous mountain-name matches left unmatched. |
| Handle partial source failures | PASS with simulated HTTP failures | Individual feed fallback and retention as stale in collector unit test. |
| Block deployment of empty or stale condition snapshot | PASS with fixtures | No site staged with no actual operational fields or snapshot older than three hours. |
| Publish initial/scheduled snapshot as one artifact | PASS static workflow checks | `push` + 2-hour `schedule` -> collector -> validator -> GitHub Pages upload + deploy. **Workflow not executed on GitHub.** |
| Refresh live dashboard data automatically | PASS implementation/syntax checks | Same-origin `conditions.json`, client update every 15 minutes / tab visibility. **Provider/network browser path unverified.** |
| Android APK reads hosted JSON automatically without CORS | PASS static source/URL injection checks | `BuildConfig.REPORTS_URL` from GitHub workflow and internal `conditions.json` interception. **Actual APK compilation/device use unverified.** |
| Full Chromium desktop/mobile E2E | SKIPPED / UNVERIFIED | Browser reports `ERR_BLOCKED_BY_ADMINISTRATOR` on navigation in this runtime. |
| Real current Icecoast feeds | BLOCKED / UNVERIFIED | Network DNS failure from container; cannot demonstrate working live reports or coverage. |
| Live hosted site | BLOCKED / UNVERIFIED | GitHub connected but no accessible repository to deploy into. |
| Individual trail-level open/closed status | EXCLUDED | Public XML only has aggregate totals; official resort maps linked. |

**Executed:** 17 Python tests passed, one Chromium test class skipped; Node client logic passed; JavaScript syntax passed. External independent specialist review unavailable; separate internal self-review performed. Overall: **release candidate, production BLOCKED** pending live source, hosted Pages and APK verification.

## Production acceptance checks

1. Inspect GitHub Actions log: actual Icecoast directory, >0 matched feeds and >0 actionable reports. Fail rather than fake zero when unavailable.
2. Open live `https://.../conditions.json`, inspect `generatedAt`, `coverage`, original timestamps and at least 3 representative resort counts against the canonical source pages.
3. Verify the public dashboard shows fresh/stale statuses and auto-updates after at least one scheduled run; verify it does not require user configuration.
4. Create four-person crew, add visits, reload, save/restored states and export/import on desktop and mobile.
5. Build and install debug APK, confirm its remote conditions sync without manual URL, website external map opening, Android JSON backup/import.
6. Confirm no user identities or visit histories are being published in the public repository.

## Repository deployment candidate update

December 22, 2026: live collection from the public Icecoast XML directory succeeded (3,106 published feeds; 60 matching Indy destinations, 55 reporting trail or lift counts, 51 fresh terrain records, 4 stale, 0 surface descriptions, 0 request failures). Provider accuracy still requires spot checks. Original source snapshot remains intentionally blank in Git; the workflow collects and publishes current observations. Independent review identified cross-run retention and Android API compatibility issues; the workflow now attempts to restore the previously published snapshot and Android uses a bounded buffered reader compatible with API 26. All 18 non-browser Python tests and the client smoke test rerun passed. Local Chromium launch is unavailable. Live GitHub Pages deployment and APK build/install still need verification.


## v10.1 terrain comparison acceptance (2026-12-22)

- Actual Node client, filter, and map regressions passed, including an independent new range/preset test: partition endpoints, logical OR/AND, valid zero vs stale/missing, unknown-last sorting, secondary tie-break, backward compatibility and old visit preservation.
- All 19 non-browser Python tests passed including exact 65-resort difficulty catalog coverage, data provenance, valid ranges and identical Android/web clients.
- Difficulty data: 65/65 alpine and mixed areas have source-linked published terrain breakdowns (15 counts, 50 percentages). Only six separate advanced/expert categories; remaining entries expose a combined advanced figure. Published inventories may differ; never infer per-difficulty open counts. 23 Nordic-only destinations are distinguished.
- New actual browser regression cases check mobile controls, sorting, saved presets, reload, overflow and terrain difficulty UI. Local Chromium binary absent; GitHub Actions acceptance required. Physical-device Android install remains unverified.
