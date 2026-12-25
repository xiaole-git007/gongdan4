from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge")
    p = b.new_page(viewport={"width": 1440, "height": 1000})
    p.set_default_timeout(35000)
    p.on("pageerror", lambda e: print(e, flush=True))
    p.goto("http://127.0.0.1:8400/")
    p.locator("#auth button").click()
    p.wait_for_selector("#fill")
    p.locator("nav button").nth(1).click()
    p.locator('[data-code="DEMO-CAST"]').click()
    p.locator("#demo").click()
    p.wait_for_function('document.querySelector("[name=hi]").value==="20.1"')
    p.screenshot(path="docs/input.jpg")
    p.locator("#submit .primary").click()
    p.wait_for_selector("#job", state="hidden")
    p.wait_for_selector("#fill")
    p.wait_for_function(
        'document.querySelector(".obs") && document.querySelector("audio").duration>0'
    )
    p.locator("#rail summary").first.click()
    p.screenshot(path="docs/citations.jpg", full_page=True)
    with p.expect_download() as dl:
        p.locator(".hero a").click()
    dl.value.save_as("docs/example.html")
    print(p.locator(".hero").inner_text())
    b.close()
