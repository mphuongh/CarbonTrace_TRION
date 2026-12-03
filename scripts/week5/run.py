"""Execute a local Week 5 scenario group into a new, immutable run directory."""

import argparse
import importlib
import re
import sys

from common import Run

STAGES = {
    "h3": ("indexing", "reorg", "restart_and_gap"),
    "h4": ("gas", "run_gas"),
    "h1": ("functional", "run_functional"),
    "boundaries": ("boundaries", "run_boundaries"),
    "matched": ("postgres", "run_matched"),
    "h2": ("replay", "run_replay"),
    "extra": ("replay", "run_extra"),
    "nft10000": ("large_nft", "run_large_nft"),
    "ui": ("dashboard", "run_ui"),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=STAGES)
    parser.add_argument("run_id", help="new directory name in results/completion")
    args = parser.parse_args()
    if re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,79}", args.run_id) is None:
        parser.error("run_id must be a simple directory name")
    run = Run(args.run_id, args.stage)
    try:
        module, *functions = STAGES[args.stage]
        with run.case(f"{args.stage}-runner"):
            implementation = importlib.import_module(module)
            for name in functions:
                getattr(implementation, name)(run)
    finally:
        run.finish()
    failures = [c for c in run.cases if c["status"] == "failed"]
    print(f"{args.run_id}: {len(run.cases) - len(failures)} passed, {len(failures)} failed")
    return int(bool(failures))


if __name__ == "__main__":
    sys.exit(main())
