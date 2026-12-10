"""Run the real dashboard in Chromium. Optional screenshots use synthetic data."""

import argparse
import csv
import json
from pathlib import Path
import sys
from threading import Thread

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dashboard import create_server


def test_browser(browser, url, screenshots):
    page = browser.new_page(viewport={"width": 1280, "height": 1040}, accept_downloads=True)
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url)
    page.get_by_role("button", name="Run sample").click()
    expect(page.get_by_role("status")).to_contain_text("Sample report ready")
    expect(page.locator("#table tbody tr")).not_to_have_count(0)
    for label, extension in (("Export JSON", ".json"), ("Export CSV", ".csv")):
        with page.expect_download() as downloaded:
            page.get_by_role("button", name=label).click()
        download = downloaded.value
        assert download.suggested_filename.endswith(extension)
        path = download.path()
        if extension == ".json":
            with open(path, encoding="utf-8") as stream:
                assert json.load(stream)["schema_version"] >= 1
        else:
            with open(path, encoding="utf-8-sig", newline="") as stream:
                assert len(list(csv.reader(stream))) > 1
    if screenshots:
        page.screenshot(path=screenshots / "workspace.png", animations="disabled")
    page.get_by_role("searchbox", name="Filter results").fill("cannot-match-this-xyz")
    expect(page.get_by_text("No matching results", exact=True)).to_be_visible()
    page.locator("#files").set_input_files(ROOT / "examples/demo")
    page.get_by_role("button", name="Audit snapshot").click()
    expect(page.get_by_role("status")).to_have_text("Report ready.")
    with page.expect_download() as downloaded:
        page.get_by_role("button", name="Export JSON").click()
    baseline = downloaded.value.path()
    page.locator("#baseline").set_input_files({
        "name": "baseline.json", "mimeType": "application/json",
        "buffer": baseline.read_bytes(),
    })
    page.get_by_role("button", name="Audit snapshot").click()
    expect(page.get_by_role("status")).to_have_text("Report ready.")
    expect(page.locator("#metrics dl").filter(has_text="New findings").locator("dd")).to_have_text("0")
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.locator("body").evaluate("(body) => body.scrollWidth <= window.innerWidth")
    expect(page.get_by_role("button", name="Export CSV")).to_be_visible()
    if screenshots:
        page.screenshot(path=screenshots / "workspace-mobile.png", animations="disabled", full_page=True)
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--channel", choices=["chrome", "msedge"])
    parser.add_argument("--screenshots", type=Path)
    options = parser.parse_args()
    if options.screenshots:
        options.screenshots.mkdir(parents=True, exist_ok=True)
    with create_server(0) as server:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(channel=options.channel)
                test_browser(browser, f"http://127.0.0.1:{server.server_port}", options.screenshots)
                print(f"PASS {options.channel or 'chromium'} {browser.version}: uploads, sample, filters, exports and responsive layout")
                browser.close()
        finally:
            server.shutdown()
            thread.join()
