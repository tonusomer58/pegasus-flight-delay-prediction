from pathlib import Path

html_p = Path('src/ui/static/index.html')
content = html_p.read_text(encoding='utf-8')

replacements = [
    ('https://\nwww.flypgs.com/assets/img/newsletter-icon.png', '/assets/img/newsletter-icon.png'),
    ('https://www.flypgs.com/assets/img/newsletter-icon.png', '/assets/img/newsletter-icon.png'),
    ('https://mediap.flypgs.com/181/files/newsiteicons/menu-kampanya.webp', '/files/newsiteicons/menu-kampanya.webp'),
    ('https://mediap.flypgs.com/380/files/ucak-biletleri/sehirler/pristine/desktop.webp', '/files/ucak-biletleri/sehirler/pristine/desktop.webp'),
    ('https://chiara.flypgs.com/img/flat/cbot-popup-close.svg?client=flybotai', '/assets/img/cbot-popup-close.svg'),
]

for old, new in replacements:
    if old in content:
        content = content.replace(old, new)
        print(f"Replaced: {old[:40]}... -> {new}")
    else:
        print(f"Not found: {old[:40]}...")

html_p.write_text(content, encoding='utf-8')
print("index.html updated successfully!")
