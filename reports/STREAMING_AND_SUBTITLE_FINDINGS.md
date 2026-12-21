# Q2 — Streaming matches/video, DRM, ads and subtitles

**Short answer (CONFIRMED):** streams are delivered to the player as URLs from the OneFootball API (`video_url` for VOD, `ppv.data.stream_url` for live matches). On Android TV the web app hands the URL (+ Widevine license URL + `customdata` token header when DRM is present, + optional VAST preroll) to the native **Media3/ExoPlayer** via the `window.ExoPlayer` bridge; Media3 then fetches the HLS/DASH/MP4 manifest and segments, with Widevine at security level **L3**. **External subtitle tracks are not injected by this web app build** (bridge exists natively but is never called); subtitles, if present in a given stream, must be manifest-embedded renditions (INFERRED — no stream captured).

Evidence: `re_artifacts/jadx/snippets/` 03–12, 15, 17 · `re_artifacts/webapp/js_inventory.txt` (ExoPlayer calls, DRM contexts, subtitle absence) · `re_artifacts/webapp/raw/static/js/7.*` (player screen), `14.*` (Exo wrapper), `11.*` (VideoJS wrapper), `16.*` (Shaka wrapper), `8.*` (intro stream).

---

## 1. Player selection (CONFIRMED)

The SPA chooses the player implementation by platform detection (`isAndroidWebView() || isAmazonWebView()`):

- Android/FireTV WebView → **`EXO_PLAYER`** (native bridge wrapper, chunk 14).
- Otherwise → `HLS_JS` by default (hls.js chunk 18 + Youbora JS).
- DRM content on non-Exo players → **Shaka** wrapper (chunk 16) in the match/VOD screen: `player = (t.drm && video!==EXO_PLAYER) ? SHAKA_PLAYER : <platform player>` (chunk 7 `renderPlayer`).
- A standalone Google-IMA web player (chunk 7 `GoogleImaPlayer`, `google.ima.AdsLoader`) is used for prerolls when **not** on Android/FireTV; on Android the preroll is expected to play through native IMA (snippet 06/07).

All wrappers share props `{source, mimeType, drmConfig{drmType, licenseServer, headers}, vastUrl, autoPlay, …}`.

## 2. Android TV playback path (CONFIRMED end-to-end)

**JS side (chunk 7 → chunk 14).** The player screen builds, from API data:

```text
source    = data.video_url                       (VOD)
          | data.ppv.data.stream_url             (live match)
mimeType  = ".m3u8"→application/x-mpegURL | ".mp4"→video/mp4   (extension regex on video_url)
drmConfig = data.drm ? {
              drmType: "com.widevine.alpha",
              licenseServer: data.drm.la_widevine_url || "https://widevine.keyos.com/api/v4/getLicense",
              headers: { customdata: data.drm.token } } : undefined
vastUrl   = first ads[] entry with position=="preroll" → ads[].urls[0]
```

Exo wrapper (`changeSource` / `changeDRMPlayer` / `loadAd`):

```js
ExoPlayer.loadSource(source, false, false);
if (drmConfig) {
  ExoPlayer.setLicenseUrl(drmType_mapped, drmConfig.licenseServer);   // com.widevine.alpha→"widevine", com.microsoft.playready→"playready"
  for (k in drmConfig.headers) ExoPlayer.addDRMHeader(drmType_mapped, k, headers[k]);
}
NPAWExoAdapter.setAdapter(); NPAWExoAdapter.fireInit();
ExoPlayer.loadMedia();  // then play() if autoplay
// preroll: ExoPlayer.setVastURI(vastUrl)
```

**Native side (snippets 04–08).**

1. `PlayerExoWebAppInterface.loadSource(String,Z,Z)` → UI thread → `PlayerExo.loadVideoUrl` (`videoUri = Uri.parse(source)`) + `showView()` (+`play()`/`saveMediaItem()` per flags; `initExo()` lazily builds `PlayerExo`).
2. `setLicenseUrl(drmType,url)` → `PlayerExo.loadLicenseUrl`: `"widevine"→C.WIDEVINE_UUID`, `"playready"→C.PLAYREADY_UUID` (case-sensitive `areEqual`), `licenseUri = Uri.parse(url)`, pauses current playback. `addDRMHeader(type,key,value)` stores into `drmHeaders: LinkedHashMap<type,Map>`.
3. `loadMedia()` → `PlayerExo.loadMediaItem(null)` builds the `MediaItem`:
   - if `adTagUri` set (VAST): `AdsConfiguration(adTagUri)`; when `licenseUri!=null` a raw-resource preroll item (resource `2131820546`) is prepended, otherwise the video item carries the ads config;
   - `uri = videoUri`;
   - if `licenseUri!=null`: `DrmConfiguration.Builder(uuid).setLicenseUri(licenseUri).setMultiSession(false).setPlayClearContentWithoutKey(true).setLicenseRequestHeaders(drmHeaders[drmType] ?? drmHeaders[firstKey] ?? {})`;
   - `setSubtitles(subtitlesConfig)` if non-empty (see §5 — never populated by this JS build), then the list is cleared;
   - on the UI thread (`loadMediaItem$lambda$4`): builds `DefaultDrmSessionManager` via **`setDrmSecurityLevel3()`** (unconditionally) and `setMediaItem(preroll?, item)`.
4. Player construction (`initPlayer`): `ExoPlayer.Builder(context).setTrackSelector(DefaultTrackSelector)` with `minVideoSize(1279,719)`, `setMediaSourceFactory(DefaultMediaSourceFactory(CustomDataSourceFactory))`; if `useIMASDK` (true here): `ImaAdsLoader` (ad preload 5000 ms, VAST load 5000 ms, ad-event/error listeners forwarded to the web interface) via `setLocalAdInsertionComponents`. `CustomDataSourceFactory` delegates `rawresource` scheme to `RawResourceDataSource`, everything else to a stock `DefaultHttpDataSource.Factory` (no custom UA/headers/TLS settings in app code — snippet 12).
5. Format handling: `DefaultMediaSourceFactory` + Media3's type sniffing drives HLS/DASH/SmoothStreaming/progressive from the URI/manifest. The JS `mimeType` (from extension) is **not** passed to the native bridge on the Exo path (`loadSource(url,false,false)`; `changeSource(e,n)` ignores `n`) — **INFERRED** that ExoPlayer relies on its own detection. Native `currentManifest()` explicitly handles `HlsManifest` and `DashManifest` (snippets 09–10), corroborating HLS+DASH support.

**Hardcoded streams:** pre-login intro `https://ott-assets.onefootball.com/ppv/tv/intro.m3u8` (`application/x-mpegURL`, chunk 8) and the splash animation file (web-relative). No other stream URLs exist statically — real match/VOD URLs are runtime API values (BLOCKED capture).

## 3. DRM (CONFIRMED)

| Aspect | Finding |
|---|---|
| Scheme (this build) | Widevine only in the web render path: chunk 7 hardcodes `drmType:"com.widevine.alpha"` whenever `data.drm` exists. **PlayReady** mapping exists in JS (`com.microsoft.playready→"playready"`) and native (`C.PLAYREADY_UUID`) but is unreachable from this render code (**DISPROVEN for this build's data path; capability CONFIRMED**). FairPlay: not applicable to Android path. |
| License server | `data.drm.la_widevine_url` per stream; **fallback** `"https://widevine.keyos.com/api/v4/getLicense"` (Google's public Widevine test endpoint) if the field is absent/empty. |
| Auth to license server | Header `customdata: <data.drm.token>` (runtime API value; field name CONFIRMED, value never in static artifacts). Native: stored per-drmType, applied as `licenseRequestHeaders` on the `DrmConfiguration` **and** as `HttpMediaDrmCallback.setKeyRequestProperty` in the L3 session manager (snippet 08). |
| Session | `DefaultDrmSessionManager`: `FrameworkMediaDrm.newInstance(scheme)` with **`securityLevel=L3`** forced, `setPlayClearSamplesWithoutKeys(true)`, multiSession from MediaItem (set false at build), `setUseDrmSessionsForClearContent(…0,1…)`, keepalive `604800000` ms (7 days), key-request parameters = license headers. `MediaItem` sets `playClearContentWithoutKey=true`. |
| Robustness | SW-only (L3 ≈ SW_SECURE_CRYPTO, matching the Web EME wrapper's Widevine robustness values in chunk 11). |

Non-Android web DRM (for contrast, CONFIRMED): Video.js wrapper sets `keySystems:{[drmType]:{url:licenseServer, audio/videoRobustness:"SW_SECURE_CRYPTO" for Widevine}}` via `player.eme()` (chunk 11); Shaka wrapper consumes the same `drmConfig` props (chunk 16).

## 4. Ads / VAST & IMA (CONFIRMED)

- Data: `ads[]` in match/video payloads; preroll = first `position=="preroll"` entry's `urls[0]` (chunk 7 `preroll` getter).
- Android: `ExoPlayer.setVastURI(vastUrl)` → `PlayerExo.adTagUri` → `MediaItem.AdsConfiguration` → native `ImaAdsLoader`. `clearVastURI()` nulls it.
- Web (non-Android): `GoogleImaPlayer` with `google.ima.AdsRequest{adTagUrl}`; `index.html` also loads `imasdk.googleapis.com/js/sdkloader/ima3.js`.
- Native→JS ad events: `ima_ad_event_<type>` / `ima_ad_event_error[_<code>]` with `{adData:{adId, advertiserName, duration, podIndex, adPosition, isBumper, maxDuration, timeOffset, totalAds}}`; JS listens for `ima_ad_event_content_pause_requested/resume_requested/started/all_ads_completed` (snippets 11/17, js_inventory).

## 5. Subtitles / captions (capability CONFIRMED native; usage DISPROVEN in this web build; manifest subs INFERRED)

Native capability (snippets 09–10):

- `setClosedCaptions(subUrl, captionLang, captionLabel, captionMimetype)` → appends `MediaItem.Subtitle(Uri.parse(subUrl), mimeType, lang, 0, 0, label)` to `subtitlesConfig`, applied in `loadMediaItem` via `MediaItem.Builder.setSubtitles(...)`.
- `loadTextTrackLanguage(lang)` → `DefaultTrackSelector.setPreferredTextLanguage`; `setAudioTrack`/`setPreferred*Track` analogues exist.
- `toggleSubtitleView(bool)` → `PlayerView.subtitleView` visibility `VISIBLE(0)/GONE(8)`.
- `availableCaptions()` returns JSON and emits `captionsavailable`: HLS path reads `MediaItem.subtitleConfigurations{id,uri,language,label}`; DASH path enumerates ExoPlayer text `Tracks` groups (type 3).
- `getCurrentManifest()` parses `HlsManifest` (multivariant `subtitles[]` renditions with url/language/label, media-playlist `tags`, `baseUri`) → `fragmentInfo` + `manifestavailable`.
- Cue text from the player is forwarded internally by `sendCuesToWebView` → `cuestoshow` (not `@JavascriptInterface`).

Web build usage (js_inventory subtitle + event sections):

- `window.ExoPlayer.setClosedCaptions|setTextTrack|setPreferredTextTrack|setPreferredAudioTrack|toggleSubtitleView|availableCaptions|getCurrentManifest`: **ABSENT** from app JS. (`setTextTrack`/`getCurrentManifest` hits exist only inside bundled dash.js (chunk 17) / Shaka (chunk 19) library code — not bridge calls.)
- JS listeners for `captionsavailable`, `manifestavailable`, `cuestoshow`, `fragment_loaded`: **ABSENT**. Listeners present: `player_ready/ended/error/pause/play/waiting/playing/seeking/seeked/idle`, `timeupdate`, `player_mute/unmuted`, `android_onpause/onresume`, `ima_ad_event_*` (chunk 14).
- The three web player wrappers (11/14/16) contain no subtitle/text-track wiring at all (0 hits for subtitle/textTrack terms).

**Conclusion:** in the shipped Android-TV build, the web app never asks the native player for external caption files and never queries available captions. If a given HLS/DASH stream embeds subtitle renditions, Media3 would expose them as manifest text tracks (native manifest-parsing code anticipates exactly this), and the player view's default subtitle rendering could display the preferred-language track — **INFERRED**, not observed. Whether any OneFootball stream actually carries embedded subtitles is **BLOCKED** (needs the runtime capture in `RUNTIME_CAPTURE_GUIDE.md`: record the manifest request/response for a live match and a VOD item and check for `SUBTITLES`/`CLOSED-CAPTIONS` renditions / DASH `TextTrack` adaptation sets).

## 6. Playback analytics (CONFIRMED)

- Android: native NPAW via `window.NPAWExoAdapter` — JS `setAccount("onefootball")` (native default `accountCode="onefootball"`), `setOptions(json)` → Gson→Bundle→`AnalyticsOptions`, `setAdapter()` → `NpawPluginProvider.initialize` + `Media3ExoPlayerAdapter`, `fireInit()` on source change/foreground (snippets 14; main bundle NPAW module). NPAW library endpoints in DEX: `https://gnsnpaw.com/`, stage Youbora host (below).
- Non-Exo web: Youbora JS plugin `window.YOUBORA_JS = new Plugin({accountCode:"onefootball"})` (main bundle) with hlsjs/dashjs adapters; DEX also contains `https://stage-smartswitchv2.youbora.com/`.
- Product analytics (all platforms): Avo (`external/avo.js`, `api.avo.app`, events such as `videoClicked{clipId, videoProviderName, videoUrl}`) and RudderStack (index snippet + dataplane host in `hosts.txt`). Keys redacted in reports.

## 7. Event contract (CONFIRMED)

Native→JS (`CustomEvent` with `{detail}` JSON, full table snippet 17): `player_ready`, `player_play`, `player_playing`, `player_pause` (also used for stop), `player_ended`, `player_error`, `player_waiting`, `player_seeking`, `player_idle`, `player_mute`, `player_unmuted`, `timeupdate`, `fragment_loaded`, `android_onpause`, `android_onresume`, `ima_ad_event_*`, plus the unused `captionsavailable` / `manifestavailable` / `cuestoshow`. JS→native getters used by the web UI: `getCurrentTime`, `getDuration`, `getState`, `isPlaying` (chunk 14 inventory). Note: JS registers a `player_seeked` listener (chunk 14 `updateEventListeners`) but no native `player_seeked` dispatch was found in the `eventOn*`/`addListeners$1` scan — **INFERRED** dead registration.
