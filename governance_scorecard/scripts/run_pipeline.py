"""Daily pipeline: dbt -> Great Expectations -> metrics collection (one command, right order).

    python scripts/run_pipeline.py            # from governance_scorecard/

ORDER MATTERS: `dbt docs generate` and `dbt source freshness` overwrite target/run_results.json.
`dbt test` must therefore run LAST among the dbt commands, otherwise QUA_01 reads no test results
(it would show 0 %). dbt tests that fail are expected (they are what the scorecard measures),
so a non-zero exit code of `dbt test` or of the GX runner does not stop the pipeline.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = ROOT.parent
DBT_DIR = REPO / "dbt"


def run(cmd: list[str], cwd: Path, allow_fail: bool = False) -> int:
    print(f"\n$ {' '.join(cmd)}   (in {cwd.name}/)", flush=True)
    code = subprocess.call(cmd, cwd=cwd, env={**os.environ, "DBT_PROFILES_DIR": str(DBT_DIR)})
    if code != 0 and not allow_fail:
        print(f"FAILED: {' '.join(cmd)} (exit {code})")
        sys.exit(code)
    return code


def main() -> int:
    run(["dbt", "run"], DBT_DIR)
    run(["dbt", "docs", "generate"], DBT_DIR)
    run(["dbt", "source", "freshness"], DBT_DIR, allow_fail=True)   # no-op until freshness rules exist
    run(["dbt", "test"], DBT_DIR, allow_fail=True)                  # LAST: writes run_results.json
    run([sys.executable, "scripts/run_gx_validations.py"], ROOT, allow_fail=True)   # exit 1 = some expectations failed (expected)
    run([sys.executable, "scripts/collect_metrics.py"], ROOT)
    print("\nPipeline finished.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
