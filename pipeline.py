"""
National Muslim demographics pipeline — Phase 2.

BEFORE RUNNING:
  1. nomisweb.co.uk → Census 2021 → Topic Summaries → TS030 (Religion)
     Geography: Local Authority (select all ~309 LAs) → Download Excel
     Save as:  data/ts030_religion_la.xlsx

  2. (Optional) Same site → Topic Summaries → TS075 (Multi religion households)
     Geography: Local Authority (all) → Download Excel
     Save as:  data/ts075_religion_hh_la.xlsx

THEN RUN:
  python pipeline.py

OUTPUT:
  data/master_muslim_la.csv  — one row per LA, Muslim metrics
"""

import re
import sys
import pandas as pd
from pathlib import Path
from typing import Optional, Tuple

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)
MASTER_OUT = DATA_DIR / "master_muslim_la.csv"

GSS_PATTERN = re.compile(r"^[ENSW]\d{8}$")


def _find_input(stem: str) -> Optional[Path]:
    for ext in (".xlsx", ".xls", ".csv"):
        p = DATA_DIR / f"{stem}{ext}"
        if p.exists():
            return p
    return None


def _find_header_row(path: Path) -> int:
    """Scan up to 20 rows to find the one containing the data headers."""
    keywords = ("mnemonic", "geography code", "geography")
    if path.suffix in (".xlsx", ".xls"):
        preview = pd.read_excel(path, dtype=str, header=None, nrows=20)
        for i, row in preview.iterrows():
            vals = " ".join(str(v).lower() for v in row.values)
            if any(k in vals for k in keywords) and "mnemonic" in vals or "geography code" in vals:
                return i
        # fallback: first row with many non-empty cells
        for i, row in preview.iterrows():
            if row.notna().sum() >= 3:
                return i
    else:
        with open(path, encoding="utf-8-sig") as f:
            for i, line in enumerate(f):
                low = line.lower()
                if any(k in low for k in keywords):
                    return i
                if i > 20:
                    break
    raise ValueError(f"Could not find header row in {path.name}")


def _read_nomis_file(path: Path) -> Tuple[pd.DataFrame, str]:
    """
    Read a Nomis bulk download (Excel or CSV).
    Returns (cleaned_dataframe, geography_code_column_name).
    Strips title/metadata rows at the top and footnote rows at the bottom.
    Nomis uses 'mnemonic' as the GSS area code column.
    """
    header_row = _find_header_row(path)

    if path.suffix in (".xlsx", ".xls"):
        raw = pd.read_excel(path, dtype=str, header=header_row)
    else:
        # skip_blank_lines=False so header row number matches the file line number
        raw = pd.read_csv(path, dtype=str, header=header_row, skip_blank_lines=False)

    raw.columns = raw.columns.str.strip()

    # Nomis uses 'mnemonic' for GSS codes; fall back to 'geography code'
    geo_col = next(
        (c for c in raw.columns if c.lower() in ("mnemonic",)),
        next((c for c in raw.columns if "geography code" in c.lower()), None),
    )
    if geo_col is None:
        raise ValueError(
            f"No mnemonic/geography code column in {path.name}.\n"
            f"Columns found: {list(raw.columns[:10])}"
        )

    mask = raw[geo_col].str.strip().str.match(GSS_PATTERN, na=False)
    df = raw[mask].copy()
    df[geo_col] = df[geo_col].str.strip()
    return df, geo_col


def _find_col(columns, *keywords) -> Optional[str]:
    """First column whose name contains ALL keywords (case-insensitive)."""
    for col in columns:
        lower = col.lower()
        if all(kw in lower for kw in keywords):
            return col
    return None


def load_ts030(path: Path) -> pd.DataFrame:
    """TS030 — Population by religion, all LAs."""
    df, geo_col = _read_nomis_file(path)
    # First non-code column is the LA name
    geo_name_col = next((c for c in df.columns if c != geo_col and "%" not in c and df[c].dtype == object), None)
    total_col  = _find_col(df.columns, "total")
    muslim_col = _find_col(df.columns, "muslim")

    if not total_col:
        raise ValueError(f"No 'total' column in {path.name}. Columns: {list(df.columns)}")
    if not muslim_col:
        raise ValueError(f"No 'muslim' column in {path.name}. Columns: {list(df.columns)}")

    return pd.DataFrame({
        "geography_code":   df[geo_col],
        "geography_name":   df[geo_name_col].str.strip() if geo_name_col else df[geo_col],
        "total_population": pd.to_numeric(df[total_col],  errors="coerce"),
        "muslim_population":pd.to_numeric(df[muslim_col], errors="coerce"),
    }).dropna(subset=["geography_code", "total_population"])


def load_households(path: Path) -> pd.DataFrame:
    """
    TS075 — total households per LA (household composition dataset).
    TS075 does not have a Muslim-specific column; it gives us the total
    household count which we use as the denominator.
    Muslim household counts require a Ready Made Table (e.g. Nomis RM datasets).
    """
    df, geo_col = _read_nomis_file(path)
    total_col = _find_col(df.columns, "total")

    if not total_col:
        raise ValueError(f"No total column in {path.name}. Columns: {list(df.columns)}")

    return pd.DataFrame({
        "geography_code":   df[geo_col],
        "total_households": pd.to_numeric(df[total_col], errors="coerce"),
    }).dropna(subset=["geography_code", "total_households"])


def load_rm061(path: Path) -> pd.DataFrame:
    """RM061 — Household composition by religion of HRP.
    The file has 7 sections (Total + 6 sub-types); keep only the first
    occurrence per LA which is the 'Total' household composition row."""
    df, geo_col = _read_nomis_file(path)
    df = df.drop_duplicates(subset=[geo_col], keep="first")
    muslim_col = _find_col(df.columns, "muslim")

    if not muslim_col:
        raise ValueError(f"No 'Muslim' column in {path.name}. Columns: {list(df.columns)}")

    return pd.DataFrame({
        "geography_code":    df[geo_col],
        "muslim_households": pd.to_numeric(df[muslim_col], errors="coerce"),
    }).dropna(subset=["geography_code", "muslim_households"])


def build_master() -> pd.DataFrame:
    ts030_path = _find_input("ts030_religion_la")
    if ts030_path is None:
        print(
            "ERROR: data/ts030_religion_la.xlsx not found.\n"
            "Download TS030 from nomisweb.co.uk (all Local Authorities) and save it there."
        )
        sys.exit(1)

    print(f"Loading {ts030_path.name} …")
    pop = load_ts030(ts030_path)
    print(f"  {len(pop):,} local authorities · total population {pop['total_population'].sum():,.0f}")

    master = pop.copy()

    # Total households (TS075) — optional
    hh_path = _find_input("ts075_religion_hh_la")
    if hh_path:
        print(f"Loading {hh_path.name} …")
        hh = load_households(hh_path)
        print(f"  {len(hh):,} local authorities · total households {hh['total_households'].sum():,.0f}")
        master = master.merge(hh, on="geography_code", how="left")
    else:
        print("  (no TS075 household file found — skipping total_households)")
        master["total_households"] = None

    # Muslim household counts (RM061) — optional
    rm061_path = _find_input("rm061_religion_hrp_la")
    if rm061_path:
        print(f"Loading {rm061_path.name} …")
        rm061 = load_rm061(rm061_path)
        print(f"  {len(rm061):,} local authorities · Muslim households {rm061['muslim_households'].sum():,.0f}")
        master = master.merge(rm061, on="geography_code", how="left")
    else:
        print("  (no RM061 file found — muslim_households will be empty)")
        master["muslim_households"] = None

    master["muslim_pct_population"] = (
        master["muslim_population"] / master["total_population"] * 100
    ).round(2)

    master["muslim_pct_households"] = (
        master["muslim_households"] / master["total_households"] * 100
    ).round(2)

    master["muslim_rank_population"] = (
        master["muslim_population"].rank(ascending=False, method="min").astype("Int64")
    )
    master["muslim_rank_households"] = (
        master["muslim_households"].rank(ascending=False, method="min").astype("Int64")
    )

    return master.sort_values("muslim_population", ascending=False).reset_index(drop=True)


def build_msoa_master() -> Optional[pd.DataFrame]:
    """Process MSOA-level TS030 into data/master_muslim_msoa.csv if the file exists."""
    path = _find_input("ts030_religion_msoa")
    if path is None:
        return None
    print(f"Loading {path.name} (MSOA level) …")
    df = load_ts030(path)
    df["muslim_pct_population"] = (
        df["muslim_population"] / df["total_population"] * 100
    ).round(2)
    df["muslim_rank_population"] = (
        df["muslim_population"].rank(ascending=False, method="min").astype("Int64")
    )
    return df.sort_values("muslim_population", ascending=False).reset_index(drop=True)


def build_imd() -> Optional[pd.DataFrame]:
    """
    Process IMD 2019 LA summary file if present.
    Expected file: data/imd_la.xlsx  (File 10 from GOV.UK indices of deprivation)
    Output columns: geography_code, geography_name, imd_score, imd_rank, imd_decile
    """
    path = _find_input("imd_la")
    if path is None:
        return None
    print(f"Loading {path.name} (IMD) …")

    if path.suffix in (".xlsx", ".xls"):
        # Try the "IMD" sheet first; fall back to first non-empty sheet
        xl = pd.ExcelFile(path)
        sheet = "IMD" if "IMD" in xl.sheet_names else next(
            (s for s in xl.sheet_names if not pd.read_excel(path, sheet_name=s, nrows=1).empty), xl.sheet_names[0]
        )
        raw = pd.read_excel(path, sheet_name=sheet, dtype=str, header=0)
    else:
        raw = pd.read_csv(path, dtype=str, header=0)

    raw.columns = raw.columns.astype(str).str.strip()

    # Column names vary slightly — find them flexibly
    code_col  = next((c for c in raw.columns if "code" in c.lower() and ("lad" in c.lower() or "district" in c.lower() or c.lower().startswith("local"))), None)
    name_col  = next((c for c in raw.columns if "name" in c.lower() and ("lad" in c.lower() or "district" in c.lower() or c.lower().startswith("local"))), None)
    score_col = next((c for c in raw.columns if "score" in c.lower() and "average" in c.lower()), None)
    rank_col  = next((c for c in raw.columns if "rank" in c.lower() and "average" in c.lower()), None)

    if not code_col or not score_col:
        print(f"  [WARN] Could not find expected IMD columns. Found: {list(raw.columns[:8])}")
        return None

    result = pd.DataFrame({
        "geography_code": raw[code_col].str.strip(),
        "imd_score":      pd.to_numeric(raw[score_col], errors="coerce"),
    })
    if name_col:
        result["geography_name_imd"] = raw[name_col].str.strip()
    if rank_col:
        result["imd_rank"] = pd.to_numeric(raw[rank_col], errors="coerce")

    return result.dropna(subset=["geography_code", "imd_score"])


def load_rm031(path: Path) -> pd.DataFrame:
    """
    RM031 — Ethnic group by religion.
    Extracts Muslim residents for each broad ethnic group per LA.
    Returns one row per LA with columns: geography_code, muslim_eth_asian,
    muslim_eth_black, muslim_eth_mixed, muslim_eth_white, muslim_eth_other.
    """
    import io as _io

    TARGET_SECTIONS = {
        "muslim_eth_asian":  "Asian, Asian British or Asian Welsh",
        "muslim_eth_black":  "Black, Black British, Black Welsh, Caribbean or African",
        "muslim_eth_mixed":  "Mixed or Multiple ethnic groups",
        "muslim_eth_white":  "White",
        "muslim_eth_other":  "Other ethnic group",
    }

    with open(path, encoding="utf-8-sig") as f:
        raw_lines = f.readlines()

    section_headers: dict = {}
    for i, line in enumerate(raw_lines):
        for col_name, label in TARGET_SECTIONS.items():
            if f'"{label}"' in line or label in line:
                if col_name in section_headers:
                    continue  # keep first match (avoid sub-categories like White: British)
                for j in range(i, min(i + 10, len(raw_lines))):
                    if "mnemonic" in raw_lines[j].lower():
                        section_headers[col_name] = j
                        break

    result: Optional[pd.DataFrame] = None
    for col_name, header_idx in section_headers.items():
        chunk_lines = [raw_lines[header_idx]]
        data_started = False
        for i in range(header_idx + 1, len(raw_lines)):
            line = raw_lines[i]
            if line.strip() == "":
                if data_started:
                    break
                continue
            data_started = True
            chunk_lines.append(line)

        try:
            chunk = pd.read_csv(_io.StringIO("".join(chunk_lines)), dtype=str)
        except Exception:
            continue

        chunk.columns = chunk.columns.str.strip()
        geo_col = next((c for c in chunk.columns if c.lower() == "mnemonic"), None)
        muslim_col = _find_col(chunk.columns, "muslim")
        if not geo_col or not muslim_col:
            continue

        mask = chunk[geo_col].str.strip().str.match(GSS_PATTERN, na=False)
        chunk = chunk[mask].copy()

        mini = pd.DataFrame({
            "geography_code": chunk[geo_col].str.strip(),
            col_name: pd.to_numeric(chunk[muslim_col], errors="coerce"),
        })
        result = mini if result is None else result.merge(mini, on="geography_code", how="outer")

    return result if result is not None else pd.DataFrame()


def load_rm117(path: Path) -> pd.DataFrame:
    """
    RM117 — Religion by accommodation type.
    File has one section per accommodation type. Extracts Muslim residents
    for Detached, Semi-detached, Terraced, and Flat per LA.
    Returns one row per LA with columns: geography_code, muslim_detached,
    muslim_semi_detached, muslim_terraced, muslim_flat.
    """
    import io as _io

    TARGET_SECTIONS = {
        "muslim_detached":      "Whole house or bungalow: Detached",
        "muslim_semi_detached": "Whole house or bungalow: Semi-detached",
        "muslim_terraced":      "Whole house or bungalow: Terraced",
        "muslim_flat":          "Flat, maisonette or apartment",
    }

    with open(path, encoding="utf-8-sig") as f:
        raw_lines = f.readlines()

    # Find the data header line for each target section
    section_headers: dict = {}
    for i, line in enumerate(raw_lines):
        for col_name, label in TARGET_SECTIONS.items():
            if label in line:
                for j in range(i, min(i + 10, len(raw_lines))):
                    if "mnemonic" in raw_lines[j].lower():
                        section_headers[col_name] = j
                        break

    result: Optional[pd.DataFrame] = None
    for col_name, header_idx in section_headers.items():
        chunk_lines = [raw_lines[header_idx]]  # always include header
        data_started = False
        for i in range(header_idx + 1, len(raw_lines)):
            line = raw_lines[i]
            if line.strip() == "":
                if data_started:
                    break   # blank line after data = end of section
                continue    # blank line before data = skip
            data_started = True
            chunk_lines.append(line)

        try:
            chunk = pd.read_csv(_io.StringIO("".join(chunk_lines)), dtype=str)
        except Exception:
            continue

        chunk.columns = chunk.columns.str.strip()
        geo_col = next((c for c in chunk.columns if c.lower() == "mnemonic"), None)
        muslim_col = _find_col(chunk.columns, "muslim")
        if not geo_col or not muslim_col:
            continue

        mask = chunk[geo_col].str.strip().str.match(GSS_PATTERN, na=False)
        chunk = chunk[mask].copy()

        mini = pd.DataFrame({
            "geography_code": chunk[geo_col].str.strip(),
            col_name: pd.to_numeric(chunk[muslim_col], errors="coerce"),
        })
        result = mini if result is None else result.merge(mini, on="geography_code", how="outer")

    return result if result is not None else pd.DataFrame()


def main():
    master = build_master()
    master.to_csv(MASTER_OUT, index=False)
    print(f"\nSaved {len(master):,} LAs → {MASTER_OUT.resolve()}")

    # MSOA level (optional)
    msoa = build_msoa_master()
    if msoa is not None:
        out = DATA_DIR / "master_muslim_msoa.csv"
        msoa.to_csv(out, index=False)
        print(f"Saved {len(msoa):,} MSOAs → {out.resolve()}")
        print(f"  Top MSOA: {msoa.iloc[0]['geography_name']} — {msoa.iloc[0]['muslim_pct_population']:.1f}% Muslim")

    # IMD (optional)
    imd = build_imd()
    if imd is not None:
        out = DATA_DIR / "imd_processed.csv"
        imd.to_csv(out, index=False)
        print(f"Saved {len(imd):,} LA IMD scores → {out.resolve()}")

    # RM031 — ethnicity × religion (optional)
    rm031_path = _find_input("rm031_ethnicity_religion_la")
    if rm031_path:
        print(f"Loading {rm031_path.name} (ethnicity × religion) …")
        eth = load_rm031(rm031_path)
        if not eth.empty:
            out = DATA_DIR / "rm031_muslim_ethnicity.csv"
            eth.to_csv(out, index=False)
            print(f"Saved {len(eth):,} LAs → {out.resolve()}")

    # RM117 — accommodation type (optional)
    rm117_path = _find_input("rm117_religion_accommodation_la")
    if rm117_path:
        print(f"Loading {rm117_path.name} (accommodation type) …")
        accom = load_rm117(rm117_path)
        if not accom.empty:
            out = DATA_DIR / "rm117_muslim_accommodation.csv"
            accom.to_csv(out, index=False)
            print(f"Saved {len(accom):,} LAs → {out.resolve()}")

    cols = ["geography_name", "muslim_population", "muslim_pct_population",
            "muslim_households", "muslim_pct_households"]
    print("\nTop 10 by Muslim population:")
    print(master[cols].head(10).to_string(index=False))


if __name__ == "__main__":
    main()
