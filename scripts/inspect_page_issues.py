import asyncio
import pprint
from playwright.async_api import async_playwright

async def inspect():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={'width': 1920, 'height': 1080})
        await page.goto('http://127.0.0.1:8000/', wait_until='domcontentloaded')
        await page.wait_for_timeout(2000)
        
        # Scroll through entire page to trigger lazy loading
        await page.evaluate('''async () => {
            for (let y = 0; y < document.body.scrollHeight; y += 500) {
                window.scrollTo(0, y);
                await new Promise(r => setTimeout(r, 60));
            }
            window.scrollTo(0, 0);
        }''')
        await page.wait_for_timeout(1000)
        
        img_info = await page.evaluate('''() => {
            const results = [];
            const allImages = Array.from(document.querySelectorAll('img'));
            for (const el of allImages) {
                const rect = el.getBoundingClientRect();
                const isLoaded = el.complete && el.naturalWidth > 0;
                results.push({
                    src: el.src,
                    datasetSrc: el.dataset.src || null,
                    alt: el.alt,
                    loaded: isLoaded,
                    naturalWidth: el.naturalWidth,
                    naturalHeight: el.naturalHeight,
                    width: Math.round(rect.width),
                    height: Math.round(rect.height),
                    top: Math.round(rect.top + window.scrollY),
                    classes: el.className,
                    parentClasses: el.parentElement ? el.parentElement.className : '',
                    displayed: window.getComputedStyle(el).display !== 'none' && window.getComputedStyle(el).visibility !== 'hidden'
                });
            }
            return results;
        }''')
        
        unloaded = [img for img in img_info if not img['loaded']]
        print(f"Total images on page: {len(img_info)}")
        print(f"Broken / Unloaded images: {len(unloaded)}")
        print("=" * 80)
        for i, u in enumerate(unloaded):
            print(f"[{i+1}] ALT: '{u['alt']}' | TOP: {u['top']}px | SIZE: {u['width']}x{u['height']} | DISPLAYED: {u['displayed']}")
            print(f"     SRC: {u['src']}")
            print(f"     CLASS: '{u['classes']}' | PARENT: '{u['parentClasses']}'")
            print("-" * 80)
            
        await browser.close()

if __name__ == '__main__':
    asyncio.run(inspect())
