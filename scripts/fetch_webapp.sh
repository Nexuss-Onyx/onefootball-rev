#!/usr/bin/env bash
# Fetch the OneFootball TV remote webapp (the URL loaded by the native shell)
# and store raw evidence under re_artifacts/webapp/raw/.
# Used by .github/workflows/fetch-webapp.yml (sandbox egress may block tvapp.*).
set -euo pipefail
BASE="${BASE:-https://tvapp.onefootball.com/android-tv/latest}"
UA="Mozilla/5.0 (Linux; Android TV 12; RE-evidence-fetch)"
OUT="re_artifacts/webapp/raw"
mkdir -p "$OUT/static/js" "$OUT/static/css" "$OUT/external"
fetch(){ curl -fsSL --retry 3 --retry-delay 2 -A "$UA" "$1" -o "$2"; echo "fetched $1 -> $2 ($(stat -c%s "$2") bytes)"; }
fetch "$BASE/index.html" "$OUT/index.html"
fetch "$BASE/manifest.json" "$OUT/manifest.json" || echo "WARN manifest.json fetch failed"
fetch "$BASE/external/avo.js" "$OUT/external/avo.js" || echo "WARN avo.js fetch failed"
# discover main bundle + css names from index.html (robust to hash rotation)
MAIN_JS=$(grep -oE 'static/js/main\.[a-f0-9]+\.js' "$OUT/index.html" | head -1)
CSS=$(grep -oE 'static/css/main\.[a-f0-9]+\.css' "$OUT/index.html" | head -1 || true)
echo "main bundle: $MAIN_JS ; css: ${CSS:-none}"
fetch "$BASE/$MAIN_JS" "$OUT/$MAIN_JS"
[ -n "${CSS:-}" ] && fetch "$BASE/$CSS" "$OUT/$CSS" || true
fetch "$BASE/${MAIN_JS}.LICENSE.txt" "$OUT/${MAIN_JS}.LICENSE.txt" || echo "WARN LICENSE fetch failed (optional)"
# lazy chunks: parse webpack hash map {0:"...",1:"...",...} from main bundle
python3 - "$OUT/$MAIN_JS" "$BASE" "$OUT" << 'PYEOF'
import re,sys,pathlib
main,base,out=sys.argv[1],sys.argv[2],pathlib.Path(sys.argv[3])
txt=pathlib.Path(main).read_text(errors="replace")
m=re.search(r'\{(\d+:"[a-f0-9]+"(?:,\d+:"[a-f0-9]+")+)', txt)
hashes={}
if m:
    for k,v in re.findall(r'(\d+):"([a-f0-9]+)"', m.group(1)):
        hashes[int(k)]=v
print(f"chunk hash map: {len(hashes)} entries")
pathlib.Path("re_artifacts/webapp/chunk_map.json").write_text(
    __import__("json").dumps({str(k):f"static/js/{k}.{v}.chunk.js" for k,v in sorted(hashes.items())},indent=2))
for i,h in sorted(hashes.items()):
    print(f"static/js/{i}.{h}.chunk.js")
PYEOF
# download chunks listed in chunk_map.json
python3 - << 'PYEOF'
import json,subprocess,os
m=json.load(open("re_artifacts/webapp/chunk_map.json"))
for rel in m.values():
    dest=os.path.join("re_artifacts/webapp/raw",rel)
    if os.path.exists(dest) and os.path.getsize(dest)>0: continue
    print("fetch chunk",rel)
    subprocess.run(["curl","-fsSL","--retry","3","-A","Mozilla/5.0 (Linux; Android TV 12; RE-evidence-fetch)",
                    f"https://tvapp.onefootball.com/android-tv/latest/{rel}","-o",dest],check=False)
PYEOF
sha256sum "$OUT/$MAIN_JS" "$OUT/index.html" > re_artifacts/meta/webapp_bundle.sha256 || true
cat re_artifacts/meta/webapp_bundle.sha256 || true
