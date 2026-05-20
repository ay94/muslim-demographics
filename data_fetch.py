import requests
import json
from pathlib import Path

CACHE_DIR = Path("cache")
CACHE_DIR.mkdir(exist_ok=True)
BASE_URL = "https://api.beta.ons.gov.uk/v1"

AREAS = {
    "North West Leicestershire (LA)": {"type": "ltla", "code": "E07000134"},
    "Coalville (MSOA)":               {"type": "msoa", "code": "E02005406"},
    "Markfield (MSOA)":               {"type": "msoa", "code": "E02005377"},
}

# Markfield sits in Hinckley & Bosworth LA, Coalville in NW Leics
LA_FALLBACK = {
    "North West Leicestershire (LA)": "E07000134",
    "Coalville (MSOA)":               "E07000134",
    "Markfield (MSOA)":               "E07000132",
}

DATASETS = {
    # Community overview
    "TS030": "Religion",
    "TS021": "Ethnicity",
    # Age
    "TS009": "Age by sex (age pyramid)",
    # Economic
    "TS062": "Occupation (NS-SeC)",
    "TS011": "Household deprivation",
    # Families & housing
    "TS003": "Family composition",
    "TS017": "Household size",
    "TS054": "Housing tenure",
    "TS052": "Occupancy rating (overcrowding)",
    "TS025": "Household language",
    "TS004": "Country of birth",
    "TS013": "Passports held (migration background)",
}


def _cache_path(key: str) -> Path:
    return CACHE_DIR / f"{key}.json"


def _load_cache(key: str):
    p = _cache_path(key)
    if p.exists():
        with open(p) as f:
            return json.load(f)
    return None


def _save_cache(key: str, data):
    with open(_cache_path(key), "w") as f:
        json.dump(data, f)


def fetch_ons_dataset(dataset_id: str, area_type: str, area_code: str):
    cache_key = f"{dataset_id}_{area_type}_{area_code}"
    cached = _load_cache(cache_key)
    if cached:
        return cached

    url = (
        f"{BASE_URL}/datasets/{dataset_id}/editions/2021/versions/1/json"
        f"?area-type={area_type},{area_code}"
    )
    try:
        r = requests.get(url, timeout=30)
        r.raise_for_status()
        data = r.json()
        _save_cache(cache_key, data)
        return data
    except Exception as e:
        print(f"[WARN] Failed {dataset_id} for {area_type},{area_code}: {e}")
        return None


def fetch_with_fallback(dataset_id: str, area_label: str):
    area = AREAS[area_label]
    data = None
    if area["type"] == "msoa":
        data = fetch_ons_dataset(dataset_id, "msoa", area["code"])
    if data is None:
        la_code = LA_FALLBACK[area_label]
        data = fetch_ons_dataset(dataset_id, "ltla", la_code)
    return data


def fetch_nomis_population(area_code: str):
    cache_key = f"nomis_pop_{area_code}"
    cached = _load_cache(cache_key)
    if cached:
        return cached

    url = (
        "https://www.nomisweb.co.uk/api/v01/dataset/NM_2010_1.data.json"
        f"?geography={area_code}&date=latest&gender=0&c_age=200&measures=20100"
    )
    try:
        r = requests.get(url, timeout=30)
        r.raise_for_status()
        data = r.json()
        _save_cache(cache_key, data)
        return data
    except Exception as e:
        print(f"[WARN] Nomis fetch failed for {area_code}: {e}")
        return None
