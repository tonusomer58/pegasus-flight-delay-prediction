import asyncio
import sys
import io
from pathlib import Path
from playwright.async_api import async_playwright

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

async def test_ek_hizmetler():
    print("Launching Chromium...", flush=True)
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={'width': 1920, 'height': 1080})
        
        print("Navigating to http://127.0.0.1:8000/ ...", flush=True)
        await page.goto("http://127.0.0.1:8000/", wait_until="domcontentloaded", timeout=15000)
        await page.wait_for_timeout(2000)
        
        # Locate the Ek Hizmetler section
        ek_hizmetler_section = page.locator(".new-design-service")
        await ek_hizmetler_section.scroll_into_view_if_needed()
        await page.wait_for_timeout(1000)
        
        # Check initial slides
        slides = await page.locator(".item-service-slide").all()
        print(f"Total slides found in DOM: {len(slides)}", flush=True)
        
        for i, slide in enumerate(slides):
            is_visible = await slide.is_visible()
            title = await slide.locator("h3").inner_text() if await slide.locator("h3").count() > 0 else ""
            img_count = await slide.locator("img").count()
            img_src = await slide.locator("img").get_attribute("src") if img_count > 0 else ""
            img_loaded = False
            if img_count > 0:
                img_loaded = await slide.locator("img").evaluate("img => img.complete && img.naturalWidth > 0")
                
            print(f"Initial Slide [{i+1}/12] {title}: Visible={is_visible}, ImgLoaded={img_loaded}", flush=True)
            
        # Take screenshot of the initial state
        screenshot_initial = Path("src/ui/static/test_ek_hizmetler_initial.png")
        await ek_hizmetler_section.screenshot(path=str(screenshot_initial))
        print(f"Saved initial screenshot to: {screenshot_initial}", flush=True)
        
        # Click the right arrow with force=True
        next_btn = page.locator(".item-service-swiper__next").first
        print("Clicking next arrow (.item-service-swiper__next.first) with force=True...", flush=True)
        await next_btn.click(force=True)
        await page.wait_for_timeout(1000)
        
        # Check slides after clicking next
        for i, slide in enumerate(slides):
            is_visible = await slide.is_visible()
            title = await slide.locator("h3").inner_text() if await slide.locator("h3").count() > 0 else ""
            img_loaded = False
            if await slide.locator("img").count() > 0:
                img_loaded = await slide.locator("img").evaluate("img => img.complete && img.naturalWidth > 0")
            print(f"After-Next Slide [{i+1}/12] {title}: Visible={is_visible}, ImgLoaded={img_loaded}", flush=True)
            
        # Take screenshot after clicking next
        screenshot_next = Path("src/ui/static/test_ek_hizmetler_next.png")
        await ek_hizmetler_section.screenshot(path=str(screenshot_next))
        print(f"Saved next screenshot to: {screenshot_next}", flush=True)
        
        # Click the prev arrow to go back
        prev_btn = page.locator(".item-service-swiper__prev").first
        print("Clicking prev arrow (.item-service-swiper__prev.first) with force=True...", flush=True)
        await prev_btn.click(force=True)
        await page.wait_for_timeout(1000)
        
        # Take screenshot after returning
        screenshot_back = Path("src/ui/static/test_ek_hizmetler_back.png")
        await ek_hizmetler_section.screenshot(path=str(screenshot_back))
        print(f"Saved return screenshot to: {screenshot_back}", flush=True)
        
        await browser.close()
        print("All tests completed successfully!", flush=True)

if __name__ == '__main__':
    asyncio.run(test_ek_hizmetler())
