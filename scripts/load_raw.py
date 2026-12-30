"""Load the raw FOCUS sample into DuckDB as raw.focus_charges.

Every column is loaded as text, exactly as delivered. Type casting and
cleaning happen in the dbt staging model, where they are tested.

Run from the repo root:  python scripts/load_raw.py
"""
from pathlib import Path
import duckdb

RAW = Path("data/raw/focus_sample_100000.csv.gz")
DB = Path("cloudpulse.duckdb")

con = duckdb.connect(str(DB))
con.execute("create schema if not exists raw")
con.execute(f"""
    create or replace table raw.focus_charges as
    select * from read_csv_auto('{RAW.as_posix()}', all_varchar = true, header = true)
""")
rows, cols = con.execute(
    "select count(*), (select count(*) from information_schema.columns "
    "where table_schema = 'raw' and table_name = 'focus_charges') from raw.focus_charges"
).fetchall()[0]
print(f"Loaded {rows:,} rows and {cols} columns into {DB}  ->  raw.focus_charges")
con.close()
