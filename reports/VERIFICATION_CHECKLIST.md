# Verification checklist

Run anytime: `bash scripts/ci_verify.sh` (exit 0 = all checks pass). The same script runs in CI via `.github/workflows/re-verify.yml`.

## Phase 1 — Baseline validation

- [x] APK SHA-256 verified: `sha256sum -c re_artifacts/meta/apk.sha256` → `OneFootball.apk: OK` (`5d044e…57d0ed`).
- [x] Tool versions recorded in `re_artifacts/meta/tool_versions.txt` (baseline section preserved; this session's measured versions appended, dated).
- [x] Manifest/package/components re-confirmed against `re_artifacts/meta/apk_inventory.json` + `AndroidManifest.xml.txt` (package `de.motain.iliga`, `1.6.3/2010603900`, min 25 / target 35, leanback, exported `MainActivity`, `usesCleartextTraffic=true`) — enforced by `ci_verify.sh`.

## Phase 2 — Native shell / bridge analysis

- [x] `MainActivity.onCreate`, `WebViewBuilder` (settings + `Android` bridge + cookies), all six `addJavascriptInterface` registrations documented — snippets 01–03, 15–16, 18.
- [x] JS→native contract for playback documented (`loadSource`, `setLicenseUrl`, `addDRMHeader`, `setVastURI`, `loadMedia`, controls/getters) — snippets 04–08 + JS inventory (chunk 14).
- [x] Subtitle/DRM plumbing documented including *unused-by-JS* status — snippets 09–10 + js_inventory subtitle section.
- [x] Native→JS event contract — snippets 11, 17 + js_inventory event section.

## Phase 3 — Web app / backend analysis

- [x] `index.html`, `manifest.json`, `external/avo.js`, CSS, main bundle + LICENSE + all 19 lazy chunks fetched (CI pipeline, run 50803791290, commit `d0e06e2`) under `re_artifacts/webapp/raw/`; SHA-256 in `re_artifacts/meta/webapp_bundle.sha256`; recorded index hash `931a4b25…` (`re_artifacts/meta/webapp_index.sha256`) equals the as-fetched raw index hash (baseline committed copy is the redacted variant).
- [x] API base/hosts/endpoints extracted (`hosts.txt`, `endpoints.txt`, `js_inventory.txt`); auth headers/tokens, GraphQL absence, image fields, recommendation fields, DRM/license fields, VAST fields all traced to call sites (§3–§6 of `METADATA_PLATFORM_FINDINGS.md`, §2–§4 of `STREAMING_AND_SUBTITLE_FINDINGS.md`).

## Phase 4 — Runtime capture

- [ ] **BLOCKED** — no device/emulator/adb/mitmproxy/frida in sandbox; exact commands and capture targets C1–C9 in `RUNTIME_CAPTURE_GUIDE.md`. No runtime claim is made anywhere in the reports; all runtime-dependent points are labelled INFERRED/BLOCKED.

## Phase 5 — Reports + CI

- [x] `reports/FINAL_RE_REPORT.md`, `METADATA_PLATFORM_FINDINGS.md`, `STREAMING_AND_SUBTITLE_FINDINGS.md`, `CRYPTO_LAYERS.md`, `SECURITY_RATING.md`, `EVIDENCE_INDEX.md`, `RUNTIME_CAPTURE_GUIDE.md`, `VERIFICATION_CHECKLIST.md` (this file) — headings/markers enforced by `ci_verify.sh`.
- [x] `re_artifacts/jadx/snippets/` ≥ 10 files (18 present), each with class/method header (`scripts/dump_snippets.py`).
- [x] `scripts/ci_verify.sh` (hash, inventory, reports, snippets, webapp evidence, secret-pattern scan over derived artifacts) + `.github/workflows/re-verify.yml` invoking it; `.github/workflows/fetch-webapp.yml` for bundle re-fetch.
- [x] Secret hygiene: analytics key values redacted in all reports/derived extracts (verifier scans them); raw bundle retained byte-identical to the public server responses (documented in `CRYPTO_LAYERS.md` §6).
