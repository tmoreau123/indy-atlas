# Indy Atlas V11 — shared ski-group sync backend prototype

**Status: separate development candidate; not integrated into V10, deployed, or production-tested.** Existing offline dashboard remains authoritative; this folder is a buildable client adapter, Firebase rules and tests. Do not claim the public website or APK syncs until the actual service and user/device flow pass the acceptance gates below.

## Design and ownership

- One private group with individual verified email/password accounts. The group owner creates expiring one-time invite links and revokes invitations/members. Group members may view and edit the whole crew, group name, member pass/archived state, visit ledger and plans. Group members cannot promote themselves, change ownership, issue invites or revoke another member. Ski crew identities are deliberately distinct from sign-in UIDs (the group may track children or people who do not have an app account).
- Public resort reports remain public; private group records never enter GitHub commits, `conditions.json`, build artifacts or analytics.
- Favorites, custom/saved filters, manual resort condition and hour/map overrides, personal preferences, and settings about local report sources remain device-local. A shared group setting is its name, roster, pass types, and archived state. Do not infer that other device-specific settings are shared.
- Firestore documents are per record, not one shared JSON blob. Every completed-day record has a deterministic key `memberId~resortId~ISOday`. Different member/resort/day edits merge independently. Every update carries an expected revision; concurrent changes to the same record produce an explicit conflict rather than silently discarding someone's edit. Delete a visit or plan via a tombstone, and restore only via a deliberate edit to the latest revision.
- Join with a 256-bit cryptographically random, one-time bearer token in a URL fragment. Expiration defaults to 48h, never exceeds seven days (server rules). Firestore rules atomically require both invite consumption and account-specific access creation, block direct outsider reads and owner-role escalation, and deny invite collection listing. Anyone who receives a forwarded *unredeemed* invite can use it after signing in and verifying email; do not post the link publicly. Owner can revoke a link or revoke a member. A consumed link cannot be reused after revocation. Invite tokens and auth credentials are never exported or committed.
- Authenticated, verified identity is required for group access. A new device can discover its group membership via a UID-constrained collection-group query; a public client config is safe only with correct Firebase service restrictions and deployed deny-by-default Firestore rules.
- Usage: Firebase Spark free plan (no billing instrument) supports 50,000 Firestore reads/day and 20,000 writes/day, enough for a small ski group. Password sign-in avoids the 5/day email-link sign-in quota; current Firebase verification email allowance is 1,000/day, password reset 150/day. See primary docs and confirm current quotas before launch. Usage limits may change; never silently enable Blaze/billing. A project, configuration, and internet connection are necessary before sync can work.

## One-time setup (owner; not completed by prototype)

1. Sign in to the Firebase console (https://console.firebase.google.com/), create a project under the owner's account, **keep Spark ($0)**, don't link billing, and disable optional Google Analytics.
2. Authentication → Sign-in providers → enable Email/Password. Add hosted web app domain to authorized domains as needed. Require email verification before all group operations (enforced by rules). Configure Firebase-hosted account-management emails; avoid Google OAuth popup/deep-link requirements for WebView. Do not turn verification off.
3. Create Cloud Firestore (Standard), choose a suitable data location, do not leave permissive test-mode rules deployed. Use the locked-down `firestore.rules` in this folder, including `firestore.indexes.json`. Deploy via authorized CLI only after emulator tests pass: `firebase deploy --only firestore --project <actual-project-id>` (not executed here). Review the project ID before every non-emulator deploy.
4. Register a Web app and copy the Firebase web client config into `firebase-config.mjs` from `firebase-config.example.mjs` (example blank). Restrict the client API key to Firebase APIs and never include a service-account key, Admin SDK or SMTP credentials. No external service account/admin key needed for the client. For production abuse mitigation evaluate Firebase App Check and test compatibility on both web and Android prior to enabling enforcement.
5. Bundle `client.mjs` and `core.mjs` using a JS bundler (e.g., esbuild) as a browser module with the pinned Firebase SDK. Client modules currently use npm bare imports and require bundling; copying them into the HTML or Android assets without bundling will not run. Publish only public project IDs, static JS and standard app assets, not Firebase admin credentials. Keep web/Android app assets in sync. Build Android and verify same feature on real device; JS SDK docs do not expressly list Android WebView as supported.
6. Run all acceptance tests. Only then authorize an in-place integrated release and verify public deployment.

## Integration contract for existing dashboard

The existing V9/V10 `indy_atlas_east_v2` localStorage key must stay intact. Never replace/clear it or upload the local backup on startup. Add a distinct opt-in Shared Group mode and a separate cloud view; keep the original offline dashboard accessible. First-time screen: **Sign in**, **Create private group**, **Join a group** (paste invite, or prefilled from fragment), **Continue locally**. Verification link is sent by Firebase; then call `refreshVerification()`. After sign-in list accessible groups. Trusted-device checkbox is opt-in: if selected auth persistence and pending queue use localStorage; otherwise both are memory and the user must understand pending edits disappear when the tab/app is closed.

Example integration, not an embedded UI:

```js
import {createSharedSync} from './shared-bundle.js';
import {operation,visitKey,projectLegacyView,legacyImportPreview} from './shared-core-bundle.js';
const client=await createSharedSync(firebaseConfig,{trustedDevice:true});
await client.signIn(email,password);
if(!await client.refreshVerification()) {/* present verification UI and stop */}
// owner: show a preview; export the existing local backup; ask before upload
const preview=legacyImportPreview(legacyLocalState);
// Persist newly-created group id as an attempt marker before creating shell so
// recovery does not create another group after a lost response.
const gid=await client.createGroup(preview.groupName);
client.queueMigration(gid,legacyLocalState);
const result=await client.flush(gid);
// Review all failures and queue size before sending invite:
const invitation=await client.issueInvite(gid,hostedAppUri);
// recipient (signed-in and verified): const gid=await client.joinGroup(invitation.href);
const stop=client.subscribeGroup(gid,state=>{
  // Render group data separately, UNSYNCED status from client.pending(gid).list(),
  // and cached/offline status from state.*FromCache flags.
  renderShared(projectLegacyView(localPreferences,state.group,state.members,state.visits,state.plans));
},error=>{ clearSharedView(); showError(error); });
// To add a day, each skier generates their own record.
const v={memberId:'existing-ski-member',resortId:'cannon-mountain',date:'2026-12-20',note:'',deleted:false};
client.queue(gid,operation('visits',visitKey(v.memberId,v.resortId,v.date),v,0));
const updates=await client.flush(gid);
```

- On visit removal, use latest record and expected revision with `deleted:true`. On rename or pass change, per-member `operation('members',memberId,fields,revision)`; group name uses `operation('group',gid,{name},revision)`. Plan edits use generated stable ID under `plans`. No direct group-wide save.
- Durable pending queue stored per account, group, operation ID. Distinct offline edits can queue without conflict; only one pending edit per record at a time on a single tab. Flush on reconnect, focus, and after a user write. Repeated retryable network errors stop the flush; permanent/auth/conflict failures remain visibly pending for explicit review (never discard automatically). Queue must not flush under a different login. For same-record conflict, display both values, let user reconcile against latest revision or discard their pending change with confirmation.
- Apply optimistic UI overlay for queued changes and show "Pending sync"; do not call them shared until confirmed. On sign-out or membership revocation, stop listeners and immediately clear group view/cache in memory; never show another user's pending changes or status. Authorize owner-only access management separately from crew member data.
- URL fragment token is not in server request path/query; **clear the fragment once captured** before loading other third-party content. Do not log or export it. If invite opened on the phone's browser, recipient can paste the invite link/token inside the Android app; no insecure WebView OAuth workaround.
- Migration preview validates IDs, dates, associations and duplicates. Owner explicitly opts in to uploading crew names/visits. Queue replay is append-only/idempotent; import only to a freshly created group, review progress before issuing invite. If interrupted resume same gid after retry; no unsynced or existing group data is silently replaced. Source local JSON remains unchanged.
- Do not introduce remote arbitrary scripting or untrusted embed access to auth tokens: bundle pinned SDK, use a restrictive CSP, no JS injection, sanitize displayed strings and map links. Before shared mode release, review Android's JS bridge and external iframe/security model; user credentials/token should never enter URLs, logs, maps or export.
- Current module does not include visible login/settings forms or an automated connection to V10 HTML, does not implement owner transfer/delete-group administration, and cannot validate a real Android WebView yet. Keep scope honest.

## Test commands

```bash
npm ci --ignore-scripts
npm test
npm run test:rules # local demo project only, requires Java and emulator download
npm run test:integration # local Auth + Firestore demo, actual client adapter
```

Tests: pure core checks no migration side effects, stable IDs/dates, duplicate prevention, same-record revision conflicts, tombstones, queue isolation, fragment invite. Emulator tests assert allow/deny rules, atomic bootstrap/join, invite reuse & unauthorized role change denial, cross-group privacy, member edits, concurrent distinct writes, stale update rejection, revocation. No real account, user data, or external credentials needed. The adapter integration test uses three independently authenticated and verified local emulator users, a private invite, membership discovery, concurrent visits, listening, a revision conflict, and revocation. See TEST_RESULTS.md for observed results.

## Production acceptance gates

- [x] Local core + Firestore emulator policy tests pass (including unsafe atomic operations and verified/unverified cases); actual client adapter passed Auth + Firestore demo integration on rerun. Initial emulator live-listen transport error is documented in TEST_RESULTS.md; actual deployment/device testing still required.
- [ ] Owner creates Spark project, no billing, Firebase Web config supplied, rules and indexes deployed.
- [ ] Two independently verified sign-ins create/join a group via invite; unauthorized group read/write denied; owner can revoke unused invite or membership.
- [ ] Signed-in account discovers group on a second device. Member can change the name/roster or another skier's visit but not group owner or access role.
- [ ] Distinct simultaneous edits from two devices both appear on the other; duplicate same-day writes are idempotent; conflicting note/delete revision displayed for review, no silent loss.
- [ ] Offline pending edit survives trusted-device restart and reconnects; UI distinguishes pending, stale and failed statuses; nontrusted/offlined memory mode warns about not surviving closure.
- [ ] Explicit local migration backup, import preview, preserved crew IDs and visit/plan counts; archived and deleted rows correct; no manual filter/favorites sharing.
- [ ] Real desktop/mobile browser and Android WebView login, secure token handling, invite join, cross-device synchronization and backup/export tested; verified group data isolated from public artifacts.
- [ ] User accepts release; public hosting and APK builds verified separately.

Primary docs: [Firebase Spark pricing](https://firebase.google.com/docs/projects/billing/firebase-pricing-plans), [Auth limits](https://firebase.google.com/docs/auth/limits), [email/password sign-in](https://firebase.google.com/docs/auth/web/password-auth), [Firestore Security Rules](https://firebase.google.com/docs/firestore/security/rules-conditions), [transactions](https://firebase.google.com/docs/firestore/manage-data/transactions), [snapshot listeners](https://firebase.google.com/docs/firestore/query-data/listen), [offline behavior](https://firebase.google.com/docs/firestore/manage-data/enable-offline), [public client config](https://firebase.google.com/docs/projects/api-keys), [JS SDK supported environments](https://firebase.google.com/docs/web/environments-js-sdk).
