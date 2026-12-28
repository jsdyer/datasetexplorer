"""Exercise the built catalogue in Chromium with controlled live portal responses."""
from functools import partial
from datetime import datetime, timedelta, timezone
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


def removals(browser, base, width):
    page = browser.new_page(viewport={"width": width, "height": 800})
    errors = []
    page.on("pageerror",lambda error: errors.append(str(error)))
    page.route("**/assets/tool-metrics.js",lambda route: route.fulfill(body=""))
    uid = "f061b5e6-6b5d-d417-18b2-d40b8e8cb889"
    find = page.locator
    page.goto(base + "#q=" + uid + "&removed=1")
    expect(find("#include-removed")).to_be_checked()
    expect(find("#removed-results article")).to_have_count(3)
    expect(find("#count")).to_contain_text(uid, timeout=90000)
    expect(find("#removed-results article a").nth(1)).to_have_attribute(
        "href", "https://web.archive.org/web/*/https://open.canada.ca/data/en/dataset/" + uid)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    first = find("#removed-results h3 a").first.get_attribute("href")
    second = find("#removed-results h3 a").nth(1)
    assert first != second.get_attribute("href")
    expect(find("#removed-more")).to_have_attribute("href", base + "opendatagraveyard/#q=" + uid)
    second.click()
    expect(find("body")).to_have_attribute("data-tool-id", "opendatagraveyard")
    expect(find("#detail-body")).to_contain_text("2026-03-18 11:30:56")
    assert "11%3A30%3A56.616131" not in page.url
    page.goto(base + "opendatagraveyard/?saved=1#record=" + uid + "&date=2026-03-18+11%3A30%3A56.616131")
    page.reload()
    expect(find("#detail-body")).to_contain_text("2026-03-18 11:30:56.616131")
    assert "?saved=1#" in page.url
    page.keyboard.press("Escape")
    find("#query").fill(uid)
    find("#year").select_option("2025")
    expect(find("#results article")).to_have_count(1)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    find("#browse-current").click()
    expect(find("#query")).to_have_value(uid)
    expect(find("#removed")).to_be_hidden()
    find("#include-removed").check()
    expect(find("#removed-results article")).to_have_count(3)
    find("#removed-results button").first.click()
    expect(find("#query")).to_have_value("Manitoba Road Network")
    expect(find("#removed")).to_be_hidden()
    expect(find("#count")).to_contain_text("Manitoba Road Network", timeout=90000)
    find("#include-removed").check()
    find("#query").fill("impossible-query-49349585396741")
    expect(find("#removed-count")).to_have_text("No matching removals")
    find("#clear").click()
    expect(find("#removed")).to_be_hidden()
    assert "removed=" not in page.url
    assert not errors, errors
    page.close()


def singapore(browser, base, width):
    page = browser.new_page(viewport={"width":width, "height":900})
    errors = []
    page.on("pageerror",lambda exc: errors.append(str(exc)))
    page.route("**/assets/tool-metrics.js",lambda route: route.fulfill(body=""))
    now = datetime.now(timezone.utc).replace(microsecond=0)
    at = (now-timedelta(hours=1)).isoformat().replace("+00:00","Z")
    common = dict(agency="Agency",created=at,updated=at,format="CSV")
    records = [
        dict(common,id="d_"+"1"*32,title="Resale prices",collection="Housing",collectionId="189",
             start="2016-01-01T00:00:00+08:00", end="2017-03-01T00:00:00+08:00"),
        dict(common,id="d_"+"2"*32,title="Rainfall",collection="Weather observations and monthly rainfall records across Singapore",collectionId="2279",
             start="2020-12-01T00:00:00+08:00", end=None)]
    doc = dict(checkedAt=at,status="ok",lastSuccessAt=at,sample=dict(checkedAt=at,datasets=records))
    page.route("**/singapore.json",lambda route:route.fulfill(json=doc))
    page.goto(base+"singapore/#q=resale")
    find = page.locator
    expect(find("#sg-count")).to_have_text("1 of 2 datasets")
    expect(find(".sg-title")).to_have_attribute("href","https://data.gov.sg/datasets/"+records[0]['id']+"/view")
    find("#sg-clear").click()
    expect(find("#sg-results article")).to_have_count(2)
    find("#sg-year").select_option('2016')
    expect(find(".sg-id")).to_have_text(records[0]['id'])
    find("#sg-collection").select_option('2279')
    expect(find("#sg-empty")).to_be_visible()
    find("#sg-clear").click()
    find("#sg-query").fill(records[1]['id'])
    expect(find(".sg-id")).to_have_text(records[1]['id'])
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    # Match the live visitor test, including reset. The shared stylesheet
    # can fail independently while the metadata and local styles still load.
    find("#sg-clear").click()
    expect(find("#sg-count")).to_have_text("2 of 2 datasets")
    page.locator('link[href="../style.css"]').evaluate("link => link.disabled = true")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert find("#sg-collection").evaluate("s => s.offsetWidth <= s.parentElement.clientWidth")
    doc.update(status='rejected',checkedAt=now.isoformat().replace('+00:00','Z'))
    page.reload()
    expect(find('#sg-status.alert')).to_contain_text('rejected access')
    expect(find('#sg-status')).to_contain_text('Showing the copy')
    expect(find('.sg-title')).to_contain_text("Resale")
    doc.update(status='missing',lastSuccessAt=None,sample=None)
    page.reload()
    expect(find('#sg-status.alert')).to_contain_text('No previous copy')
    expect(find('#sg-search')).to_be_hidden()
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
                    removals(browser, f"http://127.0.0.1:{server.server_port}/", width)
                    singapore(browser, f"http://127.0.0.1:{server.server_port}/", width)
                    check(browser, f"http://127.0.0.1:{server.server_port}/", width)
                browser.close()
        finally:
            server.shutdown()
