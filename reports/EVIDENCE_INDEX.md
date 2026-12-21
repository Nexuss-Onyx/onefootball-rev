# Evidence index — every major claim → artifact → reproduction command

Conventions: **APK** = `OneFootball.apk` (SHA-256 in `re_artifacts/meta/apk.sha256`). Snippet numbers refer to `re_artifacts/jadx/snippets/`. JS offsets are byte offsets in the fetched files (`re_artifacts/webapp/raw/…`), as printed by `scripts/analyze_webapp.py` contexts in `re_artifacts/webapp/js_inventory.txt`.

## Identity / manifest / inventory

| Claim | Evidence | Reproduce |
|---|---|---|
| APK hash `5d044e75189be6b3272ad242bfc31269c568c7262506e17fd28e8b17cd57d0ed` | `re_artifacts/meta/apk.sha256` | `sha256sum -c re_artifacts/meta/apk.sha256` |
| Package/version/SDK/permissions/components, 3 DEX, no `.so`, assets | `re_artifacts/meta/apk_inventory.json`, `apk_file_list.txt`, `manifest_components.txt`, `AndroidManifest.xml.txt` | `python3 -c "import json;print(json.load(open('re_artifacts/meta/apk_inventory.json')))"`; `unzip -l OneFootball.apk` |
| Leanback, exported MainActivity, `usesCleartextTraffic=true`, `allowBackup=true`, no NSC/debuggable | `re_artifacts/meta/AndroidManifest.xml.txt` | `grep -o 'android\.name="[^"]*"\|usesCleartextTraffic[^ ]*\|allowBackup[^ ]*' re_artifacts/meta/AndroidManifest.xml.txt` |

## Native shell & bridges (androguard disassembly → snippets)

Regenerate all snippets: `pip install androguard==4.1.4 && python3 scripts/dump_snippets.py`

| Claim | Evidence |
|---|---|
| URL loaded, WebViewBuilder(FULL_HD, debug=false), cacheMode 2, Exo interface(true), IAP branch on `amazon.hardware.fire_tv` | Snippet 01 (`MainActivity.onCreate`) |
| WebSettings (JS/DOM/DB/file-access/autoplay/srcoll…) + plain WebViewClient + `window.Android` + 3p cookies | Snippet 02 (`WebViewBuilder.buildWebSettings/buildWebView`) |
| `window.ExoPlayer` / `window.NPAWExoAdapter` / `window.AndroidIAP` / `window.AmazonIAP` / `window.AmazonIAPHelper` registration names | Snippets 03, 14, 16 |
| Full `@JavascriptInterface` inventory per bridge (annotation-verified) | Snippet 15 (`scripts/dump_snippets.py` → `js_interfaces()`) |
| JS `loadSource` → `loadVideoUrl(Uri.parse)` → `showView`; `loadMedia` → `loadMediaItem` | Snippet 04 |
| `loadLicenseUrl`: widevine/playready UUID mapping; `setClosedCaptions` → `MediaItem.Subtitle` | Snippets 05, 09 |
| `initPlayer`: Media3 builder, `CustomDataSourceFactory`, `ImaAdsLoader` 5 s timeouts, minVideoSize 1279×719 | Snippet 06 |
| `loadMediaItem` MediaItem assembly (DRM/ads/subtitles/L3 call) | Snippet 07 |
| L3 forcing, `HttpMediaDrmCallback`, header propagation, 7-day keepalive | Snippet 08 |
| `availableCaptions` (HLS configs / DASH tracks), `getCurrentManifest` HLS parsing | Snippet 10 |
| `executeEvent` → `javascript:document.dispatchEvent(new CustomEvent(...))`; event name table incl. `ima_ad_event_*` | Snippets 11, 17 |
| `CustomDataSource.open`: rawresource vs stock HTTP factory | Snippet 12 |
| `Android.getDeviceInfo` JSON fields (+ DeviceKt ad-tracking/version/engine) | Snippet 13; method: `/tmp` dumps during analysis — regenerate with `scripts/dump_snippets.py` class `DeviceKt` (field strings also in `re_artifacts/meta/interesting_strings.txt`) |
| NPAW account `onefootball`, Gson→Bundle options, Media3 adapter init | Snippet 14 |
| `BuildConfig.URL/USE_EXOPLAYER/BUILD_TYPE…` values | Snippet 18 |

## DEX string surveys (negative evidence)

| Claim | Evidence | Reproduce |
|---|---|---|
| Only OneFootball URL in DEX = tvapp index; `graphql` absent in DEX | `re_artifacts/meta/endpoint_strings.txt`, `interesting_strings.txt` | `for f in re_artifacts/decoded/*.dex; do python3 re_artifacts/scripts/dex_strings.py $f; done \| grep -i onefootball` ; `… \| grep -ci graphql` → 0 |
| OkHttp/Retrofit/Moshi/Glide referrers are NPAW/Google-ads only (counts 60/3/38/2 in classes2) | Analysis scan (androguard instruction-output prefix count over all classes in each DEX) | Re-run logic in `scripts/dump_snippets.py` style: load each DEX, count classes whose instructions reference `Lokhttp3/` etc. by top-2 package prefix (documented in METADATA §1) |
| No `CertificatePinner`/`DexClassLoader` classes except OkHttp lib (classes3) / none | Class-name scan of all 3 DEX | `python3 re_artifacts/scripts/dex_strings.py re_artifacts/decoded/classes3.dex \| grep -i CertificatePinner` |
| No crypto/SSL-override/dynamic-load refs in `de.motain.**`+`com.foxxum.webviewlib.**` | Instruction scan described in `CRYPTO_LAYERS.md` §2–3 | Same androguard scan pattern (`dump_snippets.py` loader) over target classes |

## Web app (fetched evidence)

Fetch pipeline: `.github/workflows/fetch-webapp.yml` + `scripts/fetch_webapp.sh` (CI run **50803791290**, evidence commit `d0e06e2`). Regenerate inventory: `python3 scripts/extract_webapp_endpoints.py && python3 scripts/analyze_webapp.py`. Verify hashes: `sha256sum -c re_artifacts/meta/webapp_bundle.sha256` and `sha256sum -c re_artifacts/meta/webapp_index.sha256`.

| Claim | Evidence |
|---|---|
| Webapp = React SPA, main+19 chunks, IMA loader, Rudder snippet, Avo script | `re_artifacts/webapp/raw/index.html`, `…/static/js/main.bc73bf4c.js.LICENSE.txt`, `re_artifacts/webapp/chunk_map.json` |
| API base `https://api.onefootball.com`, CONFIG headers (`Onefootball-Platform`, `XPA-Protobuf: v6.14.0`, tz offset, optional `x-match-live-token`) | main@252546 (js_inventory §CONFIG) |
| Axios instance interceptor: Bearer JWT, refresh on `exp`, clear+reload on failure | main@101781/@102617 (js_inventory §auth) |
| `users-auth-api/v1/{tv/code,tv/access,token/refresh,logout}` + `client_id:"tv_client_id"`, QR `verification_uri`, 3 s poll | main@464964/@465117; chunk 8@20498 |
| Storage key `OneFootball_APP_PROPERTIES`; `isAndroidOrFireTV`→EXO_PLAYER else HLS_JS | main@8264 |
| `xpa-tv-backend/v1/{navigation/,match/,video/,user-account,translations/translations.json}` + `getAssets`/`getMatchDetailUrl` absolute-URL calls | main@252858–253526 (js_inventory §service/§API paths) |
| Navigation→`screens[]`→`screen_link`→screen payload+`refresh_strategy.timed_refresh{refresh_at,url}` | main@494841 `getViewsData`/`startRefreshStrategy`; chunk 9@44198 `activateView→getData(screen_link)` |
| Match: `POST match/{id}` `{receipt,merchant_user_id}`; `ppv.data{stream_url,ads,sku,stream_state…}` | chunk 10@10746; chunk 7@123946 |
| VOD: `video_url`, `related_videos`, `provider`, `drm`, `ads`, tracking clip id | chunk 7@121208/@125795 |
| DRM construction: `com.widevine.alpha`, `la_widevine_url \|\| https://widevine.keyos.com/api/v4/getLicense`, `headers:{customdata:drm.token}`; Exo mapping widevine/playready; `loadSource→setLicenseUrl→addDRMHeader→loadMedia` | chunk 7 `renderPlayer`@139816; chunk 14@8541–8935; chunk 11@10512 (EME variant) |
| mimeType from extension (`.m3u8`→`application/x-mpegURL`, `.mp4`→`video/mp4`) | chunk 7 `mimeType` getter@134580 |
| Preroll VAST = `ads[position=="preroll"].urls[0]`; Android native IMA vs web GoogleImaPlayer | chunk 7 `preroll` getter@135205, `GoogleImaPlayer`@109177; chunk 14 `loadAd/setVastURI`@9692 |
| Intro stream `https://ott-assets.onefootball.com/ppv/tv/intro.m3u8` | chunk 8@24768 |
| Image fields (`thumbnail_url`, `provider.image_url`, `team.images[].url`, `competition.icon`, `stream_info[].image_url`, `partner_image`) | chunk 2/7/8 card generators@4714-area; chunk 10@23061 |
| No `recommend*` strings / no recommendation endpoint in app JS | js_inventory method: `grep` over main+chunk7+chunk9 → 0 |
| `graphql` occurrences in all fetched JS incl. avo.js = 0 | js_inventory §GraphQL (`scripts/analyze_webapp.py`) |
| Subtitle bridge calls absent in app JS; `setTextTrack` only in dash.js/shaka libs; `captionsavailable/manifestavailable/cuestoshow/fragment_loaded` listeners absent; ExoPlayer.* call inventory | js_inventory §§ExoPlayer/subtitle/event-listener sections |
| NPAW JS: `NPAWExoAdapter.setAccount("onefootball")/setAdapter/fireInit` vs Youbora JS on non-Exo | main@249434 (NPAW module) |
| Rudder dataplane host + Avo endpoints | `re_artifacts/webapp/hosts.txt` (`api.avo.app`, `onefootbalnurg.dataplane.rudderstack.com`, `cdn.rudderlabs.com`); keys redacted |
| Host inventory incl. `widevine.keyos.com`, `ott-assets.onefootball.com`, `api.onefootball.com` | `re_artifacts/webapp/hosts.txt` (`scripts/extract_webapp_endpoints.py`) |

## Signing

| Claim | Evidence | Reproduce |
|---|---|---|
| v2+v3 signed, v1 not; cert CN=Appsolute OU=SD, SHA-256 `5099231f…4356ab`, 2011–2041 | androguard `APK.get_certificates()` + hashlib (analysis transcript in `CRYPTO_LAYERS.md` §1) | `python3 -c "from androguard.core.apk import APK; a=APK('OneFootball.apk'); print(a.is_signed_v1(), a.is_signed_v2(), a.is_signed_v3())"` (androguard 4.1.4) |

## Reports & CI

| Artifact | Role |
|---|---|
| `reports/FINAL_RE_REPORT.md` | Consolidated answers Q1+Q2 |
| `reports/METADATA_PLATFORM_FINDINGS.md` | Q1 evidence (this index §Web app) |
| `reports/STREAMING_AND_SUBTITLE_FINDINGS.md` | Q2 evidence (snippets + chunk 7/11/14/16) |
| `reports/CRYPTO_LAYERS.md` | Signing/DRM/JWT/no-custom-crypto analysis |
| `reports/SECURITY_RATING.md` | 4/10 rubric |
| `reports/RUNTIME_CAPTURE_GUIDE.md` | BLOCKED runtime + exact commands |
| `reports/VERIFICATION_CHECKLIST.md` | Phase checklist |
| `scripts/ci_verify.sh`, `.github/workflows/re-verify.yml` | Automated verifier (hashes/inventory/reports/snippets/webapp/secret-scan) |
| `scripts/fetch_webapp.sh`, `.github/workflows/fetch-webapp.yml` | Bundle re-fetch pipeline (CI run 50803791290) |
| `scripts/dump_snippets.py`, `scripts/analyze_webapp.py`, `scripts/extract_webapp_endpoints.py` | Evidence generators |
