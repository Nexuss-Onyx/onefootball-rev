# Security rating — OneFootball TV (`de.motain.iliga` 1.6.3, Android TV shell)

## Overall: **4 / 10**

Scoring is evidence-based on the static artifacts cited in `EVIDENCE_INDEX.md`. This rates the *client as shipped* (native shell + its trust in the remote web app), not OneFootball's server-side security, which was not tested (no runtime/API probing was performed).

## Rubric

Each dimension 0–10 (10 = strong). Overall = rounded mean of dimensions.

| # | Dimension | Score | Basis (evidence) |
|---|---|---|---|
| 1 | Transport security | **2** | `usesCleartextTraffic=true`, no `networkSecurityConfig`, no app-level cert pinning (`CRYPTO_LAYERS.md` §3). HTTPS is used for the real API/stream URLs, but policy permits cleartext downgrade everywhere, including the WebView and Media3 fetches. |
| 2 | WebView hardening | **3** | JS+DOM+database on, `setAllowFileAccess(true)`, JS-can-open-windows on, third-party cookies on, plain default `WebViewClient` with no navigation/origin restriction in app code (snippets 01–02). Mitigating: no `onReceivedSslError` proceed-override (platform default cancels); debugging gated off (`setDebugMode(false)`). |
| 3 | JS-bridge exposure | **3** | Six `addJavascriptInterface` objects (`Android`, `ExoPlayer`, `NPAWExoAdapter`, `AndroidIAP`, `AmazonIAP`, `AmazonIAPHelper`) are reachable by *whatever origin the WebView loads* — with no `shouldOverrideUrlLoading` allowlist in app code, a navigated/redirected/MITM origin inherits device-info disclosure (`Android.getDeviceInfo`, incl. advertising ID), app close, full player control, NPAW account/options injection, and IAP purchase entry points (snippet 15). All `@JavascriptInterface` methods are annotation-scoped (no `getClass()`-style exposure — CONFIRMED inventory), which prevents the classic reflection escape; residual risk is origin trust, amplified by dimension 1. |
| 4 | Credential & token storage | **3** | JWT access + **refresh** tokens in WebView `localStorage` (`OneFootball_APP_PROPERTIES`), readable by any script in origin; no KeyStore/encryption in app code; `allowBackup=true` may carry WebView storage into backups. Refresh-on-expiry + clear-on-failure behaviour is otherwise sound. |
| 5 | DRM / content protection | **4** | Widevine with per-stream license server + `customdata` token header and L3 session management are correctly wired; but L3 is forced (software crypto, no robustness floor), JS falls back to Google's public test license server when the backend omits `la_widevine_url`, and clear samples may play keyless. PlayReady path exists but unused by this web build. |
| 6 | Build & platform integrity | **7** | v2+v3 signatures (single long-lived cert), Play stamps, `debuggable` absent (false), `minSdk 25/targetSdk 35`, no native libs, no dynamic code loading in app classes, single exported activity (launcher), other components non-exported. Deductions: `releaseUnsigned` build-type string, `allowBackup=true`, R8 without name obfuscation for app classes (transparency > protection, minor). |
| 7 | Privacy / telemetry minimisation | **4** | Device fingerprint-grade info available to the web origin via `Android.getDeviceInfo()` (Build fields + advertising ID), even though this JS build doesn't call it; production web analytics (Avo + RudderStack + NPAW/Youbora) collect playback/user identifiers (`sub` user id, clip/video URLs); analytics keys embedded in the public bundle. No ad/analytics traffic was captured, so data volumes are INFERRED from code. |
| 8 | Exported-surface / permission hygiene | **7** | Only `MainActivity` exported (launcher); initialization provider and other components `exported=false`; Amazon `ResponseReceiver` exported but guarded by `com.amazon.inapp.purchasing.Permission.NOTIFY` (signature permission). Permissions are the expected TV/ads/billing set. Minor: `<queries>` visibility for browsers/launchers is broad but standard for TV. |

**Mean = (2+3+3+3+4+7+4+7)/8 = 4.1 → 4/10.**

## Findings by severity

### High (architectural, CONFIRMED)
1. **Remote-code trust with privileged bridges.** The entire UI/business logic is server-delivered JS running with six native bridges; combined with cleartext-permitted transport (finding 2) and an unrestricted `WebViewClient`, a network attacker or a compromised/redirected origin obtains player/IAP/device-info capabilities without any app update. This is the dominant risk and is inherent to the shell design — mitigations would be origin allowlisting in the client, `networkSecurityConfig` (HTTPS-only + pinning for `api.onefootball.com`/license hosts), and removing unused bridges (`Android.getDeviceInfo`, `AmazonIAPHelper` surface) from the shipped build.
2. **Cleartext permitted globally** (`usesCleartextTraffic=true`, no NSC) — downgrade/MITM exposure for WebView, API (axios in WebView) and Media3 segment/license fetches alike.

### Medium (CONFIRMED)
3. Refresh tokens in WebView localStorage (+ backup inclusion) — token theft via any XSS in the SPA or via WebView data extraction on a rooted/backup-accessible device.
4. Widevine L3 forced + public test-license fallback URL in JS — content-protection ceiling is software DRM; if a backend response ever lacks `la_widevine_url`, license traffic (with the `customdata` token) is directed at Google's public test endpoint and playback semantics change.
5. Advertising ID + detailed device info exposed to the web origin through `Android.getDeviceInfo()` (unused by the current JS build, but callable by any loaded origin).

### Low / informational (CONFIRMED)
6. `allowBackup=true` on a TV app holding session tokens in WebView storage.
7. `AndroidIAP.handlePurchases` carries `@JavascriptInterface` in the bytecode (annotation inventory, snippet 15) although it is an internal coroutine entry point; practical JS exploitability is negligible (non-JS-bindable `Purchase`/`Continuation` parameters), but it indicates annotation copy-paste hygiene issues.
8. Public analytics write keys embedded in the served JS (by-design client identifiers; listed for completeness, redacted in reports).
9. JS registers a `player_seeked` listener with no native dispatcher (dead code — no security impact).

### Positives (CONFIRMED)
- No `onReceivedSslError` proceed, no WebView debugging in release config, annotation-scoped bridges only, no custom crypto homebrew, no native code, no dynamic DEX loading, v2+v3 signing, minimal exported surface, JWT refresh hygiene (expiry check, clear-on-failure).
