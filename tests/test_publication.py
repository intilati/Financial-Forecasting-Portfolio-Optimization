"""Keep the public documentation and standalone dashboard tied to the study."""

import json
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit

import pytest

from strata import __main__
from strata.book import COLUMNS, FUNDS
from strata.evidence import read, verify


def test_local_documentation_links():
    docs = [Path("README.md"), *Path("docs").glob("*.md")]
    for doc in docs:
        for target in re.findall(r"\]\(([^)]+)\)", doc.read_text(encoding="utf8")):
            url = urlsplit(target)
            if not url.scheme and url.path:
                assert (doc.parent / unquote(url.path)).exists(), (doc, target)


def test_dashboard_embeds_published_studies():
    html = Path("Dashboard.html").read_text(encoding="utf8")
    marker = '<script type="application/json" id="study">'
    assert html.count(marker) == 1
    bundle = json.loads(html.split(marker, 1)[1].split("</script>", 1)[0])
    assert bundle["studies"] == verify()
    assert bundle["audit"] == read("results/audit.json")
    assert bundle["columns"] == COLUMNS
    assert bundle["funds"] == FUNDS
    assert bundle["csv"] == Path("results/performance.csv").read_text(encoding="utf8")
    assert Path("web/app.js").read_text(encoding="utf8") in html


def test_sources_requires_contact_before_network_access(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["strata", "sources"])
    monkeypatch.delenv("SEC_USER_AGENT", raising=False)
    monkeypatch.setattr("strata.sec.recheck", lambda: pytest.fail("unexpected request"))
    with pytest.raises(SystemExit, match="SEC_USER_AGENT"):
        __main__.main()
