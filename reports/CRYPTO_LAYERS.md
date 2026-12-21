# Crypto / protection / authentication layers

Scope note: every "none found" below is scoped to the stated search (classes/method) — library internals (Media3, OkHttp, Google ads) were inventoried, not audited line-by-line.

## 1. APK code signing (CONFIRMED)

- Schemes: **v2 and v3 present, v1 absent** (androguard `APK.is_signed_v1/v2/v3()` → False/True/True; `APK Sig Block 42` magic present in the file).
- Signer cert (1): subject=issuer `CN=Appsolute, OU=SD`, serial `0x4e566b73`, validity 2011-08-25 → 2041-08-17, SHA-256 `5099231f83f0f6d011f15287f37fe37b6392f97b9908f6f44ea6cb86d44356ab`, SHA-1 `cf4ddc23cf0b6aab12952051516d48cc009b9df9` (androguard cert parse + hashlib over DER).
- Distribution stamps in manifest/manifest META-INF (`com.android.stamp.source=https://play.google.com/store`, split metadata) indicate a Play-distributed build; `BuildConfig.BUILD_TYPE=releaseUnsigned` (snippet 18) is the pre-signing build type name, not the shipped signature state (CONFIRMED signed above).

## 2. Custom cryptography in app code — none found (CONFIRMED within search scope)

- Method: androguard instruction scan of every method in `de.motain.iliga.**` and `com.foxxum.webviewlib.**` (classes2.dex) for operands referencing `Cipher`, `MessageDigest`, `Mac`, `SecretKey`, `KeyStore`, `Base64`, `CertificatePinner`, `HostnameVerifier`, `TrustManager`, `DexClassLoader`, `Runtime.exec`, `loadLibrary` → **zero hits**. The same scan confirms app/Foxxum classes never reference OkHttp/Retrofit/Glide.
- No native code at all: `native_libs=[]` (`apk_inventory.json`); APK listing has no `lib/` entries and no `.so` (735-entry file list). Hence no native crypto/obfuscation layer.
- Obfuscation: R8 artefacts present (`$r8$lambda*`, `$$ExternalSyntheticLambda*` throughout classes2/3) but app class/method/field names are **not** renamed (e.g. `PlayerExoWebAppInterface.loadSource`, `setClosedCaptions` readable) — protection by obfuscation is minimal for the app layer (CONFIRMED by the class inventory).

## 3. Transport security (CONFIRMED weaknesses)

- `android:usesCleartextTraffic="true"` and **no** `android:networkSecurityConfig` in the decoded manifest (grep count 0) → cleartext HTTP is permitted app-wide by policy (system defaults otherwise apply).
- No certificate pinning in app/Foxxum code (scan above). `Lokhttp3/CertificatePinner*` classes exist in classes3.dex purely as OkHttp library code; the only in-app OkHttp consumer is NPAW, and no app-level pinning call was found in `de.motain`/`com.foxxum` (NPAW-internal pinning was not separately audited — scoped statement).
- WebView TLS errors: app sets a plain default `WebViewClient`; no `onReceivedSslError` override exists in app/Foxxum classes (method-name scan over all 3 DEX: hits only in libraries) → default behaviour (cancel load) applies. This is the correct default, but the plain client also means **no origin/navigation restriction** in app code (see SECURITY_RATING).
- Media3 segment/manifest fetches use stock `DefaultHttpDataSource` (snippet 12) → platform TLS default, no pinning/custom trust manager in app code.

## 4. DRM cryptography (CONFIRMED)

- Widevine (and PlayReady-capable) via Media3 `FrameworkMediaDrm`/`DefaultDrmSessionManager` + `HttpMediaDrmCallback` (snippet 08). Key requests are HTTPS POSTs to the per-stream `licenseUri` with headers from `addDRMHeader` (observed: `customdata: <drm.token>`).
- **Security level forced to L3** (`setPropertyString("securityLevel","L3")`) for every load — software crypto (`SW_SECURE_CRYPTO` equivalent), no L1/HDCP robustness requirement in this client.
- `setPlayClearSamplesWithoutKeys(true)` / `playClearContentWithoutKey=true`: clear (non-DRM) samples may play without keys — relevant to the raw-resource preroll placeholder path.
- JS-side EME parity on other platforms: Widevine robustness `SW_SECURE_CRYPTO` (chunk 11).

## 5. Authentication cryptography (CONFIRMED client behaviour; server side INFERRED)

- Bearer JWT access token + refresh token (OAuth-style, TV device-code bootstrap): client **decodes** the JWT payload (`exp`, `sub`) with a JS JWT-decode helper; it does not verify signatures client-side (no verification code in the interceptor path — CONFIRMED from the traced code). Signature/claims verification must occur server-side (**INFERRED**).
- Credentials at rest: access+refresh tokens persisted in WebView `localStorage` (`OneFootball_APP_PROPERTIES`) — i.e. plain WebView storage, readable by any script running in the web origin, included in backups where `allowBackup=true` applies. No Android KeyStore / EncryptedSharedPreferences usage in app classes (scan §2).
- Auth transport: HTTPS to `api.onefootball.com` (API base confirmed), `withCredentials:false` (no cookie session). TV pairing secret is the short-lived `device_id`+`tv_code` pair presented via `verification_uri` (user confirms on a second device) — the pairing ceremony itself is a OneFootball account flow, outside the APK.
- Purchase validation inputs (`receipt`, `merchant_user_id`) are posted to `xpa-tv-backend/v1/match/{id}` — server-side receipt verification **INFERRED** (client only forwards store receipts obtained via the Foxxum Billing bridges).

## 6. Embedded keys / secrets observed (values redacted)

- The publicly served web bundle embeds client analytics identifiers: Avo API key and RudderStack write key (config literals in `main.bc73bf4c.js` / `index.html`). They are **redacted in all reports and derived extracts** (`re_artifacts/webapp/endpoints.txt`, `js_inventory.txt`); the values remain only inside the as-fetched raw bundle (`re_artifacts/webapp/raw/`), which is byte-identical to what the public server returns (SHA-256 in `re_artifacts/meta/webapp_bundle.sha256`). These are public client keys by design (any browser receives them), but they must not be treated as server secrets and are flagged here for rotation hygiene only.
- No private keys, signing keys, API secrets for `api.onefootball.com`, DRM license keys, or user tokens were found in the APK or bundle (none are needed client-side; `drm.token`/`la_widevine_url` are per-stream runtime values).
- Foxxum/NPAW account code `onefootball` (public identifier, snippet 14) — not a secret.

## 7. Summary table

| Layer | Present? | Evidence |
|---|---|---|
| APK v2/v3 signature | Yes (CONFIRMED) | §1 |
| Custom app crypto / signing of requests | None found (scoped scan) | §2 |
| Native code crypto | None (no `.so`) | §2 |
| TLS pinning (app code) | None found (scoped scan) | §3 |
| Cleartext allowed | Yes (manifest) | §3 |
| Widevine/PlayReady DRM | Yes, L3 forced | §4 |
| JWT client verification | Decode-only (no verify) | §5 |
| KeyStore-backed token storage | No — WebView localStorage | §5 |
| Obfuscation (R8) | Present, names retained | §2 |
