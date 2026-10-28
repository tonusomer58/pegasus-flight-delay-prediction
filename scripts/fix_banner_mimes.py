from pathlib import Path
import re

html_path = Path("src/ui/static/index.html")
content = html_path.read_text(encoding="utf-8")

# Fix all <source> tags with mismatched type="image/webp"
# If srcset ends with .jpg or .jpeg -> image/jpeg
# If srcset ends with .png -> image/png

def replace_source_type(match):
    tag = match.group(0)
    srcset = match.group(1)
    if srcset.lower().endswith(('.jpg', '.jpeg')):
        return tag.replace('type="image/webp"', 'type="image/jpeg"')
    elif srcset.lower().endswith('.png'):
        return tag.replace('type="image/webp"', 'type="image/png"')
    return tag

new_content = re.sub(r'<source\s+[^>]*srcset="([^"]+)"[^>]*type="image/webp"[^>]*>', replace_source_type, content)

# Also ensure main-banner__img for ozbekistan doesn't have artificial 375x244 constraints in attributes
# Replace width="375" with width="1920" height="400"
new_content = new_content.replace(
    'src="/files/ana_sayfa_hero_banner/TR/2026/bolbol/ozbekistan_89_euro/web_desktop_1920x400.jpg" width="375"/>',
    'src="/files/ana_sayfa_hero_banner/TR/2026/bolbol/ozbekistan_89_euro/web_desktop_1920x400.jpg" width="1920" height="400"/>'
)

if new_content != content:
    html_path.write_text(new_content, encoding="utf-8")
    print("[OK] Updated index.html: corrected MIME types and image dimensions for banners.")
else:
    print("[SKIP] No changes needed in index.html.")
