import asyncio, os, sys
from playwright.async_api import async_playwright

URL = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765/index.html"
SHOTS = "/workspace/neon-tower/shots"
os.makedirs(SHOTS, exist_ok=True)
UA_M = ("Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 "
        "(KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1")

async def main():
    errors = []
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2,
                                  is_mobile=True, has_touch=True, locale="ko-KR",
                                  timezone_id="Asia/Seoul", user_agent=UA_M)
        pg = await ctx.new_page()
        pg.on("console", lambda m: errors.append("console." + m.type + ": " + m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errors.append("pageerror: " + str(e)))
        pg.on("requestfailed", lambda r: errors.append("requestfailed: " + r.url))
        await pg.goto(URL, wait_until="networkidle")
        await pg.wait_for_timeout(600)
        print("build:", await pg.evaluate("window.__nt && window.__nt.build"))
        print("state:", await pg.evaluate("window.__nt && window.__nt.state()"))
        await pg.screenshot(path=SHOTS + "/smoke-title.png")
        # start game
        await pg.locator("#btnStart").tap()
        await pg.wait_for_timeout(400)
        print("after start:", await pg.evaluate("window.__nt.state()"))
        await pg.screenshot(path=SHOTS + "/smoke-start.png")
        # place pulse
        await pg.locator('.tower-card[data-type="pulse"]').tap()
        tile = await pg.evaluate("window.__nt.validTile(0)")
        print("tile0:", tile)
        await pg.touchscreen.tap(tile["x"], tile["y"])
        await pg.wait_for_timeout(300)
        print("after place:", await pg.evaluate("window.__nt.state()"))
        await pg.screenshot(path=SHOTS + "/smoke-placed.png")
        print("errors:", errors)
        await b.close()

asyncio.run(main())
