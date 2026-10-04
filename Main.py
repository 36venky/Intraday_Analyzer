'''
    Execution starts here.
    Auto-discovers all active batch numbers from tickers.json and spawns
    one worker subprocess per batch — no more manual mod_*.py files needed.
'''

# Must be first — configures the root logger (file-only, no console output)
# before any other module can call logging.basicConfig or add a StreamHandler.
import Dependencies.Utils.Loggings  # noqa: F401

import subprocess
import os
import sys

from Analyzer import *
from Data_Manager import *
from Data_Manager.tickers import _load as _load_tickers
from Dependencies.Utils import *
from Dependencies.Features import *


def _active_batches() -> list[int]:
    """Return sorted list of unique batch numbers that have at least one active ticker."""
    data = _load_tickers()
    batches = sorted({r["batch"] for r in data if r.get("active", True)})
    return batches


def run_all_analyzers():

    # ── One-time market open init (runs in master process only) ──
    reset_session()

    project_root = os.path.dirname(os.path.abspath(__file__))
    mod_folder   = os.path.join(project_root, "Dependencies", "Modules")
    worker       = os.path.join(mod_folder, "worker.py")

    batches = _active_batches()
    if not batches:
        print("No active batches found in tickers.json.")
        return

    # Propagate PYTHONPATH so every subprocess resolves project-root imports
    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        project_root + os.pathsep + existing_pp
        if existing_pp
        else project_root
    )

    processes = []
    for batch_num in batches:
        p = subprocess.Popen(
            [sys.executable, worker, str(batch_num)],
            cwd=mod_folder,
            env=env,
        )
        processes.append(p)

    print(f"Running {len(processes)} batch workers (batches: {batches})\n")

    for p in processes:
        p.wait()


if __name__ == "__main__":
    run_all_analyzers()