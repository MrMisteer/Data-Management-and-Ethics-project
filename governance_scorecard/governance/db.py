"""DuckDB connection helper for the governance store.

Why: a DuckDB file called `governance.duckdb` gets the catalog name `governance`, which collides
with the schema `governance` (error "Ambiguous reference to catalog or schema"). We therefore always
ATTACH the file under the alias `gov` and `USE gov.governance`, so the SQL can simply say
`governance.kpi_metrics` whatever the file is called.
"""
from __future__ import annotations

from pathlib import Path

import duckdb

ALIAS = "gov"
SCHEMA = "governance"


def connect(path: str | Path, read_only: bool = False) -> duckdb.DuckDBPyConnection:
    """Open the governance database. Writable connections create the schema if needed."""
    target = str(path).replace("'", "''")
    con = duckdb.connect(":memory:")
    con.execute(f"ATTACH '{target}' AS {ALIAS}" + (" (READ_ONLY)" if read_only else ""))
    if not read_only:
        con.execute(f"CREATE SCHEMA IF NOT EXISTS {ALIAS}.{SCHEMA}")
    con.execute(f"USE {ALIAS}.{SCHEMA}")
    return con
