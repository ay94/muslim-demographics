"""
Pre-fetches TS009 (age by sex) for all 318 LAs from the ONS Beta API
and saves to data/ts009_age_sex_la.csv so the app needs no live API calls.

Run once before deploying:
    python3 prefetch.py
"""

import time
import pandas as pd
from pathlib import Path
from data_fetch import fetch_ons_dataset
from data_merge import _parse_dataset

DATA_DIR = Path("data")


def prefetch_ts009():
    master = pd.read_csv(DATA_DIR / "master_muslim_la.csv")
    codes = master["geography_code"].tolist()
    total = len(codes)

    all_rows = []
    failed = []

    print(f"Fetching TS009 (age by sex) for {total} local authorities…")
    for i, code in enumerate(codes, 1):
        print(f"  [{i:>3}/{total}] {code}", end="\r")
        raw = fetch_ons_dataset("TS009", "ltla", code)
        if not raw or "observations" not in raw:
            failed.append(code)
            continue

        df = _parse_dataset(raw)
        if df.empty:
            failed.append(code)
            continue

        sex_col = next((c for c in df.columns if "sex" in c.lower()), None)
        age_col = next((c for c in df.columns if "age" in c.lower()), None)
        if not sex_col or not age_col:
            failed.append(code)
            continue

        df = df.rename(columns={sex_col: "sex", age_col: "age_band"})
        df["geography_code"] = code
        all_rows.append(df[["geography_code", "sex", "age_band", "value"]])
        time.sleep(0.05)

    print()
    if all_rows:
        result = pd.concat(all_rows, ignore_index=True)
        out = DATA_DIR / "ts009_age_sex_la.csv"
        result.to_csv(out, index=False)
        print(f"Saved {len(result):,} rows → {out}")
    if failed:
        print(f"Failed for {len(failed)} areas: {failed[:5]}{'...' if len(failed)>5 else ''}")


def reshape_ts030_religion():
    """
    Reshape the wide-format Nomis TS030 CSVs into long format
    (geography_code, religion, value) for the religion bar chart.
    """
    from pipeline import _read_nomis_file

    RELIGION_COLS = [
        "No religion", "Christian", "Buddhist", "Hindu",
        "Jewish", "Muslim", "Sikh", "Other religion", "Not answered",
    ]

    for stem, out_name in [
        ("ts030_religion_la",   "ts030_religion_long_la.csv"),
        ("ts030_religion_msoa", "ts030_religion_long_msoa.csv"),
    ]:
        for ext in (".csv", ".xlsx", ".xls"):
            path = DATA_DIR / f"{stem}{ext}"
            if path.exists():
                break
        else:
            print(f"  Skipping {stem} — file not found")
            continue

        print(f"Reshaping {path.name} …")
        df, geo_col = _read_nomis_file(path)
        df = df.rename(columns={geo_col: "geography_code"})

        cols_present = [c for c in RELIGION_COLS if c in df.columns]
        long_rows = []
        for _, row in df.iterrows():
            for rel in cols_present:
                long_rows.append({
                    "geography_code": row["geography_code"],
                    "religion":       rel,
                    "value":          pd.to_numeric(row[rel], errors="coerce"),
                })

        long_df = pd.DataFrame(long_rows).dropna(subset=["value"])
        out = DATA_DIR / out_name
        long_df.to_csv(out, index=False)
        print(f"  Saved {len(long_df):,} rows → {out}")


if __name__ == "__main__":
    reshape_ts030_religion()
    prefetch_ts009()
    print("\nDone — all data is now local. No API calls needed at runtime.")
