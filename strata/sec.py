"""Source acquisition for the locked first-public-filing snapshot."""

from pathlib import Path
import os
import json
import time
import hashlib
import urllib.request
from datetime import datetime, timezone
import xml.etree.ElementTree as ET

RAW = Path(".private/raw")
INDEX = "https://data.sec.gov/submissions/CIK0001064641.json"
BASE = "https://www.sec.gov/Archives/edgar/data/1064641/"


def hashfile(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def atomic(p, b):
    p = Path(p)
    p.parent.mkdir(exist_ok=True, parents=True)
    temp = p.with_suffix(p.suffix + ".part")
    temp.write_bytes(b if isinstance(b, bytes) else b.encode("utf8"))
    os.replace(temp, p)


def fetch(name, url):
    p = RAW / name
    if p.exists():
        return p
    for i in range(3):
        try:
            time.sleep(0.5 if i == 0 else 4 * i)
            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": os.getenv(
                        "SEC_USER_AGENT",
                        "Strata Research/3.0 (AI-assisted portfolio research, https://openai.com/contact/)",
                    )
                },
            )
            with urllib.request.urlopen(req, timeout=22) as response:
                b = response.read()
            if name.endswith(".xml"):
                ET.fromstring(b)
            else:
                json.loads(b)
            atomic(p, b)
            return p
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                raise
            if i == 2:
                raise
        except Exception:
            if i == 2:
                raise


def address(no):
    return BASE + no.replace("-", "") + "/primary_doc.xml"


def rows():
    s = json.loads(fetch("index.json", INDEX).read_bytes())["filings"]["recent"]
    for i, f in enumerate(s["form"]):
        if f == "NPORT-P" and "2019-09-30" <= s["reportDate"][i] <= "2026-09-30":
            yield {
                k: s[k][i]
                for k in (
                    "accessionNumber",
                    "reportDate",
                    "filingDate",
                    "acceptanceDateTime",
                )
            }


def collect():
    issues = []
    for i, row in enumerate(reversed(list(rows()))):
        no = row["accessionNumber"]
        try:
            fetch(no + ".xml", address(no))
        except urllib.error.HTTPError as ex:
            if ex.code in (403, 429):
                raise
            issues.append((no, str(ex)))
        except Exception as ex:
            issues.append((no, str(ex)))
        if i % 20 == 0:
            print(datetime.now(timezone.utc), i + 1, len(issues), "issues", flush=True)
    print("Done", i + 1, issues)


if __name__ == "__main__":
    collect()


def extract(p, row):
    root = ET.parse(p)

    def val(k):
        a = root.findtext(".//{*}" + k)
        if a is None:
            raise ValueError(k)
        return a.strip()

    funds = json.loads(Path("config/funds.json").read_text())
    ids = {q[0]: k for k, q in funds.items()}
    sid = val("seriesId")
    if sid not in ids:
        return None
    symbol = ids[sid]
    r = root.findall(".//{*}monthlyTotReturn")
    if (
        val("regCik").lstrip("0") != "1064641"
        or val("submissionType") != "NPORT-P"
        or val("isConfidential").lower() != "false"
        or len(r) != 1
        or val("repPdDate") != row["reportDate"]
        or val("classId") != funds[symbol][1]
        or r[0].get("classId") != funds[symbol][1]
        or val("genInfo/{*}seriesId") != sid
    ):
        raise ValueError("unverified instrument or date " + str(p))
    assets = float(val("netAssets"))
    flow = sum(
        float(a.get("sales")) - float(a.get("redemption"))
        for a in [root.find(".//{*}mon%dFlow" % i) for i in (1, 2, 3)]
    )
    # Fractional concentration of reported positive investment positions only.
    w = [
        max(0, float(i.text) / 100) for i in root.findall(".//{*}invstOrSec/{*}pctVal")
    ]
    if not w or assets <= 0:
        raise ValueError(str(p))
    return dict(
        symbol=symbol,
        series=sid,
        share_class=val("classId"),
        report=row["reportDate"],
        filed=row["filingDate"],
        accepted=row["acceptanceDateTime"],
        accession=row["accessionNumber"],
        sha256=hashfile(p),
        **{"r%d_pct" % i: r[0].get("rtn%d" % i) for i in (1, 2, 3)},
        flow_ratio=format(flow / assets, ".12g"),
        net_assets=val("netAssets"),
        hhi=format(sum(x * x for x in w) / sum(w) ** 2, ".12g"),
    )


def canonical(records):
    import io
    import csv

    if not records:
        raise ValueError("no original filings")
    lines = io.StringIO()
    out = csv.DictWriter(lines, fieldnames=records[0].keys(), lineterminator="\n")
    out.writeheader()
    out.writerows(sorted(records, key=lambda x: (x["report"], x["symbol"])))
    return lines.getvalue()


def official():
    facts = []
    for row in rows():
        p = RAW / (row["accessionNumber"] + ".xml")
        if not p.exists():
            raise FileNotFoundError(str(p))
        value = extract(p, row)
        if value:
            facts.append(value)
    return canonical(facts)


def recheck():
    """Verify each delivered record against its original official XML and SEC index."""
    import csv

    records = list(csv.DictReader(Path("data/filings.csv").read_text().splitlines()))
    wanted = {r["accession"] for r in records}
    items = []
    for row in rows():
        no = row["accessionNumber"]
        if no in wanted:
            p = fetch(no + ".xml", address(no))
            items.append(extract(p, row))
    if canonical(items).encode() != Path("data/filings.csv").read_bytes():
        raise ValueError(
            "source changed or absent from SEC index, investigate before use"
        )
    print(len(items), "SEC accession records and original XML hashes confirmed")
