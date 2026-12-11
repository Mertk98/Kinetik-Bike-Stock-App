import pytest
from playwright.sync_api import sync_playwright

from kinetik_stock.browser import launch_chromium
from kinetik_stock.config import BrandConfig
from kinetik_stock.scrapers import base, transition_bikes

LOGIN_HTML = """<html><head><title>Dealer Login</title></head><body>
<p class="err">Invalid username or password.</p>
<form name="frmLogin"><input name="Username"><input name="Password" type="password">
<button type="submit">Log in</button></form></body></html>"""


def test_failed_login_explains_what_the_browser_saw(monkeypatch, tmp_path):
    monkeypatch.setattr(transition_bikes, "LOGGED_IN_CHECK_TIMEOUT_MS", 500)
    monkeypatch.setattr(base, "DEBUG_DIR", tmp_path)
    monkeypatch.setenv("TB_USER", "u")
    monkeypatch.setenv("TB_PASS", "p")
    brand = BrandConfig(
        key="transition_bikes", name="Transition Bikes",
        portal_url="https://b2b.transitionbikes.com/Account",
        scraper="x", username_env="TB_USER", password_env="TB_PASS",
    )
    with sync_playwright() as p:
        browser = launch_chromium(p, headless=True)
        try:
            scraper = transition_bikes.TransitionBikesScraper(brand, browser)
            # Serve the page without touching the network.
            scraper.page.route("**/*", lambda r: r.fulfill(status=200, content_type="text/html", body=LOGIN_HTML))
            with pytest.raises(RuntimeError) as exc:
                scraper.login()
        finally:
            browser.close()
    msg = str(exc.value)
    assert "login form is still showing" in msg
    assert "Invalid username or password" in msg and "Dealer Login" in msg
    assert (tmp_path / "transition_bikes_login_failed.png").exists()


def _stock_scraper(browser, html):
    brand = BrandConfig(
        key="transition_bikes", name="Transition Bikes", portal_url="https://b2b.transitionbikes.com/Account",
        scraper="x", username_env="TB_USER", password_env="TB_PASS",
    )
    scraper = transition_bikes.TransitionBikesScraper(brand, browser)
    scraper.page.route("**/*", lambda r: r.fulfill(status=200, content_type="text/html", body=html))
    return scraper


def _dashboard(rows):
    """Dashboard whose Stock List link exposes `rows` as atStockRows, like the real portal."""
    import json
    return (
        "<html><body><a class='AccountNavItem' reflocation='StockList' href='#'>Stock List</a>"
        "<div id='CustAddressAreaStockList'></div><script>"
        "document.querySelector('a').addEventListener('click',e=>{e.preventDefault();"
        "window.atStockRows=%s;});</script></body></html>" % json.dumps(rows)
    )


def test_stock_page_layout_change_is_reported(monkeypatch, tmp_path):
    monkeypatch.setattr(base, "DEBUG_DIR", tmp_path)
    with sync_playwright() as p:
        browser = launch_chromium(p, headless=True)
        try:
            scraper = _stock_scraper(browser, "<html><body><div>Stock list moved to a new widget</div></body></html>")
            with pytest.raises(RuntimeError, match="layout may have changed"):
                scraper.fetch_stock()
        finally:
            browser.close()
    assert (tmp_path / "transition_bikes_stock_empty.html").exists()


def _row(**kw):
    base_row = {"cat": "Complete Bikes", "vendor": "TBC", "name": "Complete: Bandit Hardtail (One Size, Dune)",
                "part": "TR.010.25885", "retail": "1899", "s1": "In Stock", "s1k": "in"}
    base_row.update(kw)
    return base_row


def test_renamed_bike_category_is_reported(monkeypatch, tmp_path):
    monkeypatch.setattr(base, "DEBUG_DIR", tmp_path)
    with sync_playwright() as p:
        browser = launch_chromium(p, headless=True)
        try:
            scraper = _stock_scraper(browser, _dashboard([_row(cat="Bikes")]))
            with pytest.raises(RuntimeError, match="categories seen: \\['bikes'\\]"):
                scraper.fetch_stock()
        finally:
            browser.close()


def test_stock_rows_are_read_from_portal_data(monkeypatch, tmp_path):
    monkeypatch.setattr(base, "DEBUG_DIR", tmp_path)
    rows = [
        _row(),
        _row(name="Complete: TR11 Alloy GX (Large, Nightshade)", part="TR.1", retail="8999.00",
             s1="Low Stock (3)", s1k="low"),
        _row(name="Complete: Ripcord (One Size, Raw Alloy)", part="R1", s1="Out Of Stock", s1k="out"),
        _row(cat="Accessories", name="Bell", part="B1"),
    ]
    with sync_playwright() as p:
        browser = launch_chromium(p, headless=True)
        try:
            scraper = _stock_scraper(browser, _dashboard(rows))
            items = scraper.fetch_stock()
        finally:
            browser.close()
    assert [i.sku for i in items] == ["TR.010.25885", "TR.1", "R1"]
    assert items[0].status.name == "IN_STOCK" and items[0].regular_retail_price == 1899.0
    assert items[1].status.name == "LOW_STOCK" and items[1].size == "Large" and items[1].color == "Nightshade"
    assert items[2].status.name == "OUT_OF_STOCK"
