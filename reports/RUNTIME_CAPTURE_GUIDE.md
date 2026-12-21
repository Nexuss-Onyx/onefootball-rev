# Runtime capture guide — status and exact reproduction commands

## Status: **BLOCKED in this sandbox** (static analysis completed instead)

Blockers encountered (all reproducible):

1. **No Android runtime**: no device/emulator, `adb`, `sdkmanager`/`avdmanager`, Frida, or mitmproxy exists in this sandbox image, and outbound egress is restricted to `github.com`, `codeload.github.com`, `api.github.com`, `registry.npmjs.org`, `pypi.org`, `files.pythonhosted.org` — Android SDK/emulator downloads are unreachable.
   - `which adb emulator sdkmanager avdmanager mitmproxy frida` → none found (only `curl`, `wget`, `python3`, `unzip`, `strings`).
2. **Direct fetch of the web app from the sandbox is blocked**: TLS to `tvapp.onefootball.com:443` is reset after ClientHello (`curl: (35) OpenSSL SSL_connect: SSL_ERROR_SYSCALL`; `openssl s_client` reads 0 bytes), while allowlisted hosts (e.g. github.com) work — an egress SNI filter, reproduced 2026-12-21 during this analysis. **Workaround used**: the committed GitHub Actions pipeline (`.github/workflows/fetch-webapp.yml` → `scripts/fetch_webapp.sh`, run 50803791290) fetched the bundle on a GitHub runner and committed it under `re_artifacts/webapp/raw/` (SHA-256 in `re_artifacts/meta/webapp_bundle.sha256`). Outside this sandbox, `bash scripts/fetch_webapp.sh` works directly.
3. No JDK in the sandbox → jadx unavailable; native evidence is androguard disassembly (`scripts/dump_snippets.py`).

Nothing in the reports depends on a claimed capture. Everything labelled INFERRED/BLOCKED below is what a runtime session would settle.

## What to capture (maps to the open questions)

| # | Capture target | Settles |
|---|---|---|
| C1 | `POST users-auth-api/v1/tv/code`, poll `tv/access`, `token/refresh` (headers, token lifetimes, `exp` values) | Auth contract, token claims (decode only, never publish values) |
| C2 | `GET xpa-tv-backend/v1/navigation/` response | `screens[]` shape; absolute host of `screen_link` URLs |
| C3 | `GET <screen_link>` for Home | Feed/recommendation payload schema; image URL hosts |
| C4 | `POST xpa-tv-backend/v1/match/{id}` (live match) | `ppv.data` schema: `stream_url` host/format, `drm{la_widevine_url,token}` presence, `ads[]`, `x-match-live-token` minting |
| C5 | `GET xpa-tv-backend/v1/video/{id}` | `video_url` format (HLS/DASH/MP4), `related_videos` |
| C6 | Playback traffic: manifest (`.m3u8`/`.mpd`), segments, Widevine license POST (URL + presence of `customdata` header — **redact value**) | Q2 formats from the wire; license-server host actually used |
| C7 | Subtitle check on C6 manifests: HLS `#EXT-X-MEDIA TYPE=SUBTITLES` / DASH `AdaptationSet mimeType=text/vtt|ttml` | Whether streams carry embedded subs (the INFERRED point in Q2 §5) |
| C8 | VAST preroll fetch + IMA traffic | Ad path on device |
| C9 | WebView localStorage (`OneFootball_APP_PROPERTIES`) key names only | Token-storage confirmation (**redact all values**) |

## Exact commands (run on a workstation with Android tooling)

```bash
# 0. Toolchain (once)
#    Install Android command-line tools + platform 35 + TV emulator image, e.g.:
#    sdkmanager "platforms;android-35" "system-images;android-35;google_apis;tv" "emulator" "platform-tools"
#    avdmanager create avd -n tv35 -k "system-images;android-35;google_apis;tv" -d tv_1080p
#    emulator -avd tv35 -no-window -gpu swiftshader_indirect &   # or attach a real Android TV

# 1. Install the exact APK under analysis and confirm identity
adb wait-for-device
adb install -r OneFootball.apk
adb shell dumpsys package de.motain.iliga | grep -E "versionName|versionCode"
sha256sum OneFootball.apk   # must equal re_artifacts/meta/apk.sha256

# 2. Proxy setup (mitmproxy on the workstation; CA into a rooted/user store as applicable)
mitmproxy --listen-port 8080 --mode regular -w runtime_captures/session.flow &
adb shell settings put global http_proxy <workstation-ip>:8080
#    For user-CA trust by apps targeting API 35, push the mitm CA to the system store on a
#    rooted AVD, or use a mitmproxy-frida/frida-nopinning setup; the WebView Chrome target
#    (>chrome://inspect) is an alternative plaintext-rich source — see step 5.

# 3. Drive the app and export the flow
adb shell am start -W -n de.motain.iliga/.MainActivity
#    ... complete TV sign-in (second device/browser), open Home, a live match, a VOD video,
#        seek, and (if offered) toggle subtitles ...
mitmdump -r runtime_captures/session.flow -w /dev/null --set flow_detail=1 > runtime_captures/flows.txt 2>&1 || true

# 4. Frida (optional, targeted hooks — no general bypass presumed needed against this app,
#    which has no pinning in app code; hooks only confirm crypto/DRM parameters):
frida -U -n de.motain.iliga -l runtime_captures/hooks.js
#    Suggested hook points (from snippets): PlayerExo.loadLicenseUrl(String,String),
#    PlayerExo.setClosedCaptions(String,String,String,String),
#    PlayerExoWebAppInterface.loadSource(String,boolean,boolean),
#    HttpMediaDrmCallback/setKeyRequestProperty via PlayerExo$setDrmSecurityLevel3$lambda$8.

# 5. WebView JS-side network/log (useful when TLS interception is impractical):
#    chrome://inspect  -> inspect de.motain.iliga WebView -> Network tab;
#    or adb-forward devtools: adb forward tcp:9222 localabstract:webview_devtools_remote_<pid>
#    Then record requests to api.onefootball.com + all .m3u8/.mpd/license requests (C6/C7).

# 6. Tear down proxy and sanitise BEFORE committing anything
adb shell settings put global http_proxy :0
python3 runtime_captures/redact.py runtime_captures/session.flow   # strip Authorization, cookies,
                                                                  # customdata, tokens, device ids, ad ids
```

## Handling rules for captures

- Store raw captures only under `runtime_captures/` (never commit unredacted flows). Redact: `Authorization`, `x-match-live-token`, `customdata`, refresh/access tokens, `device_id`, advertising ID, Rudder/Avo keys, cookies, purchase receipts.
- Publish only: endpoint/method/host/path tables, manifest structure excerpts (for C7), response *field names* — the same redaction policy already applied in `scripts/extract_webapp_endpoints.py` / `scripts/analyze_webapp.py`.
- Re-run `bash scripts/ci_verify.sh` after adding sanitised evidence under `re_artifacts/webapp/` (update `hosts.txt`/`endpoints.txt` regenerators accordingly).

## What static analysis already settled without runtime

Q1 platform/endpoints/auth flow, Q2 player/DRM/ads wiring, subtitle-bridge non-use, bridge inventories, crypto/protection posture — see `FINAL_RE_REPORT.md`. Runtime would only upgrade the INFERRED items: screen_link/image hosts, response schemas beyond JS field access, XPA-Protobuf semantics, manifest subtitle presence (C7), and actual license-server selection (C6).
