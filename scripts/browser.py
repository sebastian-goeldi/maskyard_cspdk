"""Exercise the live viewer with Playwright and a local self-signed cert."""

import os
import secrets

from playwright.sync_api import sync_playwright

with sync_playwright() as playwright:
    browser = playwright.chromium.launch()
    page = browser.new_page(ignore_https_errors=True)
    page.on("pageerror", lambda e: print(e))
    page.goto("https://localhost:8443/build")
    assert page.locator("#pcell-build-select option").count() == 79
    page.locator("#pcell-search").fill("bend_s")
    page.locator("#pcell-build-select").select_option("bend_s")
    page.locator('fieldset:visible > div > input[name="size"]:visible').fill(
        f"[{28 + secrets.randbelow(100000) / 1000}, 2.25]"
    )
    page.get_by_role("button", name="Build", exact=True).click()
    page.wait_for_url("**/cells/*", timeout=45000)
    print(page.url)
    assert page.get_by_role("link", name="OASIS").count() == 1
    assert page.get_by_role("link", name="Ray dashboard").count() == 1
    assert page.request.get(page.url + "/layout").ok
    assert page.request.get(page.url + "/download/gds").ok
    assert page.request.get(page.url + "/download/oas").ok
    page.get_by_role("link", name="Build history").click()
    row = page.locator("tbody tr").filter(has_text="bend_s").first
    row.locator("summary").click()
    assert "2.25" in row.inner_text()
    link = row.get_by_role("link", name="Job and logs")
    href = link.get_attribute("href")
    assert "/#/jobs/" in href
    if os.getenv("RAY_AUTH_TOKEN") and href.startswith("http://localhost:8265/#/jobs/"):
        with page.expect_popup() as popup:
            link.click()
        other = popup.value
        password = other.locator("input[type=password]")
        password.wait_for(timeout=10000)
        assert other.url.startswith("http://localhost:8265/")
        password.fill(os.environ["RAY_AUTH_TOKEN"])
        password.press("Enter")
        other.get_by_text("Task Table", exact=True).first.click(timeout=15000)
        other.get_by_text("maskyard_cspdk.bend_s", exact=True).first.wait_for(timeout=10000)
    browser.close()
