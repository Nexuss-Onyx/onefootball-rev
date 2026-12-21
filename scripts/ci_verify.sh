#!/usr/bin/env bash
# CI verifier for the OneFootball TV RE evidence pack.
# Stdlib-only (bash + python3 + coreutils). Exit 1 if any check fails.
set -u
cd "$(dirname "$0")/.." || exit 1
FAIL=0
ok(){ echo "ok - $1"; }
bad(){ echo "FAIL - $1"; FAIL=1; }
check_file(){ [ -s "$1" ] && ok "$2 ($1)" || bad "$2 missing/empty: $1"; }
check_contains(){ if grep -qF "$2" "$1" 2>/dev/null; then ok "$3"; else bad "$3 -- '$2' not in $1"; fi; }

echo "== APK hash =="
if sha256sum -c re_artifacts/meta/apk.sha256 >/dev/null 2>&1; then ok "apk.sha256"; else bad "apk.sha256 mismatch"; fi

echo "== Inventory / manifest =="
python3 - << 'PY' || FAIL=1
import json,sys
inv=json.load(open("re_artifacts/meta/apk_inventory.json"))
exp={"package":"de.motain.iliga","version_name":"1.6.3","version_code":"2010603900","min_sdk":"25","target_sdk":"35"}
for k,v in exp.items():
    assert inv.get(k)==v, f"inventory {k}={inv.get(k)!r} != {v!r}"
assert inv["native_libs"]==[], "native_libs must be empty"
assert len(inv["dex_files"])==3, "expected 3 dex files"
assert "de.motain.iliga.MainActivity" in inv["activities"]
assert "android.permission.INTERNET" in inv["permissions"]
print("ok - apk_inventory.json identity (package/version/sdk/dex/no-native-libs)")
PY
check_contains re_artifacts/meta/AndroidManifest.xml.txt 'package="de.motain.iliga"' "manifest package"
check_contains re_artifacts/meta/AndroidManifest.xml.txt 'usesCleartextTraffic="true"' "manifest cleartext=true"
check_contains re_artifacts/meta/AndroidManifest.xml.txt 'LEANBACK_LAUNCHER' "manifest leanback launcher"
check_contains re_artifacts/meta/endpoint_strings.txt 'tvapp.onefootball.com/android-tv/latest/index.html' "endpoint strings tvapp URL"

echo "== Required reports =="
for f in reports/FINAL_RE_REPORT.md reports/METADATA_PLATFORM_FINDINGS.md reports/STREAMING_AND_SUBTITLE_FINDINGS.md reports/CRYPTO_LAYERS.md reports/SECURITY_RATING.md reports/EVIDENCE_INDEX.md reports/RUNTIME_CAPTURE_GUIDE.md reports/VERIFICATION_CHECKLIST.md; do
  check_file "$f" "report present"
done
check_contains reports/FINAL_RE_REPORT.md 'Q1' "final report Q1"
check_contains reports/FINAL_RE_REPORT.md 'Q2' "final report Q2"
check_contains reports/FINAL_RE_REPORT.md 'CONFIRMED' "final report CONFIRMED labels"
check_contains reports/METADATA_PLATFORM_FINDINGS.md 'api.onefootball.com' "Q1 api host"
check_contains reports/METADATA_PLATFORM_FINDINGS.md 'xpa-tv-backend/v1/match' "Q1 match endpoint"
check_contains reports/METADATA_PLATFORM_FINDINGS.md 'screen_link' "Q1 screen_link"
check_contains reports/STREAMING_AND_SUBTITLE_FINDINGS.md 'ExoPlayer' "Q2 ExoPlayer"
check_contains reports/STREAMING_AND_SUBTITLE_FINDINGS.md 'widevine' "Q2 widevine (case-insensitive check below)" || true
grep -qi 'widevine' reports/STREAMING_AND_SUBTITLE_FINDINGS.md && ok "Q2 widevine" || bad "Q2 widevine"
check_contains reports/STREAMING_AND_SUBTITLE_FINDINGS.md 'setClosedCaptions' "Q2 subtitle bridge"
check_contains reports/CRYPTO_LAYERS.md '5099231f' "crypto cert sha256 prefix"
check_contains reports/SECURITY_RATING.md '4 / 10' "security rating value"
check_contains reports/RUNTIME_CAPTURE_GUIDE.md 'BLOCKED' "runtime guide BLOCKED"
check_contains reports/RUNTIME_CAPTURE_GUIDE.md 'mitmproxy' "runtime guide mitmproxy commands"
check_contains reports/EVIDENCE_INDEX.md 'js_inventory' "evidence index js inventory"

echo "== Snippets =="
N=$(find re_artifacts/jadx/snippets -name '*.txt' 2>/dev/null | wc -l)
if [ "$N" -ge 10 ]; then ok "snippets >=10 ($N)"; else bad "snippets >=10 (found $N)"; fi
for s in re_artifacts/jadx/snippets/01_MainActivity_onCreate.txt re_artifacts/jadx/snippets/05_PlayerExo_loadVideoUrl_loadLicenseUrl.txt re_artifacts/jadx/snippets/08_PlayerExo_setDrmSecurityLevel3.txt re_artifacts/jadx/snippets/15_JS_interface_inventory.txt re_artifacts/jadx/snippets/18_BuildConfig_values.txt; do
  check_file "$s" "key snippet"
done
check_contains re_artifacts/jadx/snippets/18_BuildConfig_values.txt 'https://tvapp.onefootball.com/android-tv/latest/index.html' "snippet18 BuildConfig URL"
check_contains re_artifacts/jadx/snippets/15_JS_interface_inventory.txt 'window.ExoPlayer' "snippet15 ExoPlayer bridge"

echo "== Webapp evidence =="
check_file re_artifacts/meta/webapp_bundle.sha256 "webapp bundle hashes"
check_file re_artifacts/meta/webapp_index.sha256 "webapp index hash"
check_file re_artifacts/webapp/raw/index.html "raw index.html"
check_file re_artifacts/webapp/raw/static/js/main.bc73bf4c.js "raw main bundle"
check_file re_artifacts/webapp/chunk_map.json "chunk map"
check_file re_artifacts/webapp/hosts.txt "hosts"
check_file re_artifacts/webapp/endpoints.txt "endpoints"
check_file re_artifacts/webapp/js_inventory.txt "js inventory"
if sha256sum -c re_artifacts/meta/webapp_bundle.sha256 >/dev/null 2>&1; then ok "webapp bundle sha256 (main+index)"; else bad "webapp bundle sha256 mismatch"; fi
# webapp_index.sha256 records the hash of the as-fetched (unredacted) server index.html;
# the baseline committed copy re_artifacts/webapp/index.html is the redacted variant, so
# compare the recorded hash value against the raw fetched file rather than sha256sum -c on the baseline path.
EXPECTED_IDX=$(awk '{print $1}' re_artifacts/meta/webapp_index.sha256)
ACTUAL_IDX=$(sha256sum re_artifacts/webapp/raw/index.html | awk '{print $1}')
if [ "$EXPECTED_IDX" = "$ACTUAL_IDX" ]; then ok "webapp index sha256 == raw fetched index (931a4b25...)"; else bad "webapp index sha256 mismatch (expected $EXPECTED_IDX got $ACTUAL_IDX)"; fi
check_contains re_artifacts/webapp/hosts.txt 'api.onefootball.com' "hosts api.onefootball.com"
check_contains re_artifacts/webapp/hosts.txt 'ott-assets.onefootball.com' "hosts ott-assets"
check_contains re_artifacts/webapp/js_inventory.txt 'ExoPlayer.loadSource' "js inventory ExoPlayer.loadSource"
check_contains re_artifacts/webapp/js_inventory.txt 'captionsavailable: ABSENT' "js inventory captionsavailable ABSENT"
check_contains re_artifacts/webapp/js_inventory.txt "occurrences in all fetched JS (incl. avo.js): 0" "js inventory graphql=0"
# raw bundle still contains the endpoint literals (evidence integrity)
grep -q 'xpa-tv-backend/v1/navigation/' re_artifacts/webapp/raw/static/js/main.bc73bf4c.js >/dev/null 2>&1 && ok "raw bundle navigation literal" || bad "raw bundle navigation literal missing"
grep -q 'la_widevine_url' re_artifacts/webapp/raw/static/js/7.27eec48f.chunk.js >/dev/null 2>&1 && ok "raw bundle la_widevine_url literal" || bad "raw bundle la_widevine_url missing"

echo "== Tool versions / workflows / scripts =="
check_file re_artifacts/meta/tool_versions.txt "tool_versions"
check_contains re_artifacts/meta/tool_versions.txt 'androguard' "tool_versions androguard"
check_file scripts/ci_verify.sh "ci_verify.sh"
check_file scripts/dump_snippets.py "dump_snippets.py"
check_file scripts/analyze_webapp.py "analyze_webapp.py"
check_file scripts/fetch_webapp.sh "fetch_webapp.sh"
check_file scripts/extract_webapp_endpoints.py "extract_webapp_endpoints.py"
check_file .github/workflows/re-verify.yml "re-verify workflow"
check_contains .github/workflows/re-verify.yml 'ci_verify.sh' "re-verify runs verifier"
check_file .github/workflows/fetch-webapp.yml "fetch workflow"
check_contains .github/workflows/fetch-webapp.yml 'fetch_webapp.sh' "fetch workflow runs fetch script"

echo "== Secret-pattern scan (derived artifacts only; raw bundle is the as-served public artifact) =="
SCAN_FAIL=0
for f in reports/*.md re_artifacts/webapp/hosts.txt re_artifacts/webapp/endpoints.txt re_artifacts/webapp/js_inventory.txt; do
  # analytics key literals: KEYWORD + ':' + quoted 16+ char token (values must be redacted/absent)
  if grep -qE '(REACT_APP_(AVO_API|RUDDERANALYTICS)_KEY|apiKey|write[_-]?key)["'"'"']?[[:space:]]*[:=][[:space:]]*["'"'"'][A-Za-z0-9_\-]{16,}' "$f" 2>/dev/null; then
    echo "FAIL - possible secret value in $f"; SCAN_FAIL=1
  fi
done
[ "$SCAN_FAIL" = 0 ] && ok "no analytics-key values in reports/derived extracts" || FAIL=1

echo "== Summary =="
if [ "$FAIL" = 0 ]; then echo "ALL CHECKS PASSED"; exit 0; else echo "CHECKS FAILED"; exit 1; fi
