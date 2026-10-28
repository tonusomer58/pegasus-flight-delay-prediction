from pathlib import Path

p = Path('src/ui/static/assets/js/eNewsletterPopup/eNewsletterPopup.min.js')
content = p.read_text(encoding='utf-8')

target = 'createNewsPopupHtml:function(){'
replacement = 'createNewsPopupHtml:function(){if(document.querySelector(".enl-popup"))return;'

if target in content:
    content = content.replace(target, replacement, 1)
    p.write_text(content, encoding='utf-8')
    print("[OK] Successfully patched eNewsletterPopup.min.js to prevent duplicate popup")
else:
    print("[SKIP] Target already patched or not found")
