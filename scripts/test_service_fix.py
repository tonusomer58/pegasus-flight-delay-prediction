import asyncio
from playwright.async_api import async_playwright

test_css = """
/* HIDE UNWANTED TITLE */
h1.title, .title-row {
    display: none !important;
}

/* SECTION CONTAINER */
.new-design-service {
    margin: 40px auto 60px !important;
    width: 100% !important;
    max-width: 100vw !important;
    overflow: hidden !important;
}

.new-design-service .container {
    max-width: 1200px !important;
    margin: 0 auto !important;
    padding: 0 !important;
}

.new-design-service .new-service-add-title {
    font-size: 32px !important;
    font-weight: 700 !important;
    letter-spacing: -0.4px !important;
    text-align: center !important;
    color: rgb(48, 70, 89) !important;
    margin-bottom: 24px !important;
}

/* SWIPER CONTAINER & WRAPPER */
.new-design-service .add-services-new-container {
    width: 100% !important;
    max-width: 1200px !important;
    margin: 0 auto !important;
}

.new-design-service .item-service-list {
    width: 100% !important;
    display: flex !important;
    justify-content: center !important;
    position: relative !important;
}

.new-design-service .item-service-swiper {
    width: 1180px !important;
    max-width: 1180px !important;
    padding: 10px 52px 20px 52px !important;
    overflow: hidden !important;
    position: relative !important;
}

.new-design-service .swiper-wrapper {
    display: flex !important;
    width: max-content !important;
    align-items: center !important;
}

/* SLIDES */
.new-design-service .item-service-slide {
    width: 142px !important;
    min-width: 142px !important;
    max-width: 142px !important;
    height: 180px !important;
    margin-right: 12px !important;
    display: flex !important;
    justify-content: center !important;
    align-items: center !important;
    transition: opacity 0.3s ease, visibility 0.3s ease !important;
}

.new-design-service .item-service-slide.swiper-slide-visible {
    visibility: visible !important;
    opacity: 1 !important;
    pointer-events: auto !important;
}

.new-design-service .item-service-slide.swiper-slide-visible .item-service {
    visibility: visible !important;
    opacity: 1 !important;
    pointer-events: auto !important;
}

.new-design-service .item-service-slide:not(.swiper-slide-visible) {
    visibility: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
}

.new-design-service .item-service-slide:not(.swiper-slide-visible) .item-service {
    visibility: hidden !important;
    opacity: 0 !important;
    pointer-events: none !important;
}

.new-design-service .item-service {
    width: 142px !important;
    height: 180px !important;
    background: #ffffff !important;
    border-radius: 12px !important;
    box-shadow: 0 4px 14px rgba(0, 0, 0, 0.06) !important;
    display: flex !important;
    flex-direction: column !important;
    justify-content: space-between !important;
    position: relative !important;
}

/* NEXT & PREV BUTTONS */
.new-design-service .item-service-swiper__next,
.new-design-service .item-service-swiper__prev {
    position: absolute !important;
    top: 50% !important;
    transform: translateY(-50%) !important;
    width: 40px !important;
    height: 40px !important;
    min-width: 40px !important;
    min-height: 40px !important;
    border-radius: 50% !important;
    background: #ffffff !important;
    border: 1px solid #e2e8f0 !important;
    box-shadow: 0 2px 10px rgba(0, 0, 0, 0.1) !important;
    cursor: pointer !important;
    z-index: 50 !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    margin: 0 !important;
    outline: none !important;
}

.new-design-service .item-service-swiper__next {
    right: 4px !important;
    left: auto !important;
}

.new-design-service .item-service-swiper__prev {
    left: 4px !important;
    right: auto !important;
}

.new-design-service .item-service-swiper__next.swiper-button-disabled,
.new-design-service .item-service-swiper__prev.swiper-button-disabled,
.new-design-service .item-service-swiper__next.swiper-button-lock,
.new-design-service .item-service-swiper__prev.swiper-button-lock {
    display: none !important;
    opacity: 0 !important;
    pointer-events: none !important;
}

.new-design-service .item-service-swiper__next::after {
    content: '' !important;
    display: inline-block !important;
    width: 9px !important;
    height: 9px !important;
    border-top: 2px solid #556070 !important;
    border-right: 2px solid #556070 !important;
    transform: rotate(45deg) !important;
    margin-right: 3px !important;
}

.new-design-service .item-service-swiper__prev::after {
    content: '' !important;
    display: inline-block !important;
    width: 9px !important;
    height: 9px !important;
    border-bottom: 2px solid #556070 !important;
    border-left: 2px solid #556070 !important;
    transform: rotate(45deg) !important;
    margin-left: 3px !important;
}
"""

async def run_test():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1920, "height": 1080})
        await page.goto("http://127.0.0.1:8000/", wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)
        
        # Inject CSS
        await page.add_style_tag(content=test_css)
        await page.wait_for_timeout(1000)
        
        # Take screenshot of the new design service section
        section = page.locator(".new-design-service").first
        await section.screenshot(path="src/ui/static/test_new_design_service_fixed.png")
        print("Saved: src/ui/static/test_new_design_service_fixed.png")
        
        # Test clicking next button
        next_btn = page.locator(".item-service-swiper__next").first
        if await next_btn.is_visible():
            await next_btn.click(force=True)
            await page.wait_for_timeout(1000)
            await section.screenshot(path="src/ui/static/test_new_design_service_next_clicked.png")
            print("Saved: src/ui/static/test_new_design_service_next_clicked.png")
            
            # Click prev button
            prev_btn = page.locator(".item-service-swiper__prev").first
            if await prev_btn.is_visible():
                await prev_btn.click(force=True)
                await page.wait_for_timeout(1000)
                await section.screenshot(path="src/ui/static/test_new_design_service_prev_clicked.png")
                print("Saved: src/ui/static/test_new_design_service_prev_clicked.png")
                
        await browser.close()

if __name__ == '__main__':
    asyncio.run(run_test())
