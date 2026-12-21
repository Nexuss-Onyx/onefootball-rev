# Evidence Index (baseline)

## Identity / manifest
- `re_artifacts/meta/apk.sha256` — APK SHA-256.
- `re_artifacts/meta/apk_inventory.json` — package/version/SDK/permissions/components/libs/assets.
- `re_artifacts/meta/AndroidManifest.xml.txt` — decoded manifest.
- `re_artifacts/meta/manifest_components.txt` — exported/component inventory.

## DEX / endpoint evidence
- `re_artifacts/meta/endpoint_strings.txt` — extracted HTTP(S) strings from DEX.
- `re_artifacts/meta/interesting_strings.txt` — filtered strings (onefootball/tvapp/player/drm/cdn/auth/etc.).
- `re_artifacts/scripts/dex_strings.py` — minimal DEX string extractor (no androguard).
- `re_artifacts/decoded/classes2.dex` — contains `https://tvapp.onefootball.com/android-tv/latest/index.html` and app bridge classes (`de.motain.iliga.exolib.*`, Foxxum WebView classes).

## Web app shell (remote)
- `re_artifacts/webapp/index.html` — fetched TV web-app entry HTML (Rudder write key redacted).
- `re_artifacts/meta/webapp_index.sha256` — hash of fetched HTML artifact.

## Initial synthesis
- `reports/INITIAL_FINDINGS.md` — static baseline answers/leads (CONFIRMED/INFERRED/BLOCKED).
- `HARNESS/AGENT_HARNESS_PROMPT.md` — full RE workflow for external agent.
