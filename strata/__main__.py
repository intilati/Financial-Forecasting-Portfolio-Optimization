import argparse
import os
import sys
import subprocess
from pathlib import Path


def main():
    p = argparse.ArgumentParser(description="Strata V3 | SEC filing study")
    c = p.add_subparsers(dest="command", required=True)
    for k, v in dict(
        check="lint, verify evidence and run tests",
        train="retrain on the offline snapshot and compare to published outcomes",
        audit="retrain each month on physically truncated records",
        sources="optional online verification of 319 SEC filings",
        report="rebuild HTML and PDF from published results",
        dashboard="show only the dashboard on localhost",
        predict="use a saved model on a historical decision",
        verify="verify all study digests",
        full="check, retrain, audit and rebuild",
    ).items():
        t = c.add_parser(k, help=v)
        if k == "predict":
            t.add_argument("month", nargs="?", default="2026-09")
        if k == "dashboard":
            t.add_argument("--port", default=8513, type=int)
        if k in ("train", "full"):
            t.add_argument(
                "--fresh", action="store_true", help="ignore all prior fitted outputs"
            )
    a = p.parse_args()
    cmd = a.command
    if cmd == "dashboard":
        from .viewer import serve

        return serve(a.port)
    try:
        from .evidence import verify, compare, predict
    except ImportError as error:
        raise SystemExit(f"{error}. Run setup_env.py from Python 3.12 first.") from None
    results = verify()
    print("Verified locked inputs, study code and saved evidence.", flush=True)
    if cmd == "predict":
        predict(a.month)
    if cmd == "sources":
        if not os.environ.get("SEC_USER_AGENT", "").strip():
            raise SystemExit(
                "Set SEC_USER_AGENT with your name or organization and contact email "
                "before requesting EDGAR files. See docs/data.md."
            )
        from .sec import recheck

        recheck()
    if cmd in ("check", "full"):
        for task in [
            ["ruff", "check", "strata", "lab.py", "tests", "setup_env.py"],
            ["pytest", "-q"],
        ]:
            status = subprocess.call([sys.executable, "-m", *task])
            if status:
                raise SystemExit(status)
    if cmd in ("train", "full"):
        from .study import run, guard
        import time

        root = (
            Path("runs")
            if not a.fresh
            else Path("runs") / ("fresh-" + str(time.time_ns()))
        )
        for phase in ["development", "evaluation"]:
            compare(run(phase, root), results[phase])
        print("Local outputs:", root / guard())
    if cmd in ("audit", "full"):
        from .audit import audit

        audit()
    if cmd in ("report", "full"):
        from .viewer import render
        from .report import report

        render()
        report()
        print("Generated Dashboard.html and docs/Comparison.pdf")


if __name__ == "__main__":
    main()
