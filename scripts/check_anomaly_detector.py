"""Check the anomaly detector by planting spikes of known size and counting how many it catches.

1. Re-implement the detector in pandas with the same parameters as the dbt model
   and confirm it flags exactly the same hours as fct_cost_anomalies on the real data.
2. Plant one spike at a time into the real AWS 'All services' hourly series and
   record whether the detector flags that hour. Repeat for several spike sizes.

Run after `dbt build`, from the repo root:  python scripts/check_anomaly_detector.py
Writes evaluation/anomaly_detector_check.csv
"""
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
import yaml

cfg = yaml.safe_load(Path("transform/dbt_project.yml").read_text())["vars"]
WINDOW, MIN_HIST = cfg["anomaly_window_hours"], cfg["anomaly_min_history_hours"]
Z, MIN_EXCESS = cfg["anomaly_z_threshold"], cfg["anomaly_min_excess_usd"]


def detect(cost: pd.Series) -> pd.Series:
    """Same rule as models/marts/fct_cost_anomalies.sql."""
    prev = cost.shift(1).rolling(WINDOW, min_periods=1)
    mean, sd, n = prev.mean(), prev.std(), prev.count()
    excess = cost - mean
    z = excess / sd.replace(0, np.nan)
    return ((n >= MIN_HIST) & (z > Z) & (excess >= MIN_EXCESS)).fillna(False)


con = duckdb.connect("cloudpulse.duckdb", read_only=True)
df = con.execute("""
    select provider_name, service_category, charge_hour, billed_cost, is_anomaly
    from fct_cost_anomalies order by 1, 2, 3""").fetchdf()

# 1. Same flags as dbt on every series
mismatches = 0
for _, g in df.groupby(["provider_name", "service_category"]):
    mismatches += int((detect(g["billed_cost"].reset_index(drop=True)).values != g["is_anomaly"].values).sum())
print(f"Step 1: pandas detector vs dbt model, hours that disagree: {mismatches}")
assert mismatches == 0, "the pandas re-implementation does not match the dbt model"

# 2. Plant spikes in the AWS total series
series = (df[(df.provider_name == "AWS") & (df.service_category == "All services")]
          ["billed_cost"].reset_index(drop=True))
already = detect(series)
eligible = [i for i in range(MIN_HIST + 1, len(series)) if not already[i]]
rng = np.random.default_rng(42)
TRIALS = 300
rows = []
for size in [2, 5, 10, 20]:
    hits = 0
    for i in rng.choice(eligible, TRIALS, replace=True):
        s = series.copy()
        s[i] += size
        hits += bool(detect(s)[i])
    rows.append({"spike_usd": size, "trials": TRIALS, "detected": hits,
                 "detection_rate": round(hits / TRIALS, 3)})

out = pd.DataFrame(rows)
flag_rate = already[MIN_HIST + 1:].mean()
print(f"Step 2: real AWS hourly spend averages ${series.mean():.2f}/hour")
print(f"        hours flagged on the unmodified data: {int(already.sum())} "
      f"({flag_rate:.1%} of hours with enough history)")
print(out.to_string(index=False))
Path("evaluation").mkdir(exist_ok=True)
out.to_csv("evaluation/anomaly_detector_check.csv", index=False)
print("Saved evaluation/anomaly_detector_check.csv")
