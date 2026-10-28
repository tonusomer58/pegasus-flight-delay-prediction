import asyncio
from playwright.async_api import async_playwright

async def verify():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1920, "height": 1080})
        await page.goto("http://127.0.0.1:8000/", wait_until="domcontentloaded")
        await page.wait_for_timeout(2500)
        
        # Verify visibility in DOM
        data = await page.evaluate('''() => {
            const slides = document.querySelectorAll('.item-service-slide');
            const visibleSlides = [];
            slides.forEach((s, i) => {
                const rect = s.getBoundingClientRect();
                const style = getComputedStyle(s);
                const itemStyle = s.querySelector('.item-service') ? getComputedStyle(s.querySelector('.item-service')) : null;
                const isActuallyVisible = style.visibility !== 'hidden' && style.display !== 'none' && parseFloat(style.opacity) > 0 &&
                                          itemStyle && itemStyle.visibility !== 'hidden' && itemStyle.display !== 'none' && parseFloat(itemStyle.opacity) > 0;
                if (isActuallyVisible) {
                    visibleSlides.push({
                        idx: i,
                        title: s.querySelector('h3') ? s.querySelector('h3').textContent.trim() : '',
                        left: Math.round(rect.left),
                        right: Math.round(rect.right),
                        width: Math.round(rect.width)
                    });
                }
            });
            
            const nextBtn = document.querySelector('.item-service-swiper__next');
            const prevBtn = document.querySelector('.item-service-swiper__prev');
            const titleRow = document.querySelector('.title-row, h1.title');
            
            return {
                visibleCount: visibleSlides.length,
                visibleSlides,
                nextBtnVisible: nextBtn ? getComputedStyle(nextBtn).display !== 'none' && getComputedStyle(nextBtn).visibility !== 'hidden' : false,
                prevBtnVisible: prevBtn ? getComputedStyle(prevBtn).display !== 'none' && getComputedStyle(prevBtn).visibility !== 'hidden' : false,
                titleRowExists: !!titleRow && getComputedStyle(titleRow).display !== 'none'
            };
        }''')
        
        print("DOM Verification Results:")
        print(f"Visible slides count: {data['visibleCount']} (Expected: exactly 7)")
        for s in data['visibleSlides']:
            print(f"  Slide {s['idx']}: {s['title']} [left: {s['left']}, right: {s['right']}]")
        print(f"Next button visible: {data['nextBtnVisible']}")
        print(f"Prev button visible: {data['prevBtnVisible']} (Expected: False at start)")
        print(f"Orphan 'En Ucuz Uçak Biletleri' title visible: {data['titleRowExists']} (Expected: False)")
        
        section = page.locator(".new-design-service").first
        await section.screenshot(path="src/ui/static/verified_ek_hizmetler_original_match.png")
        print("Saved: src/ui/static/verified_ek_hizmetler_original_match.png")
        
        # Test navigation
        next_btn = page.locator(".item-service-swiper__next").first
        await next_btn.click(force=True)
        await page.wait_for_timeout(1000)
        await section.screenshot(path="src/ui/static/verified_ek_hizmetler_next.png")
        print("Saved: src/ui/static/verified_ek_hizmetler_next.png")
        
        prev_btn = page.locator(".item-service-swiper__prev").first
        await prev_btn.click(force=True)
        await page.wait_for_timeout(1000)
        await section.screenshot(path="src/ui/static/verified_ek_hizmetler_prev.png")
        print("Saved: src/ui/static/verified_ek_hizmetler_prev.png")
        
        await browser.close()

if __name__ == '__main__':
    asyncio.run(verify())
