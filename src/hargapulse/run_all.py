"""Run every step in order.

    python -m hargapulse.run_all            every complete month
    python -m hargapulse.run_all --small    a quick test on the last 6 complete months

The small run stops after the basket, because the later steps need years of data.
"""

import argparse
import importlib
import os
import time

STEPS = ["download", "clean", "weekly", "basket", "quarters", "trends", "festivals", "forecast", "export",
         "report", "documents"]  # fmt: skip
SMALL_STEPS = STEPS[:4]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)  # fmt: skip
    parser.add_argument("--small", action="store_true", help="only the last 6 complete months")
    small = parser.parse_args().small
    if small:
        os.environ["HARGAPULSE_SMALL"] = "1"  # read by config.py, which is imported below
    for step in SMALL_STEPS if small else STEPS:
        start = time.perf_counter()
        importlib.import_module(f"hargapulse.{step}").main()
        print(f"{step:<10} done in {time.perf_counter() - start:.0f} s", flush=True)


if __name__ == "__main__":
    main()
