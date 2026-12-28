"""From VS Code, run this file with no arguments to view the standalone report."""

from pathlib import Path
import os
import subprocess
import sys
import webbrowser

if __name__ == "__main__":
    home = Path(__file__).resolve().parent
    os.chdir(home)
    if len(sys.argv) == 1 or sys.argv[1] == "open":
        target = home / "Dashboard.html"
        print("Open in a browser:", target)
        if not webbrowser.open(target.as_uri()):
            print("No default browser detected. Double-click Dashboard.html.")
    else:
        for lib in ("OMP", "MKL", "OPENBLAS", "NUMEXPR"):
            os.environ[lib + "_NUM_THREADS"] = "1"
        os.environ["PYTHONUTF8"] = "1"
        exe = (
            home / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        )
        if not exe.is_file() and sys.version_info[:2] != (3, 12):
            raise SystemExit(
                "Use 64-bit Python 3.12 to run setup_env.py first, or open Dashboard.html."
            )
        raise SystemExit(
            subprocess.call(
                [
                    str(exe) if exe.is_file() else sys.executable,
                    "-m",
                    "strata",
                    *sys.argv[1:],
                ]
            )
        )
