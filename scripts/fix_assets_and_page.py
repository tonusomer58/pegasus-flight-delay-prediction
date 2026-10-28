import re
import os
import sys
import io
import urllib.request
from pathlib import Path

# Fix Windows console encoding
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

html_path = Path('src/ui/static/index.html')
content = html_path.read_text(encoding='utf-8')

cdnp_urls = sorted(list(set(re.findall(r'https://cdnp\.flypgs\.com/[^"\'\s\)]+', content))))

print(f"Total CDNP URLs: {len(cdnp_urls)}")
missing = []
for u in cdnp_urls:
    rel_path = u.replace('https://cdnp.flypgs.com/', '')
    local_p = Path('src/ui/static') / rel_path
    if local_p.exists():
        print(f"  [OK] {rel_path} ({local_p.stat().st_size} bytes)")
    else:
        print(f"  [MISSING] {rel_path} -> {u}")
        missing.append((u, local_p))

print(f"\nMissing CDNP files: {len(missing)}")

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": "https://www.flypgs.com/"
}

for u, lp in missing:
    try:
        lp.parent.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(u, headers=headers)
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = resp.read()
            lp.write_bytes(data)
            print(f"  Downloaded: {lp} ({len(data)} bytes)")
    except Exception as e:
        print(f"  FAILED to download {u}: {e}")
