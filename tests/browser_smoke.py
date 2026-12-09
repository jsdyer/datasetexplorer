"""Exercise the built catalogue in Chromium with controlled live portal responses."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import sync_playwright, expect


def check(browser, base, width):
    page = browser.new_page(viewport={"width": width, "height": 800})
    errors, requests, pending = [], [], []
    page.on("pageerror", lambda error: errors.append(str(error)))

    def portal(route):
        params = parse_qs(urlsplit(route.request.url).query)
        requests.append(params)
        if params["q"] == ["offline"]:
            return route.abort()
        if params["q"] == ["slow"]:
            pending.append(route)
            return
        route.fulfill(headers={"Access-Control-Allow-Origin": "*"}, json={
            "success": True, "result": {"count": 11, "results": [
                {"title": "Live " + params["start"][0], "id": "example", "resources": []}
            ]}})

    page.route("https://open.canada.ca/**", portal)
    page.goto(base + "#q=groundwater")
    page.route("**/api/datasetexplorer/us",lambda r:r.fulfill(headers={"Access-Control-Allow-Origin":"*","Access-Control-Allow-Headers":"Content-Type"},json={"rows":[{"title":"Source match","url":"https://catalog.data.gov/record","info":"Source date"}]}))
    page.click("#other-collection summary")
    page.locator("#other-collection [data-example]").first.click()
    page.wait_for_selector("#other-collection li a")
    assert page.inner_text("#other-collection li a")=="Source match"
    page.fill("#other-query","changed")
    assert page.locator("#other-collection li").count()==0
    page.click("#other-collection summary")
    find = page.locator
    expect(find('input[type=search]')).to_have_count(1)
    expect(find("#count")).to_contain_text("groundwater", timeout=90000)
    find("#results h3 button").first.click()
    expect(find("#detail-body ul")).to_be_visible(timeout=20000)
    assert "record=" in page.url
    page.keyboard.press("Escape")
    for term in ["railway", "tide", "inondation", "groundwater"]:
        find(f'[data-q="{term}"]').click()
        expect(find("#count")).to_contain_text(term)
        expect(find("#results h3 button").first).to_be_visible()
    find("#refine summary").click()
    find("#sort").select_option("title")
    assert not requests
    find("#check-live").click()
    expect(find("#live-results")).to_contain_text("Live 0")
    expect(find("#daily")).to_be_hidden()
    assert requests[0] == {"q": ["groundwater"], "rows": ["10"], "start": ["0"]}
    find("#live-next").click()
    expect(find("#live-results")).to_contain_text("Live 10")
    find("#back").click()
    expect(find("#sort")).to_have_value("title")
    find("#query").fill("offline")
    find("#check-live").click()
    expect(find("#live-status")).to_contain_text("could not be reached")
    assert "search_text=offline" in find("#portal-link").get_attribute("href")
    find("#query").fill("slow")
    with page.expect_request("**/package_search?*"):
        find("#check-live").click()
    find("#query").fill("railway")
    pending.pop().abort()
    expect(find("#live")).to_be_hidden()
    expect(find("#count")).to_contain_text("railway")
    find("#clear").click()
    expect(find("#check-live")).to_be_disabled()
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1] / "dist"
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(root))) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM"))
                for width in [1280, 320]:
                    check(browser, f"http://127.0.0.1:{server.server_port}/", width)
                browser.close()
        finally:
            server.shutdown()
