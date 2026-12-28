"""Set up dependencies in the project directory. No administrator access is needed."""

from pathlib import Path
import os
import sys
import shutil
import subprocess
import venv
import platform

os.chdir(Path(__file__).resolve().parent)
if (
    sys.version_info[:2] != (3, 12)
    or platform.machine().lower() not in ("amd64", "x86_64")
    or sys.platform not in ("win32", "linux")
):
    raise SystemExit(
        "Training uses 64-bit Python 3.12 on Windows or Linux x64. Dashboard.html needs no setup."
    )
if Path(".venv").exists() and not Path(".venv/pyvenv.cfg").exists():
    raise SystemExit("Use an empty project .venv location.")
exe = Path(".venv") / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
if shutil.which("uv"):
    if not exe.exists():
        subprocess.run(["uv", "venv", ".venv", "--python", sys.executable], check=True)
    cmd = [
        "uv",
        "pip",
        "install",
        "--system-certs",
        "--python",
        str(exe),
        "--index-strategy",
        "unsafe-best-match",
    ]
else:
    if not exe.exists():
        venv.create(".venv", with_pip=True)
    cmd = [str(exe), "-m", "pip", "install"]
subprocess.run(
    cmd
    + [
        "--extra-index-url",
        "https://download.pytorch.org/whl/cpu",
        "-r",
        "requirements.lock",
    ],
    check=True,
)
subprocess.run(
    [
        str(exe),
        "-c",
        "import sys,torch,catboost,lightgbm,xgboost,clarabel; assert sys.version_info[:2]==(3,12); print('Ready. Run python lab.py check')",
    ],
    check=True,
)
