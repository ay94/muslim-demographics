import pandas as pd
from itertools import product
from data_fetch import fetch_with_fallback, fetch_nomis_population, AREAS


def _parse_dataset(raw: dict) -> pd.DataFrame:
    """
    ONS API returns observations as a flat array ordered by the cartesian
    product of dimension options. This reconstructs that into a DataFrame.
    """
    if not raw or "observations" not in raw:
        return pd.DataFrame()

    dims = raw["dimensions"]
    obs  = raw["observations"]

    # Build list of (label_lists) for each dimension
    options_per_dim = [[opt["label"] for opt in d["options"]] for d in dims]
    dim_names       = [d["dimension_name"] for d in dims]

    rows = []
    for i, combo in enumerate(product(*options_per_dim)):
        if i >= len(obs):
            break
        row = dict(zip(dim_names, combo))
        row["value"] = obs[i]
        rows.append(row)

    df = pd.DataFrame(rows)
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df


def load_religion(area_label: str) -> pd.DataFrame:
    raw = fetch_with_fallback("TS030", area_label)
    df  = _parse_dataset(raw)
    if df.empty:
        return df
    col = [c for c in df.columns if "religion" in c.lower()]
    if col:
        df.rename(columns={col[0]: "religion"}, inplace=True)
    return df


def load_ethnicity(area_label: str) -> pd.DataFrame:
    raw = fetch_with_fallback("TS021", area_label)
    df  = _parse_dataset(raw)
    if df.empty:
        return df
    col = [c for c in df.columns if "ethnic" in c.lower()]
    if col:
        df.rename(columns={col[0]: "ethnicity"}, inplace=True)
    return df


def load_age(area_label: str) -> pd.DataFrame:
    """Returns TS009 — age by sex, useful for an age pyramid."""
    raw = fetch_with_fallback("TS009", area_label)
    df  = _parse_dataset(raw)
    if df.empty:
        return df
    sex_col = [c for c in df.columns if "sex" in c.lower()]
    age_col = [c for c in df.columns if "age" in c.lower()]
    if sex_col:
        df.rename(columns={sex_col[0]: "sex"}, inplace=True)
    if age_col:
        df.rename(columns={age_col[0]: "age_band"}, inplace=True)
    return df


def load_occupation(area_label: str) -> pd.DataFrame:
    raw = fetch_with_fallback("TS062", area_label)
    df  = _parse_dataset(raw)
    if df.empty:
        return df
    col = [c for c in df.columns if c not in ("value",) and "msoa" not in c.lower() and "ltla" not in c.lower()]
    if col:
        df.rename(columns={col[0]: "occupation"}, inplace=True)
    return df


def load_deprivation(area_label: str) -> pd.DataFrame:
    raw = fetch_with_fallback("TS011", area_label)
    df  = _parse_dataset(raw)
    if df.empty:
        return df
    col = [c for c in df.columns if c not in ("value",) and "msoa" not in c.lower() and "ltla" not in c.lower()]
    if col:
        df.rename(columns={col[0]: "deprivation"}, inplace=True)
    return df


def _rename_first_dim(df: pd.DataFrame, new_name: str) -> pd.DataFrame:
    skip = {"value", "msoa", "ltla"}
    col = [c for c in df.columns if c.lower() not in skip]
    if col:
        df.rename(columns={col[0]: new_name}, inplace=True)
    return df


def load_family_composition(area_label: str) -> pd.DataFrame:
    raw = fetch_with_fallback("TS003", area_label)
    df  = _parse_dataset(raw)
    if df.empty:
        return df
    return _rename_first_dim(df, "family_type")


def load_household_size(area_label: str) -> pd.DataFrame:
    raw = fetch_with_fallback("TS017", area_label)
    df  = _parse_dataset(raw)
    if df.empty:
        return df
    return _rename_first_dim(df, "household_size")


def load_tenure(area_label: str) -> pd.DataFrame:
    raw = fetch_with_fallback("TS054", area_label)
    df  = _parse_dataset(raw)
    if df.empty:
        return df
    return _rename_first_dim(df, "tenure")


def load_occupancy(area_label: str) -> pd.DataFrame:
    raw = fetch_with_fallback("TS052", area_label)
    df  = _parse_dataset(raw)
    if df.empty:
        return df
    return _rename_first_dim(df, "occupancy_rating")


def load_household_language(area_label: str) -> pd.DataFrame:
    raw = fetch_with_fallback("TS025", area_label)
    df  = _parse_dataset(raw)
    if df.empty:
        return df
    return _rename_first_dim(df, "household_language")


def load_country_of_birth(area_label: str) -> pd.DataFrame:
    raw = fetch_with_fallback("TS004", area_label)
    df  = _parse_dataset(raw)
    if df.empty:
        return df
    return _rename_first_dim(df, "country_of_birth")


def load_passports(area_label: str) -> pd.DataFrame:
    raw = fetch_with_fallback("TS013", area_label)
    df  = _parse_dataset(raw)
    if df.empty:
        return df
    return _rename_first_dim(df, "passport_country")


def get_kpis(area_label: str) -> dict:
    rel  = load_religion(area_label)
    kpis = {"total_pop": 0, "muslim_count": 0, "muslim_pct": 0.0, "total_households": None}

    if not rel.empty and "religion" in rel.columns:
        total       = rel["value"].sum()
        kpis["total_pop"] = int(total)
        muslim_rows = rel[rel["religion"].str.lower().str.contains("muslim", na=False)]
        muslim_n    = int(muslim_rows["value"].sum())
        kpis["muslim_count"] = muslim_n
        kpis["muslim_pct"]   = round(100 * muslim_n / total, 1) if total else 0.0

    dep = load_deprivation(area_label)
    if not dep.empty:
        kpis["total_households"] = int(dep["value"].sum())

    return kpis


def get_nomis_population(area_label: str):
    code = AREAS[area_label]["code"]
    data = fetch_nomis_population(code)
    if not data:
        return None
    try:
        obs = data.get("obs", [])
        if obs:
            return int(obs[0]["obs_value"]["value"])
    except Exception:
        pass
    return None
