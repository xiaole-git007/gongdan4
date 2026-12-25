from playwright.sync_api import sync_playwright
from pathlib import Path

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    p = b.new_page(viewport={"width": 1440, "height": 990})
    p.set_default_timeout(6500)
    p.on("pageerror", lambda e: print(e))
    p.goto("http://127.0.0.1:8400/")
    p.locator("#auth button").click()
    p.wait_for_selector("#fill")
    p.wait_for_function(
        'document.querySelector("audio").duration>0 && Array.from(document.querySelectorAll("article img")).every(x=>x.naturalWidth)'
    )
    p.screenshot(path="docs/desktop.jpg", full_page=True, quality=90)
    p.locator("#fill").click()
    assert p.locator("#review").is_visible()
    p.locator("#review .close").click()
    with p.expect_download() as download:
        p.locator(".hero a").click()
    assert "质量检验报告" in Path(download.value.path()).read_text("utf8")
    p.locator("nav button").last.click()
    p.wait_for_selector("#systems h3")
    p.screenshot(path="docs/monitor.jpg")
    p.locator("nav button").first.click()
    p.locator(".new").click()
    p.locator("#demo").click()
    p.wait_for_function('document.querySelector("[name=audio]").files.length===1')
    p.locator("#job .close").click()
    p.set_viewport_size({"width": 390, "height": 844})
    assert p.evaluate("document.body.scrollWidth<=innerWidth")
    p.screenshot(path="docs/mobile.jpg", full_page=True)
    print(
        "PASS login, images, audio, review form, HTML, service status, sample input, mobile"
    )
    b.close()
