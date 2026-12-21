#!/usr/bin/env python3
"""Extract hosts + endpoint-like strings from the fetched TV webapp bundle.
Queries are stripped and secret-looking values redacted. Prints a summary."""
import re, pathlib, hashlib, json
raw = pathlib.Path("re_artifacts/webapp/raw")
out_hosts = pathlib.Path("re_artifacts/webapp/hosts.txt")
out_ep = pathlib.Path("re_artifacts/webapp/endpoints.txt")
SECRET = re.compile(r'(?i)(api[_-]?key|write[_-]?key|token|secret|password|authorization|bearer|session[_-]?id|client[_-]?id)(["\']?\s*[:=]\s*["\']?)([A-Za-z0-9_\-.\+/=]{8,})')
def redact(s):
    s = SECRET.sub(lambda m: m.group(1)+m.group(2)+"[REDACTED]", s)
    # strip URL query strings
    s = re.sub(r'(\w+://[^/"\'`\s]+(?:/[^/"\'`\s?]*))\?[^"\'`\s]*', r'\1', s)
    return s
hosts=set(); endpoints=set()
KEYWORDS = ["onefootball","graphql","/api/","api.","m3u8",".mpd","license","widevine","playready","drm","subtitle","caption","vtt","ttml","anysub","recommend","feed","discover","match","competition","video","stream","playback","vod","manifest","avo.","youbora","npaw","rudder","imasdk","doubleclick","googlead","samsung","foxxum"]
for p in sorted(raw.rglob("*")):
    if not p.is_file(): continue
    try: txt=p.read_text(errors="replace")
    except Exception: continue
    for u in re.findall(r'https?://[A-Za-z0-9._\-~:/?#\[\]@!$&\'()*+,;=%]+', txt):
        m=re.match(r'https?://([^/]+)', u)
        if m: hosts.add(m.group(1))
    # quoted string literals
    for s in re.findall(r'"([^"\\]{4,400})"|\'([^\'\\]{4,400})\'', txt):
        s=s[0] or s[1]
        low=s.lower()
        if any(k in low for k in KEYWORDS):
            endpoints.add(redact(s)[:300])
out_hosts.write_text("\n".join(sorted(hosts))+"\n")
out_ep.write_text("\n".join(sorted(endpoints))+"\n")
print(f"hosts: {len(hosts)} -> {out_hosts}")
print(f"endpoint-like strings: {len(endpoints)} -> {out_ep}")
for h in sorted(hosts): print(" HOST",h)
