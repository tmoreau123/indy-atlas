# v10.2 — Native Android launcher (2026-12-23)

- Requests a native pinned shortcut using the existing launcher artwork and activity, not a Chrome PWA. Buttons on onboarding and dashboard. Launcher support and actual acceptance depend on device.
- Native WebView blocks remote frames from accessing the native bridge. Open official interactive map links in the browser if embedding is unavailable.
- APK version 1.4.0/versionCode 5. Group records and storage key unchanged. Firebase sync and permanent release signing are pending.

---

# v10.1 — Terrain comparisons (2026-12-22)

- Multiple nonoverlapping ranges for reported open trails and vertical drop, combined using OR within a group and AND across groups.
- Two-level sorting, unknown-last ordering, persisted presets and backward-compatible custom minimums.
- Published total trail difficulty counts or percentages, with linked provenance, explicit combined advanced and unavailable data. No inferred current open difficulty breakdown.
- Existing storage key, visit data, Android package and maps retained. New Android version 1.3.0/versionCode 4.

---

# v10 — UX and installation candidate (2026-12-22)

- Faceted multi-select filter groups, thresholds for trails/lifts open and percent, model snowfall and vertical, sort by terrain, persistent named presets.
- Direct map-tab navigation, 3 verified resort-linked viewers, 17 static map artwork previews, 35 resort-specific source records; remaining resorts use an explicit external official/Indy link.
- Separate scrollable modal body, compact cards and persistent Back button; native safe-area/IME insets and hardware back.
- PWA manifest, service worker install hooks, native launcher resources and versionCode 3 / versionName 1.2.0. Same package ID and crew storage schema.
- Firebase group sync approved in principle but not active in v10. Private records stay local.
- Regression: non-browser Python tests, client/filter/map VM tests passed locally. Runner E2E browser regression added. APK and device checks pending. Do not replace existing debug APK without exporting backup; signing certificate may differ.

---

# Indy Atlas v9 — automated hosted conditions

- **Fixes data collection / publication wiring:** One GitHub Actions workflow collects Icecoast public XML feeds, verifies an actionable snapshot, and deploys website + conditions JSON together. No manual JSON copying or separate workflow required; runs on initial push, then every two hours.
- **Prevents fake success:** Collector refuses a dataset with zero actionable reports. UI reports count of resorts with actual measured trail/lift availability, not simply XML records. Failed scheduled jobs leave the previous deployed site unchanged; old data is timestamped and visibly flagged.
- **Automatic live page refresh:** Browser checks same-origin published conditions every 15 minutes while visible, refreshing on tab return. No API keys, no configuration for site visitors.
- **Preserves:** 88 destinations, crew setup, individual two-visit records, maps and resort links, hours, check-in, manual notes, forecast model, storage key `indy_atlas_east_v2`, import/export.
- **Constraints:** Public Icecoast feeds do not cover every resort or every live trail. Official interactive trail maps may block embedding. `file://` cannot guarantee live data access; hosted PWA is the primary fully automated surface. GitHub Pages repo must be created/configured once; real feed run and live-site data require network/GitHub deployment verification.
