"""Starts the browser, takes screenshots of failures and writes the HTML report."""
import html
import os
import time
import urllib.request
from pathlib import Path

import pytest
from selenium import webdriver

STORE_URL = os.environ.get("STORE_URL", "http://frontend:5000")
SELENIUM_URL = os.environ.get("SELENIUM_URL", "http://selenium:4444")
REPORT_DIR = Path(os.environ.get("REPORT_DIR", "/reports"))
results = []


@pytest.fixture(scope="session")
def store_url():
    return STORE_URL


@pytest.fixture(scope="session")
def selenium_ready():
    """Wait until the browser container accepts connections."""
    for _ in range(60):
        try:
            with urllib.request.urlopen(f"{SELENIUM_URL}/status", timeout=3) as reply:
                if b'"ready":true' in reply.read().replace(b" ", b""):
                    return
        except OSError:
            pass
        time.sleep(1)
    pytest.fail("The Selenium browser did not start")


@pytest.fixture
def browser(selenium_ready):
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--window-size=1280,900")
    driver = webdriver.Remote(command_executor=SELENIUM_URL, options=options)
    driver.set_page_load_timeout(30)
    yield driver
    driver.quit()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    report = (yield).get_result()
    if report.when != "call" and not report.failed:
        return
    screenshot = ""
    driver = getattr(item, "funcargs", {}).get("browser")
    if report.failed and report.when == "call" and driver:
        screenshot = f"{item.name}.png"
        try:
            driver.save_screenshot(str(REPORT_DIR / screenshot))
        except Exception:
            screenshot = ""
    results.append((item.name, report.outcome, report.duration,
                    report.longreprtext if report.failed else "", screenshot))


def pytest_sessionfinish():
    # Plain HTML with a separate CSS file: Jenkins blocks scripts and inline styles.
    rows = ""
    for name, outcome, seconds, error, screenshot in results:
        details = f"<pre>{html.escape(error)}</pre>" if error else ""
        if screenshot:
            details += f'<a href="{screenshot}"><img src="{screenshot}" alt="Screenshot"></a>'
        rows += (f'<tr class="{outcome}"><td>{name}</td><td>{outcome.upper()}</td>'
                 f"<td>{seconds:.1f}s</td><td>{details}</td></tr>\n")
    passed = sum(r[1] == "passed" for r in results)
    (REPORT_DIR / "index.html").write_text(
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<title>Functional tests</title><link rel="stylesheet" href="style.css"></head><body>'
        f"<h1>Selenium functional tests</h1><p>{passed} of {len(results)} passed</p>"
        "<table><tr><th>Test</th><th>Result</th><th>Time</th><th>Details</th></tr>"
        f"{rows}</table></body></html>")
    (REPORT_DIR / "style.css").write_text(
        "body{font-family:sans-serif;margin:24px}table{border-collapse:collapse;width:100%}"
        "th,td{border:1px solid #ccc;padding:8px;text-align:left;vertical-align:top}"
        ".passed{background:#e2f4e6}.failed{background:#fbe5e3}"
        "pre{white-space:pre-wrap;font-size:12px}img{max-width:600px}")
