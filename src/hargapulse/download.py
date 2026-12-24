"""Step 1. Download the official monthly files. Files we already have are skipped.

    python -m hargapulse.download            every complete month
    python -m hargapulse.download --small    the last 6 complete months
"""

import argparse
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import requests

from hargapulse.config import BASE_URL, LOOKUPS, RAW, SMALL_RUN_FIRST_MONTH, months

TRIES = 4


def is_complete(path: Path) -> bool:
    """A real parquet file starts and ends with the letters PAR1. A cut-off one does not."""
    if not path.exists() or path.stat().st_size < 12:
        return False
    with path.open("rb") as file:
        start = file.read(4)
        file.seek(-4, 2)
        return start == b"PAR1" and file.read(4) == b"PAR1"


def download(name: str, folder: Path = RAW, wait: float = 2) -> str:
    """Download one file. Returns 'skipped', 'downloaded', or 'failed: reason'."""
    target = folder / f"{name}.parquet"
    if is_complete(target):
        return "skipped"
    folder.mkdir(parents=True, exist_ok=True)
    partial = target.with_suffix(".part")  # only renamed once it is complete
    reason = ""
    for attempt in range(TRIES):
        if attempt:
            time.sleep(wait * 2**attempt)  # wait longer after each failure
        try:
            with requests.get(f"{BASE_URL}/{name}.parquet", stream=True, timeout=60) as reply:
                if reply.status_code == 404:
                    return "failed: this file does not exist"
                reply.raise_for_status()
                with partial.open("wb") as file:
                    for chunk in reply.iter_content(1 << 20):
                        file.write(chunk)
            if is_complete(partial):
                partial.replace(target)
                return "downloaded"
            reason = "the file was cut off"
        except requests.RequestException as error:
            reason = type(error).__name__
    partial.unlink(missing_ok=True)
    return f"failed: {reason}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--small", action="store_true", help="only the last 6 complete months")
    small = parser.parse_args().small
    wanted = months(SMALL_RUN_FIRST_MONTH) if small else months()
    names = LOOKUPS + [f"pricecatcher_{month}" for month in wanted]
    with ThreadPoolExecutor(4) as pool:  # four at a time, to be polite to the server
        results = dict(zip(names, pool.map(download, names)))
    failed = {name: result for name, result in results.items() if result.startswith("failed")}
    print(f"{len(names) - len(failed)} of {len(names)} files ready")
    if failed:
        raise SystemExit(f"Could not download: {failed}. Run this again to retry only these.")


if __name__ == "__main__":
    main()
