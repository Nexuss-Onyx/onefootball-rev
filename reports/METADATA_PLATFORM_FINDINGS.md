# Q1 — Platform for match/football information, details, photos and recommendations

**Short answer (CONFIRMED):** the remote OneFootball TV web app (React SPA at `https://tvapp.onefootball.com/android-tv/latest/`) talks REST/JSON to **`https://api.onefootball.com`**. Match details come from `xpa-tv-backend/v1/match/{id}`, navigation/home/feed/recommendations from `xpa-tv-backend/v1/navigation/` + per-screen `screen_link` payloads, videos from `xpa-tv-backend/v1/video/{id}` (incl. `related_videos`), auth from `users-auth-api/v1/*`. Photos are absolute image URLs inside those JSON payloads, rendered by the WebView. The native APK itself implements **no** football-content client.

Evidence files: `re_artifacts/webapp/raw/` (fetched bundle, hashes in `re_artifacts/meta/webapp_bundle.sha256`), `re_artifacts/webapp/js_inventory.txt` (generated contexts), `re_artifacts/webapp/endpoints.txt` + `hosts.txt`, `re_artifacts/jadx/snippets/01,02,15,18`, `re_artifacts/meta/endpoint_strings.txt`.

---

## 1. The native shell only loads the web app (CONFIRMED)

- `BuildConfig.URL = "https://tvapp.onefootball.com/android-tv/latest/index.html"`, `USE_EXOPLAYER=true` (snippet 18).
- `MainActivity.onCreate` → Foxxum `WebViewBuilder…build()` → `loadUrl(<that URL>)` (snippet 01). WebView settings/third-party cookies in snippet 02.
- DEX-wide string survey (all 3 DEX, `re_artifacts/meta/endpoint_strings.txt` regenerated method in EVIDENCE_INDEX): the **only** `onefootball` URL string is the tvapp URL above; the only other `onefootball` string is the NPAW account code. Host survey of all DEX strings: googleapis/doubleclick/imasdk/dashif/gnsnpaw/youbora-stage etc. — no football API host. `graphql`: **0 hits in all DEX strings and 0 in all fetched JS** (js_inventory §GraphQL) → GraphQL **DISPROVEN** for this build.
- HTTP client libraries present in DEX are not used by app code: in `classes2.dex`, classes referencing `Lokhttp3/` = 60× `com/npaw` + 2× `androidx/media3`; `Lretrofit2/` = 3× `com/npaw`; `Lcom/squareup/moshi/` = 38× `com/npaw`; `Lcom/bumptech/glide/` = 2× `com/google/android`. Zero referrers under `de/motain/` or `com/foxxum/`. (Cross-DEX instruction scan; script logic in EVIDENCE_INDEX.) Conclusion: OkHttp/Retrofit/Moshi exist for NPAW balancer/manifest-parse plumbing; Glide for Google ads. **Native football REST client: DISPROVEN.**

## 2. Web app platform (CONFIRMED)

- React 17 SPA (LICENSE.txt in raw bundle), webpack chunks: main (1.4 MB) + lazy chunks 0–4, 6–19 (`re_artifacts/webapp/chunk_map.json`). App chunks vs library chunks: 17=dash.js, 18=hls.js, 19=Shaka, 6=Video.js (occurrence/probe method in EVIDENCE_INDEX); 7=player screen, 8=login, 9=home, 10=match detail, 11=VideoJS wrapper, 14=ExoPlayer wrapper, 16=Shaka wrapper.
- Two axios factories in `main.bc73bf4c.js`:
  - CONFIG factory (main@252546): `baseURL:"https://api.onefootball.com"`, `withCredentials:false`, headers `Accept/Content-Type: application/json`, `Onefootball-Platform: <platform||"WebTV-Foxxum">`, `XPA-Protobuf: "v6.14.0"`, `x-mobile-timezone-offset: -60*getTimezoneOffset()`; optional arg adds `x-match-live-token`.
  - `instance()` (main@101781): default config `{baseURL:"https://api.onefootball.com", withCredentials:false, Accept/Content-Type: application/json}` + request interceptor that sets `Authorization: Bearer <access_token>` (refreshing first if the JWT `exp` passed; on refresh failure `localStorage.clear()` + reload). Requests created with `instance(config,false)` skip the interceptor (auth bootstrap calls).
- Platform header values (CONFIRMED, main enum): foxxum→`WebTV-Foxxum`, tizen→`WebTV-Samsung`, webos→`WebTV-LG`, firetv→`FireTV`, androidtv→`AndroidTV`. The stored platform is set at boot from device detection; default fallback is `WebTV-Foxxum`.
- `XPA-Protobuf: v6.14.0` — **INFERRED** version marker for the XPA-TV backend contract; all response consumption in JS is JSON (`e.data.<field>`), so wire format on these endpoints is JSON (CONFIRMED from consumption side). Whether the server ever returns protobuf is BLOCKED (no capture).
- Boot sequence (CONFIRMED, main@1454828 / @494699): if a stored access token exists → `initializeAppData()` = `getTranslations()` → `getViewsData()` (navigation) ; else translations → login flow.

## 3. Endpoint catalogue (CONFIRMED — literal strings + call sites in js_inventory)

Base: `https://api.onefootball.com`. All paths below are relative literals in the bundle.

| # | Method & path | Purpose / JS evidence |
|---|---|---|
| 1 | `POST users-auth-api/v1/tv/code` `{client_id:"tv_client_id"}` | Start TV sign-in. Returns `{device_id, tv_code, verification_uri, expires_in}`; UI shows code + QR for `verification_uri`, re-calls on a timer `expires_in-3`, polls access every 3 s (chunk 8 `@20498`). |
| 2 | `POST users-auth-api/v1/tv/access` `{device_id}` | Poll until the user confirms on another device → tokens (`access_token`,`refresh_token`). |
| 3 | `GET users-auth-api/v1/token/refresh` `Authorization: Bearer <refresh_token>` | Refresh access token (standalone axios, no interceptor). New tokens stored via the app-properties setter (main@93486, @1455750). |
| 4 | `DELETE users-auth-api/v1/logout` `Authorization: Bearer <refresh_token>` | Sign out; stored authentication cleared, back to `/login`. |
| 5 | `GET xpa-tv-backend/v1/navigation/` | Side-menu/screens. Response `data.screens[]` dispatched to the store (`getViewsData`, main@494841). |
| 6 | `GET <screen_link>` (absolute URL from each screen object; axios with `baseURL:undefined`, cancel token) | Home/feed/screen content: rows of components (`tv/match-hero`, `tv/match-card`, `tv/video-card`, `section/header`, `horizontal_container`, …) + `refresh_strategy`. Called as `getData(activeView.screen_link)` (chunk 9 `@44198`), `getAssets(url)` (main@253526). |
| 7 | `POST xpa-tv-backend/v1/match/{matchId}` `{receipt, merchant_user_id}` (+ `x-match-live-token: <arg>` when supplied) | Match detail incl. live/PPV: response `data.ppv.data{stream_url, title, ads[], free, has_purchased, price_tier, sku, stream_state…}`, `data.ui{status_state, stream_info[]}`, `data.match_overview`, `data.refresh_strategy` (chunk 10 `@10746`, chunk 7 match path `@123946`). `receipt`/`merchant_user_id` are the IAP purchase-validation inputs (Android/Amazon IAP restore/purchase flow in same chunk). |
| 8 | `GET xpa-tv-backend/v1/video/{assetId}` | VOD/highlight detail: `data{video_url, related_videos[], provider{id,display_name,image_url}, drm{la_widevine_url,token}, ads[], stream_state, tracking_events{server_parameters{clip_id}}, duration_in_seconds, thumbnail_url, title, publish_date}` (chunk 7 `@121208`, `@125795`). |
| 9 | `GET xpa-tv-backend/v1/user-account` | Signed-in account (`getUserAccount`). |
| 10 | `GET xpa-tv-backend/v1/translations/translations.json?lang=<lang>` | UI strings; header `Onefootball-Platform` forced (main@25193). |
| 11 | `POST <absolute-url>` `{}` (`getMatchDetailUrl`) | Re-fetch a match-detail URL supplied in a payload (used by the refresh strategy for live state). |

Refresh behaviour (CONFIRMED, main `startRefreshStrategy`): the server returns `refresh_strategy.timed_refresh{refresh_at, url}`; the client `setTimeout`s a refetch of that URL at `refresh_at` (guarded against past/>2³¹-s dates). Used for home screens and live match state.

## 4. Authentication & token storage (CONFIRMED static; wire behaviour INFERRED)

- App-state object persisted to WebView `localStorage` under key `OneFootball_APP_PROPERTIES` (main@8264: `Z="OneFootball_APP_PROPERTIES"`, setter `setAppProperty`). It holds `authentication{access_token, refresh_token}`, `platform`, `sessionId`, player flags (`isAndroidOrFireTV`, `video`).
- Access token is a JWT: client only decodes `exp` (refresh decision) and `sub` (`getUserId()`, main@249434). Signature verification is necessarily server-side (**INFERRED**).
- Interceptor: expired/missing-exp token → `token/refresh` with the refresh token → store new pair → set Bearer header; refresh failure → `localStorage.clear()` + `location.reload()` (main@102617).
- Cookies: `withCredentials:false` on API calls → auth is header-based, not cookie-based (CONFIRMED). Third-party cookies are accepted by the WebView (snippet 02) for other traffic (e.g. ads/analytics).
- Analytics keys (`REACT_APP_AVO_API_KEY`, `REACT_APP_RUDDERANALYTICS_KEY` in the public bundle; Rudder dataplane `https://onefootbalnurg.dataplane.rudderstack.com`): **redacted in this report**; values exist in the publicly-served raw bundle artifact (`re_artifacts/webapp/raw/`, as fetched). Treat as public client identifiers, do not reuse.

## 5. Photos / images (CONFIRMED fields; CDN host BLOCKED)

Images are **not** fetched by native code and there is no dedicated image-CDN request construction in app JS. The API JSON carries absolute URLs that the SPA renders directly (`<img>`/CSS `background-image`):

- `thumbnail_url` → video-card thumbnail (`thumbnail_img.url_dark`) (chunk 2/7/8 card generators).
- `provider.image_url` → provider logo; `provider.display_name`.
- `team_home.images[].url`, `team_away.images[].url` (index 1 used), `competition.icon`, `partner_image`.
- `ui.stream_info[].image_url` → match-info icons (chunk 10 `@23061`).
- Generic `*.images`, `*.poster`, `*.logo`, `*.icon_image` property reads exist in app chunks (full field survey method in EVIDENCE_INDEX).

Which host(s) serve those URLs is **BLOCKED** statically (they arrive inside runtime JSON); capture steps in `RUNTIME_CAPTURE_GUIDE.md`. The only hardcoded content-media host in the bundle is `ott-assets.onefootball.com` (pre-login intro HLS, chunk 8 `@24768`) — see Q2 report.

## 6. Recommendations / feed (CONFIRMED server-driven; client-side recommender DISPROVEN)

- Home/feed rows are server payloads: navigation → `screens[].screen_link` → screen JSON with typed components (`tv/match-hero`, `tv/match-card`, `tv/video-card`, `section/header`, `horizontal_container`) rendered by chunk 9. Ordering/content therefore decided server-side.
- Related/recommended videos: `related_videos[]` in the video response mapped by `generateVideoCardDataByRelatedVideo` (`{id, duration_in_seconds, thumbnail_url, title, provider.image_url/display_name, publish_date}`).
- Searched app JS for `recommend*`: **0 occurrences** in main/chunk 7/chunk 9 (and no recommendation endpoint among the axios literals) → no client-side recommendation engine/endpoint in this build (**DISPROVEN** for this build).

## 7. Open / runtime-dependent points (BLOCKED or INFERRED)

- Absolute host/path of `screen_link` URLs and of `timed_refresh.url` (INFERRED same API host; not static) — BLOCKED.
- Exact response schemas beyond fields the JS reads — BLOCKED (no capture; JS field access above is the static shadow of the schema).
- Whether `x-match-live-token` is minted per-match by another call — only its header injection is static-confirmed; minting flow BLOCKED.
- `XPA-Protobuf` negotiation semantics — INFERRED version marker only.
