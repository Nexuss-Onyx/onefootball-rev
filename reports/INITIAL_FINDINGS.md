# OneFootball TV APK — Initial Static Findings (evidence-first)

Date: 2026-12-21 (UTC)  
Target: `OneFootball.apk` (SHA-256: `5d044e75189be6b3272ad242bfc31269c568c7262506e17fd28e8b17cd57d0ed`, see `re_artifacts/meta/apk.sha256`)  
Status: **static baseline only** (no runtime capture). Labels: `CONFIRMED` / `INFERRED` / `BLOCKED`.

## Scope / questions

1. What platform is used to fetch match/football information, details, photos, and recommendations?
2. What is used to stream matches/video and subtitles if available?

## Confirmed app identity / surface

- Package: `de.motain.iliga` (CONFIRMED: `re_artifacts/meta/apk_inventory.json`, `re_artifacts/meta/AndroidManifest.xml.txt`)
- Version: `1.6.3` / versionCode `2010603900`, minSdk 25, targetSdk 35 (CONFIRMED: inventory/manifest)
- APK: 22M, 3 DEX files, no native `.so` libraries (CONFIRMED: `re_artifacts/meta/apk_inventory.json`, `re_artifacts/meta/apk_file_list.txt`)
- Leanback TV app; single exported launcher activity `de.motain.iliga.MainActivity`; `usesCleartextTraffic=true` (CONFIRMED: manifest)
- Permissions: `INTERNET`, `ACCESS_NETWORK_STATE`, `com.android.vending.BILLING`, `com.google.android.gms.permission.AD_ID`, `ACCESS_ADSERVICES_*`, `AD_SERVICES_CONFIG` (CONFIRMED: manifest/inventory)

## Confirmed architecture (high-signal)

This APK is primarily a **native Android TV WebView shell** that loads a remote OneFootball TV web app, with a native ExoPlayer/Media3 playback bridge.

- Web app entrypoint loaded by the app: `https://tvapp.onefootball.com/android-tv/latest/index.html` (CONFIRMED: DEX string in `classes2.dex`; see `re_artifacts/meta/endpoint_strings.txt`, `re_artifacts/meta/interesting_strings.txt`)
- Foxxum WebView wrapper used: `com.foxxum.webviewlib.WebViewBuilder` / `FoxxumWebView` / `ExtendedWebView` / `FoxxumWebViewInterface` (CONFIRMED: DEX class strings/snippets context in `classes2.dex`)
- Native JS bridge/player classes: `de.motain.iliga.exolib.PlayerExo`, `de.motain.iliga.exolib.PlayerExoWebAppInterface`, `de.motain.iliga.exolib.CustomDataSourceFactory`, `de.motain.iliga.exolib.npaw_analytics.NPAWWebViewInterface` (CONFIRMED: DEX class strings)
- Playback stack present in DEX: AndroidX Media3/ExoPlayer (HLS/DASH/SmoothStreaming/RTMP classes referenced), IMA ads loader, DRM/license strings (e.g. `AcquireLicense`, `DrmInitData`, Widevine-related strings/classes in dependency space) (CONFIRMED: DEX strings; player implementation detail needs decompilation)
- Analytics/telemetry: NPAW/Youbora (`com.npaw.*`, `https://gnsnpaw.com/`, `https://stage-smartswitchv2.youbora.com/`) and RudderStack in the remote web app (`https://cdn.rudderlabs.com/v3/...`, write key present in fetched HTML) (CONFIRMED: DEX strings / fetched HTML). Treat keys/tokens as sensitive; do not reuse.

## Preliminary answers (static, needs deeper confirmation)

### 1) Metadata/details/photos/recommendations platform
- **INFERRED (static):** match/football information, details, photos, and recommendations are likely fetched by the remote web app (`tvapp.onefootball.com` / `android-tv/latest` SPA bundle) from OneFootball backend APIs at runtime. The APK itself exposes only the TV web-app host and no clear in-app REST/GraphQL football-content endpoints.
- **BLOCKED/needs runtime+JS analysis:** exact backend domains/endpoints, schema (GraphQL/REST), image CDN, and recommendation source require inspecting the fetched JS bundle (`main.bc73bf4c.js`) and/or runtime network capture.

### 2) Streaming and subtitles
- **CONFIRMED (capability):** native playback uses ExoPlayer/Media3 with HLS/DASH/SS/RTMP-related classes and ad/DRM integration hooks; JS-to-native bridge exists (`PlayerExoWebAppInterface`).
- **INFERRED:** actual stream URLs/manifests, DRM license endpoints, and subtitle/caption tracks are likely provided by the web app to the native player at runtime.
- **BLOCKED:** no static subtitle endpoint/format evidence beyond generic caption/DRM strings in libraries; runtime capture needed.

## Evidence index (starting points)

- `re_artifacts/meta/apk.sha256`, `re_artifacts/meta/apk_inventory.json`, `re_artifacts/meta/AndroidManifest.xml.txt`
- `re_artifacts/meta/endpoint_strings.txt`, `re_artifacts/meta/interesting_strings.txt`, `re_artifacts/meta/manifest_components.txt`
- `re_artifacts/decoded/` (decoded manifest + DEX)
- `re_artifacts/scripts/dex_strings.py` (simple DEX string extractor used for baseline)
- Remote web entry observed: `https://tvapp.onefootball.com/android-tv/latest/index.html` (fetchable; JS bundle `static/js/main.bc73bf4c.js`)

## Next steps for external agent

1. Decompile `classes2.dex` app classes (MainActivity, PlayerExo*, WebViewBuilder usage) and document the JS bridge API.
2. Download and analyze `https://tvapp.onefootball.com/android-tv/latest/static/js/main.bc73bf4c.js` for API endpoints, auth, image CDN, recommendation/feed logic.
3. Perform runtime capture (mitmproxy/Frida) on Android TV/emulator to confirm metadata/stream/subtitle endpoints.
4. Produce final reports + CI verifier (same structure as OnStream/Cricify RE harness).
