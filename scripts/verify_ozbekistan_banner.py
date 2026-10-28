import asyncio
from playwright.async_api import async_playwright

async def verify_ozbekistan_banner():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1920, "height": 1080})
        await page.goto("http://127.0.0.1:8000/", wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)
        
        # Navigate Swiper to slide index 1 (Özbekistan)
        # Find pagination dot for slide 2 or trigger swiper.slideTo(1)
        slide_info = await page.evaluate('''() => {
            const swiperEl = document.querySelector('.main-banner__swiper');
            if (swiperEl && swiperEl.swiper) {
                swiperEl.swiper.slideTo(1, 0); // Slide to index 1 (Özbekistan)
            }
            
            const ozbekistanImg = document.querySelector('img[alt*="Özbekistan"], img[src*="ozbekistan"]');
            if (!ozbekistanImg) return { error: "Image not found" };
            
            const rect = ozbekistanImg.getBoundingClientRect();
            return {
                currentSrc: ozbekistanImg.currentSrc,
                naturalWidth: ozbekistanImg.naturalWidth,
                naturalHeight: ozbekistanImg.naturalHeight,
                renderedWidth: rect.width,
                renderedHeight: rect.height,
                complete: ozbekistanImg.complete
            };
        }''')
        
        print("Özbekistan Banner Image Info:")
        print(slide_info)
        
        # Wait a moment for slide transition
        await page.wait_for_timeout(1000)
        
        # Take a screenshot of the hero banner
        banner_locator = page.locator('#main-banner').first
        await banner_locator.screenshot(path="src/ui/static/test_ozbekistan_banner_quality.png")
        print("Saved screenshot: src/ui/static/test_ozbekistan_banner_quality.png")
        
        await browser.close()

if __name__ == '__main__':
    asyncio.run(verify_ozbekistan_banner())
