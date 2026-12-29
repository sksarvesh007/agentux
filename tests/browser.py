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
    expect(page.locator(".install")).to_have_attribute(
        "data-copy", "python -m pip install -U agentux-kit"
    )
    expect(page.locator("#sc-bars")).to_contain_text("9/12 · 75%")
    expect(page.locator("#sc-lift")).to_contain_text("+75 pp")
    page.locator("#sc-arm").select_option("HTTPX")
    expect(page.locator("#sc-bars")).to_contain_text("12/12 · 100%")
    page.locator("#sc-agent").select_option("agy")
    expect(page.locator("#sc-bars")).to_contain_text("6/6 · 100%")
    page.locator("#sc-task").select_option("tags")
    expect(page.locator("#sc-run option")).to_have_count(1)
    page.locator("#sc-arm").select_option("__blocked")
    expect(page.locator("#sc-run")).to_be_disabled()
    page.locator("#sc-agent").select_option("codex")
    expect(page.locator("#sc-details .sc-attempt")).to_have_count(2)
    expect(page.locator("#sc-details")).to_contain_text("Simulated outage")
    page.locator("#sc-task").select_option("")
    expect(page.locator("#sc-counts")).to_contain_text("6/6")
    with page.expect_download() as trial_file:
        page.locator("#exportStudy").click()
    import csv

    with trial_file.value.path().open(newline="") as f:
        assert len(list(csv.reader(f))) == 49
    page.locator("#sc-arm").select_option("neutral")
    page.locator("#sc-agent").select_option("")
    page.locator("#sc-run").select_option(index=9)
    page.locator("#replayBug").click()
    expect(page.locator("#editedResult")).to_have_text("Missed the bug")
    page.locator('[data-edit="control"]').click()
    expect(page.locator("#editedResult")).to_have_text("Caught the bug")
    page.locator('[data-edit="weaker"]').click()
    page.locator("#bug").select_option(index=4)
    expect(page.locator("#editedResult")).to_have_text("Caught the bug")
    expect(page.locator("#change option")).to_have_count(12)
    expect(page.locator("#crossTable td").nth(1)).to_have_text("Assertion failed")
    page.locator('[data-trial="control"]').click()
    expect(page.locator("#crossTable td").nth(1)).to_have_text("Passed")
    page.locator('[data-trial="forward"]').click()
    expect(page.locator("#crossTable td").nth(2)).to_have_text("Assertion failed")
    page.locator('[data-trial="rollback"]').click()
    page.locator("#change").select_option(index=3)
    expect(page.locator("#crossStory")).to_contain_text("specification")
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
    expect(page.locator("#meta")).to_contain_text("OAuth quickstart")
    expect(page.locator("#trace .step")).to_have_count(6)
    expect(page.locator("#trace .cited").first).to_contain_text("loginGoogle")
    page.locator("#list button").nth(4).click()
    expect(page.locator("#detail")).to_contain_text("recovery")
    expect(page.locator('input[type="file"], #open')).to_have_count(0)
    page.get_by_role("button", name="Offline audit").click()
    expect(page.locator("#snippet")).to_contain_text("agentux-kit audit --fail-on")
    page.set_viewport_size({"width": 390, "height": 844})
    page.locator("#burger").click()
    page.locator("#menu a").nth(1).click()
    expect(page.locator("#burger")).to_have_attribute("aria-expanded", "false")
    assert not errors, errors
    reader = browser.new_page(java_script_enabled=False)
    for slug in ["requests-vs-httpx/", "sdk-documentation-guide/"]:
        assert reader.goto(sys.argv[1] + slug).ok
        expect(reader.locator("article h1")).to_be_visible()
        for width in [320, 390, 1280]:
            reader.set_viewport_size({"width": width, "height": 800})
            assert reader.evaluate("document.documentElement.scrollWidth<=innerWidth")
        if slug.startswith("requests"):
            expect(reader.locator("tbody tr").first.locator("td")).to_have_text(
                ["1/6", "2/6"]
            )
        else:
            expect(reader.locator("article")).to_contain_text("--repeats 3")
    browser.close()
