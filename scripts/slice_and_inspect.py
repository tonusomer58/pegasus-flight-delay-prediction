from PIL import Image
from pathlib import Path

img_path = Path("src/ui/static/full_page_calibrated.png")
im = Image.open(img_path)
width, height = im.size
print(f"Full page dimensions: {width}x{height}")

# Slices to inspect
slices = [
    ("top_header_hero", 0, 650),
    ("search_occ_bar", 400, 1100),
    ("ek_hizmetler_area", 950, 1500),
    ("bolbol_world", 1450, 2050),
    ("quick_explore_banners", 2000, 2600),
    ("app_download_banner", height - 1200, height - 400),
    ("footer_sponsors_bottom", height - 450, height)
]

for name, top, bot in slices:
    top = max(0, min(top, height))
    bot = max(0, min(bot, height))
    cropped = im.crop((0, top, width, bot))
    out_file = Path(f"src/ui/static/slice_{name}.png")
    cropped.save(out_file)
    print(f"Saved {name}: {out_file} ({width}x{bot-top})")
