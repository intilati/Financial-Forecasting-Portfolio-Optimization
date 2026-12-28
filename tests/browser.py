"""Optional Playwright smoke tests. Needs Chromium and Playwright outside model dependencies."""

import re
import sys
import shutil
from pathlib import Path
from playwright.sync_api import sync_playwright


def test_dashboard(url=None):
    with sync_playwright() as w:
        b = w.chromium.launch(executable_path=shutil.which("chromium"))
        page = b.new_page(viewport={"width": 1440, "height": 985})
        page.set_default_timeout(7000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        source = Path("Dashboard.html").read_text(encoding="utf-8")
        if url:
            page.goto(url)
        else:
            page.context.set_offline(True)
            page.set_content(source)
        assert "46.05%" in page.inner_text("#root"), page.inner_text("#root")[:120]
        assert page.locator("#lines .js-line").count() == 5
        if "--shots" in sys.argv:
            page.screenshot(path="docs/dashboard.png")
        for item in ["download", "image"]:
            with page.expect_download() as download:
                page.click("#" + item)
            content = download.value.path().read_bytes()
            if item == "download":
                assert content == Path("results/performance.csv").read_bytes()
            else:
                assert content.startswith(b"\x89PNG")
        page.click("#draw")
        assert page.evaluate(
            "document.getElementById('lines').data[0].y.every(v=>v<=0)"
        )
        page.click("#wealth")
        page.check('input[value="off"]')
        assert page.locator("#lines .js-line").count() == 6
        for section in ["evaluation", "development"]:
            page.locator("nav button").first.click()
            page.click("[data-p=" + section + "]")
            assert page.locator(".value").first.inner_text() == (
                "46.05%" if section == "evaluation" else "13.64%"
            )
            for j, name in enumerate(
                [
                    "Portfolio comparison",
                    "Inside one decision",
                    "Publication audit",
                    "Costs and uncertainty",
                ]
            ):
                page.locator("nav button").nth(j).click()
                assert page.inner_text("h1") == name
                if j in [1, 2]:
                    if "--shots" in sys.argv and section == "evaluation" and j == 1:
                        page.screenshot(path="docs/replay.png", full_page=True)
                    if j == 1:
                        page.locator("#ticker").select_option("XLK")
                        assert page.locator("#drivers tbody tr").count() == 5
                        assert (
                            page.locator(
                                "a[href^='https://www.sec.gov/Archives/']"
                            ).count()
                            == 11
                        )
                    page.click("#next")
                    assert page.input_value("#choice") == "1"
                    page.click("#back")
                if j == 3:
                    page.click('[data-fee="25"]')
                    assert page.evaluate(
                        "document.getElementById('costPlot').data[0].x.length===5"
                    )
                page.set_viewport_size({"width": 390, "height": 844})
                page.wait_for_timeout(260)
                assert page.evaluate(
                    "document.documentElement.scrollWidth<=innerWidth+1"
                ), name
                page.set_viewport_size({"width": 1440, "height": 985})
            print(section, "4 tabs, 390px width and interactions passed", flush=True)
        if not url:
            for payload in ["{}", "invalid"]:
                alt = b.new_page()
                alt.set_content(
                    re.sub(
                        '(<script type="application/json" id="study">).*?(</script>)',
                        lambda m: m[1] + payload + m[2],
                        source,
                        flags=re.S,
                    )
                )
                assert "Study unavailable" in alt.inner_text("#root")
                alt.close()
        assert not errors, errors
        print("CSV / PNG downloads and browser error checks passed")
        b.close()


if __name__ == "__main__":
    test_dashboard(next((a for a in sys.argv if a.startswith("http")), None))
