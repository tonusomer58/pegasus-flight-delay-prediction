import asyncio
import sys
import io
from playwright.async_api import async_playwright

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

async def inspect():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={'width': 1920, 'height': 1080})
        await page.goto('http://127.0.0.1:8000/', wait_until='domcontentloaded')
        await page.wait_for_timeout(2000)
        
        # Scroll down to ensure everything is rendered
        await page.evaluate('''async () => {
            for (let y = 0; y < document.body.scrollHeight; y += 400) {
                window.scrollTo(0, y);
                await new Promise(r => setTimeout(r, 40));
            }
            window.scrollTo(0, 0);
        }''')
        await page.wait_for_timeout(1000)
        
        logos = await page.evaluate('''() => {
            const results = [];
            const imgs = document.querySelectorAll('img');
            for (const el of imgs) {
                const rect = el.getBoundingClientRect();
                const style = window.getComputedStyle(el);
                results.push({
                    src: el.src,
                    currentSrc: el.currentSrc,
                    alt: el.alt,
                    classes: el.className,
                    id: el.id,
                    naturalWidth: el.naturalWidth,
                    naturalHeight: el.naturalHeight,
                    displayWidth: Math.round(rect.width),
                    displayHeight: Math.round(rect.height),
                    top: Math.round(rect.top + window.scrollY),
                    visible: style.display !== 'none' && style.visibility !== 'hidden' && style.opacity !== '0'
                });
            }
            return results;
        }''')
        
        print(f"Total img tags on page: {len(logos)}")
        
        # Filter for items that might be broken or 0 size
        broken = []
        for l in logos:
            is_loaded = l['naturalWidth'] > 0
            # If visible and displayed but not loaded
            if l['visible'] and l['displayWidth'] > 0 and not is_loaded:
                broken.append(l)
            # Or if it's an image with placeholder or preview
            elif 'preview' in l['src'].lower() or 'placeholder' in l['src'].lower() or 'thumb' in l['src'].lower():
                broken.append(l)
                
        print(f"\nPotential broken/placeholder images: {len(broken)}")
        for b in broken:
            print(f"  ALT: '{b['alt']}' | TOP: {b['top']}px | SIZE: {b['displayWidth']}x{b['displayHeight']}")
            print(f"  SRC: {b['src']}")
            print(f"  NATURAL: {b['naturalWidth']}x{b['naturalHeight']}")
            print("-" * 60)
            
        await browser.close()

if __name__ == '__main__':
    asyncio.run(inspect())
