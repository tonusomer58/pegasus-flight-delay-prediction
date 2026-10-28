import re
from pathlib import Path

content = Path('src/ui/static/index.html').read_text(encoding='utf-8')

for attr in ['data-src', 'data-srcset', 'data-original', 'preview', 'placeholder', 'thumb', 'logo']:
    pattern = rf'{attr}="([^"]*)"'
    matches = re.findall(pattern, content, re.IGNORECASE)
    print(f"{attr}: {len(matches)} matches")
    for m in matches[:5]:
        print(f"  {m}")

# Look for all <img> tags and inspect their src vs any data attributes
img_tags = re.findall(r'<img[^>]+>', content, re.IGNORECASE)
print(f"\nTotal <img> tags in index.html: {len(img_tags)}")
for img in img_tags:
    if 'data-' in img or 'lazy' in img:
        # print src and any data- attributes
        src_match = re.search(r'src="([^"]*)"', img)
        src = src_match.group(1) if src_match else ""
        data_matches = re.findall(r'(data-[a-z0-9\-]+="[^"]*")', img)
        if data_matches or 'base64' in img:
            print(f"IMG: {src} -> {data_matches}")
