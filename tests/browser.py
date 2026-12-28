"""Run against a local docs server or deployed Pages URL."""

import sys

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome")
    page = browser.new_page(reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(sys.argv[1])
    expect(page.locator(".hero img")).to_have_count(1)
    expect(page.locator(".hero img")).to_have_attribute("src", "corvus.jpg")
    expect(page.locator(".install")).to_contain_text("pip install agentux-kit")
    assert page.evaluate(
        "Array.from(document.querySelectorAll('.hero img')).every(i=>i.naturalWidth>0)"
    )
    expect(page.locator("#total")).to_contain_text("70 / 72")
    expect(page.locator("#case")).to_contain_text("Miss")
    expect(page.locator(".policyRow")).to_have_count(4)
    expect(page.locator(".policyRow").last).to_contain_text(
        "6 caught · 0 missed · 0 extra"
    )
    page.locator("#threshold").press("End")
    expect(page.locator(".policyRow").last).to_contain_text("0 caught · 6 missed")
    page.locator("#resetThreshold").click()
    expect(page.locator("#cutoff")).to_contain_text("70%")
    expect(page.locator("#sqlRows p")).to_have_count(6)
    expect(page.locator("#issueMap i")).to_have_count(500)
    page.locator("#category").select_option("different")
    expect(page.locator("#issueMap i")).to_have_count(65)
    page.locator("#next").click()
    expect(page.locator("#pageNumber")).to_contain_text("Page 2")
    with page.expect_download() as download:
        page.locator("#downloadPairs").click()
    assert len(download.value.path().read_text().splitlines()) == 66
    page.locator("#category").select_option("all")
    for width in [320, 390, 768, 1024, 1440]:
        page.set_viewport_size({"width": width, "height": 820})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth"), width
        page.locator("#filters button").last.click()
        expect(page.locator("#total")).to_contain_text("24 correct")
        page.locator("#scenario").select_option(index=1)
        page.locator("#case button").click()
        expect(page.locator("#meta")).to_contain_text("httpx")
        page.locator("#filters button").first.click()
    page.locator("#recipes button").nth(1).click()
    expect(page.locator("#snippet")).to_contain_text("discover()")
    page.locator("#reset").click()
    expect(page.locator("#meta")).to_contain_text("oauth.json")
    expect(page.locator("#trace .step")).to_have_count(6)
    expect(page.locator("#trace .cited").first).to_contain_text("loginGoogle")
    page.locator("#list button").nth(4).click()
    expect(page.locator("#detail")).to_contain_text("recovery")
    page.locator("#file").set_input_files("docs/oauth.report.json")
    expect(page.locator("#meta")).to_contain_text("oauth.report")
    page.locator("#file").set_input_files(
        {"name": "bad.json", "mimeType": "application/json", "buffer": b"{}"}
    )
    expect(page.locator("#meta")).to_contain_text("Unable")
    expect(page.locator("#list button")).to_have_count(0)
    page.set_viewport_size({"width": 390, "height": 844})
    page.locator("#burger").click()
    page.locator("#menu a").nth(1).click()
    expect(page.locator("#burger")).to_have_attribute("aria-expanded", "false")
    assert not errors, errors
    browser.close()
