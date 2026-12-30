"""Take the project pictures shown on the home page, and the picture shown when a link to
the site is shared, from the running site.

Run it again after changing how a featured project looks:

    uv run flask --app app run                 # in one terminal
    uv run --with playwright --with pillow python tools/previews.py

Add --share to take only the share picture.

Each project picture shows part of one element, 16:10, once per theme.
Playwright needs its browser once: uv run --with playwright playwright install chromium
"""

import io
import sys
from pathlib import Path

from PIL import Image
from playwright.sync_api import Browser, Page, sync_playwright

SITE = "http://localhost:5000"
OUTPUT = Path(__file__).resolve().parent.parent / "app" / "static" / "img" / "previews"
SIZE = (1200, 750)

# slug: (element to show, browser width, picture's left, top and width inside the element).
# A width of None takes the whole element.
SHOTS = {
    "realtime-events": (".diagram", 1240, (350, 2, 740)),
    "warehouse": (".chart-card", 640, (0, 0, None)),
    "coffee-chat-nlp": (".chat-log", 560, (0, 0, None)),
    "review-search": ("[data-playground]", 560, (-16, -16, None)),
}


def prepare(page: Page, slug: str) -> None:
    """Bring a demo to the moment worth showing."""
    page.wait_for_timeout(1200)
    if slug == "realtime-events":
        # The diagram fades what the open scenario does not use; show all of it.
        page.evaluate("document.querySelector('.diagram').classList.remove('has-focus')")
    if slug == "coffee-chat-nlp":
        page.locator("[data-chat-demo]").scroll_into_view_if_needed()
        page.locator(".chat-msg").first.wait_for()
    if slug == "review-search":
        # Leave out the helpers around the search box, so the results fit.
        page.add_style_tag(content=".examples, .search-controls { display: none !important }")
        page.locator("[data-scopes] button", has_text="Outlets").click()
        # Not every machine that runs this script has an emoji font.
        page.evaluate(
            "for (const el of document.querySelectorAll('.hit-type')) el.textContent = 'Outlet'"
        )
    page.wait_for_timeout(400)


# The share picture is the top of the home page, reduced to what is readable as a thumbnail.
SHARE_CSS = """
.site-header, .actions, .facts, .hero-tagline, .flows-head, .flow-labels, .flows li:nth-child(n+4),
.flow > :nth-child(5), .flow > :nth-child(6) { display: none !important; }
.hero { box-sizing: border-box; height: 640px; padding: 56px 0 0 !important; }
.hero .container { width: 1072px; max-width: none; padding: 0; }
.hero-intro { display: block !important; }
.hero-role { font-size: 34px !important; }
.hero h1 { max-width: none; font-size: 88px !important; }
.flows { margin-top: 32px !important; }
.flow { grid-template-columns: 250px 1fr 250px 1fr 290px !important; }
.flow { padding: 9px 0 !important; font-size: 24px !important; line-height: 1.25 !important; }
"""


def share_picture(browser: Browser) -> None:
    page = browser.new_page(
        viewport={"width": 1200, "height": 630},
        color_scheme="dark",
        reduced_motion="reduce",
        bypass_csp=True,
    )
    page.goto(SITE)
    page.add_style_tag(content=SHARE_CSS)
    page.wait_for_timeout(600)
    target = OUTPUT.parent / "share.png"
    page.screenshot(path=target)
    print(target.name, f"{target.stat().st_size // 1024} kB")
    page.close()


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        share_picture(browser)
        if "--share" in sys.argv:
            return
        for slug, (selector, width, (left, top, shown)) in SHOTS.items():
            for theme in ("light", "dark"):
                page = browser.new_page(
                    viewport={"width": width, "height": 1000},
                    device_scale_factor=2,
                    bypass_csp=True,
                    color_scheme=theme,
                    reduced_motion="reduce",
                )
                page.set_default_timeout(25000)
                page.goto(f"{SITE}/projects/{slug}/")
                prepare(page, slug)
                box = page.locator(selector).first.bounding_box()
                wide = shown or box["width"] - 2 * left
                clip = {
                    "x": box["x"] + left,
                    "y": box["y"] + page.evaluate("scrollY") + top,
                    "width": wide,
                    "height": wide * SIZE[1] / SIZE[0],
                }
                shot = page.screenshot(full_page=True, clip=clip)
                target = OUTPUT / f"{slug}-{theme}.webp"
                Image.open(io.BytesIO(shot)).convert("RGB").resize(SIZE).save(target, quality=82)
                print(target.name, f"{target.stat().st_size // 1024} kB")
                page.close()
        browser.close()


if __name__ == "__main__":
    main()
