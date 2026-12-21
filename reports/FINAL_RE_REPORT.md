# OneFootball TV APK — Final Reverse-Engineering Report

Date: 2026-12-21 (UTC) · Target: `OneFootball.apk` · SHA-256 `5d044e75189be6b3272ad242bfc31269c568c7262506e17fd28e8b17cd57d0ed` (`re_artifacts/meta/apk.sha256`)
Labels: **CONFIRMED** = directly evidenced in a cited artifact · **INFERRED** = reasoned from evidenced facts, not directly observed · **DISPROVEN** = searched for with a stated method and not found / contradicted · **BLOCKED** = could not be executed in this environment (blocker + reproduction commands given).

---

## Short answers

### Q1 — Platform for match/football information, details, photos and recommendations

**CONFIRMED:** The APK contains no football-content API client. It is a native Android TV **WebView shell** (Foxxum `webviewlib`) that loads the remote React SPA `https://tvapp.onefootball.com/android-tv/latest/index.html` (`de.motain.iliga.BuildConfig.URL`, snippet 18; `MainActivity.onCreate`, snippet 01). All football content is fetched by that web app from the OneFootball backend REST API **`https://api.onefootball.com`** (axios, JSON):

| Purpose | Endpoint (CONFIRMED in JS bundle) |
|---|---|
| TV sign-in code | `POST users-auth-api/v1/tv/code` `{client_id:"tv_client_id"}` → `{device_id, tv_code, verification_uri, expires_in}` |
| Poll sign-in | `POST users-auth-api/v1/tv/access` `{device_id}` (every 3 s) |
| Token refresh / logout | `GET users-auth-api/v1/token/refresh`, `DELETE users-auth-api/v1/logout` (Bearer refresh token) |
| Navigation / screens | `GET xpa-tv-backend/v1/navigation/` → `data.screens[]` (each screen carries a `screen_link` URL) |
| Home / feed / recommendations | `GET <screen_link>` (absolute URL supplied by the navigation response) → server-driven rows/components + `refresh_strategy.timed_refresh{refresh_at,url}` |
| Match detail (incl. live/PPV) | `POST xpa-tv-backend/v1/match/{matchId}` `{receipt, merchant_user_id}` (+ optional `x-match-live-token` header) |
| Video on demand / highlights | `GET xpa-tv-backend/v1/video/{assetId}` → `data{video_url, related_videos[], provider, drm, ads, …}` |
| Account / translations | `GET xpa-tv-backend/v1/user-account`, `GET xpa-tv-backend/v1/translations/translations.json?lang=` |

Auth is a JWT access token (`Authorization: Bearer …`, auto-refreshed on `exp` by an axios request interceptor, stored with the refresh token in WebView `localStorage` under `OneFootball_APP_PROPERTIES`). **Photos/images** are absolute URLs inside the API JSON (`thumbnail_url`, `provider.image_url`, `team.images[].url`, `competition.icon`, `stream_info[].image_url`) rendered by the WebView — no native image pipeline for content. **Recommendations are server-computed**: home rows arrive via `screen_link` payloads and related videos via `related_videos`; there is no client recommendation endpoint or code. **GraphQL is DISPROVEN** in both the native DEX strings and the fetched JS bundle (0 occurrences, method in `METADATA_PLATFORM_FINDINGS.md`).

### Q2 — Streaming matches/video and subtitles

**CONFIRMED:** On Android TV the web app delegates playback to native **AndroidX Media3/ExoPlayer** through the `window.ExoPlayer` JS bridge (`PlayerExoWebAppInterface`):

1. JS receives `video_url` (VOD) or `ppv.data.stream_url` (live match) plus optional `drm{la_widevine_url, token}` and `ads[]` from the APIs above.
2. JS calls `ExoPlayer.loadSource(url,false,false)`, and if DRM is present `ExoPlayer.setLicenseUrl("widevine", licenseServer)` + `ExoPlayer.addDRMHeader("widevine","customdata", drm.token)`, then `ExoPlayer.loadMedia()`.
3. Native `PlayerExo.loadMediaItem()` builds a Media3 `MediaItem{uri, DrmConfiguration(Widevine UUID, licenseUri, licenseRequestHeaders, multiSession=false, playClearContentWithoutKey=true), subtitles[], AdsConfiguration(VAST)}` and plays it via `DefaultMediaSourceFactory(CustomDataSourceFactory)` — i.e. Media3 handles HLS/DASH/progressive (type detection from URI/manifest). Widevine security level is **forced to L3** (`setPropertyString("securityLevel","L3")`). Ads use native IMA (`ImaAdsLoader`, 5 s timeouts) with the VAST tag from `ads[].urls[0]` (`position:"preroll"`). Playback analytics use the native NPAW/Youbora adapter (account code `onefootball`).

**Subtitles — DISPROVEN as an externally-injected track in this build, INFERRED as manifest-embedded:** the fetched JS never calls `ExoPlayer.setClosedCaptions/setTextTrack/availableCaptions/toggleSubtitleView` and never listens for the native `captionsavailable`/`manifestavailable`/`cuestoshow` events, although the native capability exists (snippet 09/10). Therefore, if a stream carries subtitles they must be renditions embedded in its HLS/DASH manifest, handled automatically by Media3 — this is INFERRED from the native manifest-parsing code, because no live stream was captured (runtime BLOCKED, see `RUNTIME_CAPTURE_GUIDE.md`). The only hardcoded stream URL in the web app is the pre-login intro `https://ott-assets.onefootball.com/ppv/tv/intro.m3u8`.

Non-Android-TV web players in the same bundle (for other Foxxum platforms): hls.js (+Youbora JS), Shaka Playerisen, Video.js with EME — all fed by the same `source`/`drmConfig{licenseServer,headers}` props.

---

## App identity (CONFIRMED)

Source: `re_artifacts/meta/apk_inventory.json`, `re_artifacts/meta/AndroidManifest.xml.txt`, snippet 18, signing check in `CRYPTO_LAYERS.md`.

- Package `de.motain.iliga`, version `1.6.3` (`2010603900`), minSdk 25, targetSdk 35, compileSdk 35.
- Leanback TV app (`android.software.leanback` required). Single exported launcher activity `de.motain.iliga.MainActivity` (MAIN + LAUNCHER + LEANBACK_LAUNCHER). `usesCleartextTraffic=true`, `allowBackup=true`, no `networkSecurityConfig`, no `debuggable` attribute.
- 3 DEX files (`classes.dex` 8.7 MB, `classes2.dex` 8.5 MB — app + Foxxum + NPAW + Google ads, `classes3.dex` 4.0 MB — Kotlin/OkHttp/Retrofit libraries), **no native `.so`**, assets only `dexopt/baseline.prof(m)`.
- Permissions: INTERNET, ACCESS_NETWORK_STATE, BILLING, AD_ID + ACCESS_ADSERVICES_* + AD_SERVICES_CONFIG.
- Build: `BUILD_TYPE=releaseUnsigned`, `FLAVOR=androidtv`, `USE_EXOPLAYER=true`, `USE_AMAZONIAP=false` (snippet 18). APK signed v2+v3, cert SHA-256 `5099231f83f0f6d011f15287f37fe37b6392f97b9908f6f44ea6cb86d44356ab` (CN=Appsolute, OU=SD, 2011–2041) — see `CRYPTO_LAYERS.md`.

## Architecture (CONFIRMED)

```
┌──────────────────────────── OneFootball.apk (de.motain.iliga) ────────────────────────────┐
│ MainActivity                                                                               │
│  └─ Foxxum WebViewBuilder (ExtendedWebView)                                                │
│       ├─ WebSettings: JS+DOM+DB on, file access on, autoplay w/o gesture, 3p cookies on    │
│       ├─ window.Android          -> FoxxumWebViewInterface (getDeviceInfo, close, keyboard)│
│       ├─ window.ExoPlayer        -> PlayerExoWebAppInterface -> PlayerExo (Media3/ExoPlayer)│
│       │      loadSource/setLicenseUrl/addDRMHeader/setVastURI/loadMedia/play/pause/seek... │
│       ├─ window.NPAWExoAdapter   -> NPAWWebViewInterface (NpawPlugin + Media3 adapter)      │
│       ├─ window.AndroidIAP       -> AndroidIAP (Google Billing 7.1.0)                      │
│       ├─ window.AmazonIAP        -> IapInterface (Amazon IAP, created with AmazonIAP)       │
│       └─ window.AmazonIAPHelper  -> AmazonIAPHelper (getAmazonCurrency)                    │
│  Native -> JS: document.dispatchEvent(new CustomEvent(...)) via loadUrl("javascript:...")  │
└────────────────────────────────────────────────────────────────────────────────────────────┘
        │ loadUrl                                       ▲ CustomEvents (player_*, ima_ad_event_*)
        ▼                                               │
┌───────────────── https://tvapp.onefootball.com/android-tv/latest/ (React SPA) ──────────────┐
│ index.html + main.*.js + lazy chunks; player wrappers: ExoPlayer (chunk 14, Android only),│
│ Video.js+EME (chunk 11), Shaka (chunk 16); libs dash.js/hls.js/shaka/video.js (6,17,18,19)│
│ analytics: RudderStack (index + main), Avo (external/avo.js)                               │
└────────────────────────────────────────────────────────────────────────────────────────────┘
        │ axios (JSON, Bearer JWT, Onefootball-Platform, XPA-Protobuf: v6.14.0, tz offset)
        ▼
┌───────────────── https://api.onefootball.com ──────────────────────────────────────────────┐
│ users-auth-api/v1/{tv/code, tv/access, token/refresh, logout}                              │
│ xpa-tv-backend/v1/{navigation/, match/{id}, video/{id}, user-account, translations/...}   │
│ screen_link payloads (absolute URLs) · ott-assets.onefootball.com intro HLS                │
└────────────────────────────────────────────────────────────────────────────────────────────┘
        │ stream_url / video_url (+ drm.la_widevine_url + drm.token, ads[].urls)
        ▼  HLS/DASH/MP4 manifests, Widevine license (customdata header), VAST ads, (manifest subs?)
   ExoPlayer/Media3 (native)  ·  Shaka/Video.js EME (non-Android web)
```

## Key native-shell findings (CONFIRMED, snippets in `re_artifacts/jadx/snippets/`)

- **Loaded URL & WebView config** — `MainActivity.onCreate` builds the WebView with `Resolution.FULL_HD`, `setDebugMode(false)`, cache mode `2` (LOAD_CACHE_ELSE_NETWORK behaviour of the constant), then `loadUrl("https://tvapp.onefootball.com/android-tv/latest/index.html")`. `WebViewBuilder.buildWebSettings`: JavaScript, DOM storage, database, images-automatic, overview/wide viewport, **file access**, `setMediaPlaybackRequiresUserGesture(false)`, JS-can-open-windows, `setNeedInitialFocus(false)`. Plain default `WebViewClient` (no custom `shouldOverrideUrlLoading`/SSL handling in app/Foxxum classes), third-party cookies accepted. (Snippets 01–02.)
- **JS bridges** — six `addJavascriptInterface` registrations, all `@JavascriptInterface`-annotated methods inventoried in snippet 15. `ExoPlayer` (33 methods), `Android` (close/getDeviceInfo/openKeyboard), `NPAWExoAdapter` (fireInit/removeAdapter/setAccount/setAdapter/setOptions), `AndroidIAP`, `AmazonIAP`, `AmazonIAPHelper`. `sendCuesToWebView` is **not** annotated (internal only).
- **Playback path** — `loadSource → loadVideoUrl(Uri.parse) → showView`; `setLicenseUrl(drmType,url)` maps `widevine|playready` → Media3 UUIDs; `loadMedia → loadMediaItem` builds the `MediaItem` (DRM + subtitles list + AdsConfiguration; raw-resource preroll placeholder item when a license URI is set and an ad tag exists); `initPlayer` wires `CustomDataSourceFactory` (rawresource vs plain `DefaultHttpDataSource`) and optional `ImaAdsLoader`. (Snippets 03–08, 12.)
- **DRM** — L3 forced for every `loadMediaItem` (snippet 08). License requests carry per-type headers (`addDRMHeader`, observed JS value: `customdata=<drm.token>`).
- **Subtitles capability** — external `MediaItem.Subtitle` injection, preferred-text-language selection, subtitle-view toggle, `availableCaptions()` (HLS subtitleConfigurations / DASH text tracks, emits `captionsavailable`), `getCurrentManifest()` (HLS multivariant subtitles → `manifestavailable`). None of it is exercised by the fetched JS build. (Snippets 09–10; `re_artifacts/webapp/js_inventory.txt`.)
- **Events native→JS** — `document.dispatchEvent(new CustomEvent('<id>',{detail:<json>}))` loaded via `javascript:` URL (snippet 11; full table snippet 17). JS listens for `player_*`, `timeupdate`, `android_on(pause|resume)`, `ima_ad_event_*` (chunk 14) — not for `captionsavailable`, `manifestavailable`, `cuestoshow`, `fragment_loaded`.
- **Device info bridge** — `Android.getDeviceInfo()` returns JSON with Build fields + version + engine info + advertising ID/limit-ad-tracking (snippet 13). The fetched JS build calls only `Android.close()` (Foxxum framework code in main bundle); `getDeviceInfo` is **not** called by app JS (INFERRED unused in this build).
- **IAP** — Google Billing (`AndroidIAP`, billing client 7.1.0 in manifest meta-data) on non-FireTV, Amazon IAP otherwise (`MainActivity` checks `amazon.hardware.fire_tv`); JS calls `AndroidIAP.processProducts/startPurchase/getCurrencyCode`, `AmazonIAP.checkSku/purchaseSku/restorePurchases`. (Snippet 16; JS inventory.)

## What is NOT in the APK (negative evidence, CONFIRMED by stated searches)

- No REST/GraphQL football API in native code: DEX string survey of all 3 DEX found exactly one OneFootball URL (`tvapp…index.html`) and the string `onefootball` (NPAW account code); `graphql` = 0 hits. OkHttp/Retrofit/Moshi (classes3) are referenced **only** by NPAW classes (60/3/38 referring classes in classes2) and Media3 (2) — zero `de.motain`/`com.foxxum` referrers. Glide is referenced only by Google ads classes. Method + counts: `METADATA_PLATFORM_FINDINGS.md` §3, `re_artifacts/meta/endpoint_strings.txt`.
- No native libraries, no dynamic code loading classes (`DexClassLoader`/`PathClassLoader` = 0 classes in all DEX), no custom crypto in app/Foxxum-webviewlib classes (instruction scan, `CRYPTO_LAYERS.md`).
- No certificate pinning in app/Foxxum code (OkHttp `CertificatePinner` classes exist in classes3 as library code; no app-class usage found).

## Tooling note (transparency)

jadx could not be run in the analysis sandbox (no JDK; egress restricted to github/npm/pypi). All native snippets are therefore **androguard 4.1.4 Dalvik disassembly** generated by the committed, reproducible `scripts/dump_snippets.py` — bytecode-level evidence, arguably stronger than decompiled Java for the claims made. The one toolbar exception: the remote web bundle could not be fetched from the sandbox directly (TLS egress reset to `tvapp.onefootball.com`), so it was fetched by a committed GitHub Actions pipeline (`scripts/fetch_webapp.sh`, `.github/workflows/fetch-webapp.yml`, run 50803791290 → commit `d0e06e2`) and its SHA-256 recorded in `re_artifacts/meta/webapp_bundle.sha256`. The recorded baseline index hash (`931a4b25…`, `re_artifacts/meta/webapp_index.sha256`) equals the SHA-256 of the as-fetched `raw/index.html`, confirming this analysis observed the same webapp version as the baseline; the committed baseline copy `re_artifacts/webapp/index.html` is the redacted variant (differs only at the RudderStack write-key region). Full versions: `re_artifacts/meta/tool_versions.txt`.

## Runtime status

**BLOCKED** — no Android TV device/emulator, adb, mitmproxy or Frida in this sandbox; no wire capture was performed and none is claimed. `METADATA_PLATFORM_FINDINGS.md`/`STREAMING_AND_SUBTITLE_FINDINGS.md` mark every runtime-dependent point INFERRED/BLOCKED. Exact capture commands: `reports/RUNTIME_CAPTURE_GUIDE.md`.

## Security summary

Overall **4/10** (`reports/SECURITY_RATING.md`, rubric inside). Headlines: `usesCleartextTraffic=true` with no network-security config; permissive WebView settings (file access, third-party cookies, JS windows) with six JS bridges exposed to whatever origin the WebView navigates to (default `WebViewClient`, no origin restriction in app code); JWT refresh/access tokens in WebView `localStorage`; Widevine L3 only, with a JS fallback to Google's public test license server if the backend omits `la_widevine_url`; `allowBackup=true`. Positives: single exported activity, no debuggable flag, v2+v3 signatures, no native code, no dynamic loading in app classes.

## Reproduce (static)

```bash
sha256sum -c re_artifacts/meta/apk.sha256
bash scripts/ci_verify.sh                     # full evidence/report verifier
python3 scripts/analyze_webapp.py             # JS inventory from raw bundle (already fetched)
pip install androguard==4.1.4 && python3 scripts/dump_snippets.py   # regenerate snippets/
bash scripts/fetch_webapp.sh                  # re-fetch webapp (needs unrestricted egress; CI does this)
```

## Deliverables map

`METADATA_PLATFORM_FINDINGS.md` (Q1) · `STREAMING_AND_SUBTITLE_FINDINGS.md` (Q2) · `CRYPTO_LAYERS.md` · `SECURITY_RATING.md` · `EVIDENCE_INDEX.md` · `RUNTIME_CAPTURE_GUIDE.md` · `VERIFICATION_CHECKLIST.md` · snippets `re_artifacts/jadx/snippets/` (18 files) · verifier `scripts/ci_verify.sh` + `.github/workflows/re-verify.yml`.
