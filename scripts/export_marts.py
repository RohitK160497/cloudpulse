"""Export the dbt marts the dashboard needs to small Parquet files in app/data.

The hosted dashboard reads these files, so it does not need dbt or the
DuckDB database. Re-run after `dbt build` whenever the models change.

Run from the repo root:  python scripts/export_marts.py
"""
from pathlib import Path
import duckdb

OUT = Path("app/data")
OUT.mkdir(parents=True, exist_ok=True)
MARTS = [
    "fct_daily_cost",
    "fct_cost_allocation",
    "fct_cost_anomalies",
    "fct_anomaly_incidents",
    "rpt_savings_opportunities",
    "rpt_data_quality",
]

con = duckdb.connect("cloudpulse.duckdb", read_only=True)
for name in MARTS:
    path = OUT / f"{name}.parquet"
    con.execute(f"copy (select * from main.{name}) to '{path.as_posix()}' (format parquet)")
    rows = con.execute(f"select count(*) from main.{name}").fetchall()[0][0]
    print(f"{name:<28}{rows:>7,} rows  ->  {path}  ({path.stat().st_size / 1024:,.0f} KB)")
