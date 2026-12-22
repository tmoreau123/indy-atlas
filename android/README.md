# Android debug app (v10)

This Android WebView wrapper uses the same local HTML and **preserves on-device visit history**. The GitHub Actions `Build test APK` workflow automatically injects the public Github Pages `conditions.json` URL (`INDY_ATLAS_CONDITIONS_URL`) into `BuildConfig.REPORTS_URL`. When WebView fetches its app-local `conditions.json`, the Android asset handler fetches the hosted public JSON over HTTPS and returns it same-origin. No CORS proxy, key or user configuration is needed.

For a local Android Studio build (without GitHub), set `INDY_ATLAS_CONDITIONS_URL=https://YOUR_USER.github.io/YOUR_REPO/conditions.json` in the build environment. Without it, the app uses its bundled empty snapshot / best-effort public feed fallback (not reliable for live reports). The Play Store signing/rollout flow is not configured.

Resort map links open in the phone browser, since third-party interactive maps may forbid WebView embedding. Names/visits remain in the app's local WebView storage and are not shared with the hosted website or other phones. The app's JSON backup/import is the migration path.

The APK includes a resource-backed Indy Atlas label and regular, round, adaptive (Android 8+) and themed monochrome (Android 13+) launcher icons. Android may put an installed app in the app drawer without automatically adding a shortcut to the home screen. Search the app drawer for Indy Atlas; long-press and drag it to the home screen if desired.

A debug APK can update an earlier APK in place only if both use the same signing certificate. Independent GitHub-hosted debug builds can generate different keys. Export the crew JSON backup before attempting an update; if Android rejects the update due to a signing mismatch, uninstalling the prior app removes its locally stored visits, so keep the backup and import it into the replacement app. Never uninstall before exporting a backup.

On Android 15 and other edge-to-edge devices, the native activity reserves the status bar, navigation bar, cutout and keyboard insets before laying out the WebView. Its Android Back action first asks the dashboard to dismiss an open modal, then falls back to the WebView history or normal activity navigation. Native map links open in an external browser rather than exposing the backup bridge to remote content.

Actual v10 Android Gradle build and device behavior remain unverified in this environment. Test the APK in portrait and landscape, with gesture and three-button navigation if available: the top close button, card actions and keyboard must remain visible, Back must close an open detail/settings dialog before leaving the activity, and the icon must be present in the launcher drawer.
