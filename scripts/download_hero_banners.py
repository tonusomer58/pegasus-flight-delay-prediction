import re
import urllib.request
import sys
import io
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

html_path = Path("src/ui/static/index.html")
content = html_path.read_text(encoding="utf-8")

# Find all mediap urls
mediap_urls = set(re.findall(r'https://mediap\.flypgs\.com//[^\s"\'\)]+', content))
print(f"Total mediap URLs found: {len(mediap_urls)}")

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Referer": "https://www.flypgs.com/"
}

for u in mediap_urls:
    # URL format: https://mediap.flypgs.com//<res>/files/...
    # Extract path starting after /files/
    idx = u.find('/files/')
    if idx != -1:
        rel_files_path = u[idx+1:] # 'files/...'
        local_target = Path("src/ui/static") / rel_files_path
        local_target.parent.mkdir(parents=True, exist_ok=True)
        
        # Try downloading
        download_candidates = [
            u,
            f"https://cdnp.flypgs.com/{rel_files_path}",
            f"https://www.flypgs.com/{rel_files_path}"
        ]
        
        downloaded = False
        for c in download_candidates:
            try:
                req = urllib.request.Request(c, headers=headers)
                with urllib.request.urlopen(req, timeout=8) as r:
                    data = r.read()
                    local_target.write_bytes(data)
                    print(f"Downloaded: {local_target} ({len(data)} bytes) from {c}")
                    downloaded = True
                    break
            except Exception as e:
                pass
        if not downloaded:
            print(f"FAILED to download for: {u}")

# Replace mediap URLs in index.html to local /files/...
# Regex to match https://mediap.flypgs.com//<digits>/files/
new_content = re.sub(r'https://mediap\.flypgs\.com//\d+/files/', '/files/', content)
html_path.write_text(new_content, encoding="utf-8")
print(f"Updated index.html: replaced mediap.flypgs.com references with local /files/ paths")
