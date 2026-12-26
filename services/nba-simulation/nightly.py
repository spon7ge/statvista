"""Refresh simulation stats and play-by-play once a night after games finish.

    python nightly.py           # loop, default 03:00 America/Los_Angeles
    python nightly.py --once    # one refresh, then exit
"""

from __future__ import annotations

import argparse
import os
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from refresh_data import refresh

PACIFIC = ZoneInfo(os.environ.get("SIMULATION_DATA_TZ", "America/Los_Angeles"))
RUN_AT = os.environ.get("SIMULATION_DATA_RUN_AT", "03:00")


def _next_run(now: datetime) -> datetime:
    hour, minute = (int(part) for part in RUN_AT.split(":"))
    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    if args.once:
        refresh()
        return 0
    while True:
        now = datetime.now(PACIFIC)
        wait = (_next_run(now) - now).total_seconds()
        print(f"next simulation data refresh in {int(wait)}s", flush=True)
        time.sleep(max(wait, 1))
        try:
            last = refresh()
            print(f"simulation data through {last}", flush=True)
        except Exception as exc:
            print(f"nightly refresh failed, kept last good data: {exc}", flush=True)


if __name__ == "__main__":
    raise SystemExit(main())
