# Android debug app (v9)

This Android WebView wrapper uses the same local HTML and **preserves on-device visit history**. The GitHub Actions `Build test APK` workflow automatically injects the public Github Pages `conditions.json` URL (`INDY_ATLAS_CONDITIONS_URL`) into `BuildConfig.REPORTS_URL`. When WebView fetches its app-local `conditions.json`, the Android asset handler fetches the hosted public JSON over HTTPS and returns it same-origin. No CORS proxy, key or user configuration is needed.

For a local Android Studio build (without GitHub), set `INDY_ATLAS_CONDITIONS_URL=https://YOUR_USER.github.io/YOUR_REPO/conditions.json` in the build environment. Without it, the app uses its bundled empty snapshot / best-effort public feed fallback (not reliable for live reports). The Play Store signing/rollout flow is not configured.

Resort map links open in the phone browser, since third-party interactive maps may forbid WebView embedding. Names/visits remain in the app's local WebView storage and are not shared with the hosted website or other phones. The app's JSON backup/import is the migration path.

Actual Android Gradle build and device behavior remain unverified here.
