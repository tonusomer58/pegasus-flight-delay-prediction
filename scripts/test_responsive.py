import asyncio
import sys
import io
from pathlib import Path
from playwright.async_api import async_playwright

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

VIEWPORTS = [
    {"name": "desktop_1920", "width": 1920, "height": 1080},
    {"name": "desktop_1440", "width": 1440, "height": 900},
    {"name": "laptop_1200", "width": 1200, "height": 800},
    {"name": "tablet_992", "width": 992, "height": 800},
    {"name": "tablet_768", "width": 768, "height": 1024},
    {"name": "mobile_390", "width": 390, "height": 844},
]

async def check_responsive():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        
        all_passed = True
        for vp in VIEWPORTS:
            page = await browser.new_page(viewport={"width": vp["width"], "height": vp["height"]})
            await page.goto("http://127.0.0.1:8000/", wait_until="domcontentloaded")
            await page.wait_for_timeout(2000)
            
            # Check horizontal overflow
            overflow_info = await page.evaluate('''() => {
                const docWidth = document.documentElement.scrollWidth;
                const winWidth = window.innerWidth;
                const bodyWidth = document.body.scrollWidth;
                
                // Find any elements overflowing right
                const overflowingElements = [];
                const all = document.querySelectorAll('*');
                for (const el of all) {
                    const rect = el.getBoundingClientRect();
                    if (rect.right > winWidth + 2) {
                        overflowingElements.push({
                            tag: el.tagName,
                            id: el.id,
                            className: el.className ? String(el.className).slice(0, 50) : '',
                            right: Math.round(rect.right),
                            width: Math.round(rect.width)
                        });
                    }
                }
                
                // Check booking form tabs width & scroll
                const tabs = document.querySelector('.Tabs__wrapper');
                const tabsItem = document.querySelector('.Tabs__item');
                
                // Check passenger label vs input position
                const passLbl = document.querySelector('.PassengerSelect__label');
                const passInp = document.querySelector('.PassengerSelect__input');
                let passCollision = false;
                if (passLbl && passInp) {
                    const rLbl = passLbl.getBoundingClientRect();
                    const rInp = passInp.getBoundingClientRect();
                    // If bottom of label is significantly below top of input
                    if (rLbl.bottom > rInp.top + 5 && rLbl.left < rInp.right && rLbl.right > rInp.left) {
                        passCollision = true;
                    }
                }
                
                return {
                    docWidth,
                    winWidth,
                    hasOverflow: docWidth > winWidth,
                    overflowAmount: docWidth - winWidth,
                    topOverflowing: overflowingElements.slice(0, 5),
                    passCollision
                };
            }''')
            
            print(f"\n=======================================================")
            print(f"VIEWPORT: {vp['name']} ({vp['width']}x{vp['height']})")
            print(f"Horizontal Overflow: {overflow_info['hasOverflow']} (Doc: {overflow_info['docWidth']}px, Win: {overflow_info['winWidth']}px, Excess: {overflow_info['overflowAmount']}px)")
            print(f"Passenger Label Collision: {overflow_info['passCollision']}")
            
            if overflow_info['hasOverflow']:
                all_passed = False
                print(f"Overflowing elements ({len(overflow_info['topOverflowing'])}):")
                for el in overflow_info['topOverflowing']:
                    print(f"  <{el['tag']} id='{el['id']}' class='{el['className']}'> width={el['width']}px, right={el['right']}px")
            
            # Screenshot of top section
            screenshot_path = f"src/ui/static/test_responsive_{vp['name']}.png"
            await page.screenshot(path=screenshot_path, full_page=False)
            print(f"Screenshot saved: {screenshot_path}")
            
            await page.close()
            
        await browser.close()
        
        print("\n=======================================================")
        if all_passed:
            print("[SUCCESS] All 6 viewports have ZERO horizontal overflow!")
        else:
            print("[FAIL] Some viewports still have overflow!")

if __name__ == '__main__':
    asyncio.run(check_responsive())
