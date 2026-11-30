"""Start the Compass server with its output in data\\server.log.

Used by the "Compass - Server" task from setup_server.ps1. A scheduled task has no console, so
under pythonw.exe anything Python or uvicorn prints (including the reason it stopped) would be
lost; here it all goes to data\\server.log (trimmed when it gets large).

    .venv\\Scripts\\pythonw.exe scripts\\run_server.py --port 8765
"""

from __future__ import annotations

import argparse
import os
import sys
import traceback
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "data" / "server.log"
MAX_LOG = 2_000_000


def open_log():
    LOG.parent.mkdir(parents=True, exist_ok=True)
    if LOG.exists() and LOG.stat().st_size > MAX_LOG:
        LOG.replace(LOG.with_suffix(".log.old"))
    return open(LOG, "a", encoding="utf-8", buffering=1)


def main() -> int:
    parser = argparse.ArgumentParser(description="Run Compass (output goes to data/server.log).")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()

    log = open_log()
    sys.stdout = sys.stderr = log  # pythonw has no console: give Python somewhere to write
    print(f"\n=== {datetime.now().isoformat(timespec='seconds')} starting Compass on {args.host}:{args.port} "
          f"(python {sys.version.split()[0]}, {sys.executable}, user {os.getenv('USERNAME', '?')})")
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    try:
        import uvicorn

        uvicorn.run("app:app", host=args.host, port=args.port, log_level="warning", use_colors=False)
    except BaseException as error:  # noqa: BLE001 - record why it stopped, whatever it was
        if isinstance(error, KeyboardInterrupt):
            return 0
        traceback.print_exc()
        print(f"=== {datetime.now().isoformat(timespec='seconds')} Compass stopped with an error.")
        return 1
    print(f"=== {datetime.now().isoformat(timespec='seconds')} Compass stopped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
