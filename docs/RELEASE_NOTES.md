# Indy Atlas v9 — automated hosted conditions

- **Fixes data collection / publication wiring:** One GitHub Actions workflow collects Icecoast public XML feeds, verifies an actionable snapshot, and deploys website + conditions JSON together. No manual JSON copying or separate workflow required; runs on initial push, then every two hours.
- **Prevents fake success:** Collector refuses a dataset with zero actionable reports. UI reports count of resorts with actual measured trail/lift availability, not simply XML records. Failed scheduled jobs leave the previous deployed site unchanged; old data is timestamped and visibly flagged.
- **Automatic live page refresh:** Browser checks same-origin published conditions every 15 minutes while visible, refreshing on tab return. No API keys, no configuration for site visitors.
- **Preserves:** 88 destinations, crew setup, individual two-visit records, maps and resort links, hours, check-in, manual notes, forecast model, storage key `indy_atlas_east_v2`, import/export.
- **Constraints:** Public Icecoast feeds do not cover every resort or every live trail. Official interactive trail maps may block embedding. `file://` cannot guarantee live data access; hosted PWA is the primary fully automated surface. GitHub Pages repo must be created/configured once; real feed run and live-site data require network/GitHub deployment verification.
