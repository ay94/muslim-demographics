"""
National Muslim Demographics Dashboard — England & Wales
Census 2021 data via ONS / Nomis

Run with:  streamlit run app_national.py
Requires:  data/master_muslim_la.csv  (produced by pipeline.py)
"""

import json
import requests
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from pathlib import Path
from typing import Optional

DATA_DIR = Path("data")
MASTER_CSV = DATA_DIR / "master_muslim_la.csv"
GEOJSON_CACHE  = DATA_DIR / "la_boundaries.geojson"
MSOA_CSV       = DATA_DIR / "master_muslim_msoa.csv"
IMD_CSV        = DATA_DIR / "imd_processed.csv"

# Confirmed working GeoJSON source (tested 2026-05-19)
# Uses 2013 LA codes (LAD13CD) — matches 2021 codes for ~310 of 318 LAs
# A handful of post-2019 merged authorities (Cumberland, Somerset etc.) won't render
GEOJSON_URLS = [
    "https://raw.githubusercontent.com/martinjc/UK-GeoJSON/master/json/administrative/eng/lad.json",
]

# The property key that holds the GSS area code in this GeoJSON
GEOJSON_CODE_FIELD = "LAD13CD"

st.set_page_config(
    page_title="Muslim Demographics — England & Wales",
    layout="wide",
    page_icon="🕌",
)


# ── Data loaders ──────────────────────────────────────────────────────────────

@st.cache_data(show_spinner=False)
def load_master() -> Optional[pd.DataFrame]:
    if not MASTER_CSV.exists():
        return None
    return pd.read_csv(MASTER_CSV)


@st.cache_data(show_spinner=False)
def load_msoa() -> Optional[pd.DataFrame]:
    if not MSOA_CSV.exists():
        return None
    return pd.read_csv(MSOA_CSV)


@st.cache_data(show_spinner=False)
def load_imd() -> Optional[pd.DataFrame]:
    if not IMD_CSV.exists():
        return None
    return pd.read_csv(IMD_CSV)


@st.cache_data(show_spinner=False)
def load_geojson() -> Optional[dict]:
    if GEOJSON_CACHE.exists():
        with open(GEOJSON_CACHE) as f:
            return json.load(f)
    errors = []
    for url in GEOJSON_URLS:
        try:
            r = requests.get(url, timeout=60)
            r.raise_for_status()
            gj = r.json()
            if gj.get("features"):
                GEOJSON_CACHE.parent.mkdir(exist_ok=True)
                with open(GEOJSON_CACHE, "w") as f:
                    json.dump(gj, f)
                return gj
        except Exception as e:
            errors.append(str(e))
    st.error("Could not load LA boundary data from any source:\n" + "\n".join(errors))
    return None


# ── Setup check ───────────────────────────────────────────────────────────────

df = load_master()

if df is None:
    st.title("Muslim Demographics Dashboard — England & Wales")
    st.error("Master dataset not found at `data/master_muslim_la.csv`.")
    st.markdown("""
### Setup steps

**1 — Download TS030 (religion) from Nomis**
- Go to [nomisweb.co.uk](https://www.nomisweb.co.uk) → Census 2021 → Build a query
- Dataset: **TS030** · Geography: **Local Authority** (select all ~309)
- Download as CSV → save as `data/ts030_religion_la.csv`

**2 — Download TS027 (households by religion) from Nomis**
- Same site · Dataset: **TS027** · Geography: Local Authority (all)
- Download as CSV → save as `data/ts027_households_la.csv`

**3 — Run the pipeline**
```bash
python pipeline.py
```
Then refresh this page.
""")
    st.stop()


# ── Sidebar ───────────────────────────────────────────────────────────────────

st.sidebar.title("Muslim Demographics")
st.sidebar.caption("ONS Census 2021 · England & Wales")
page = st.sidebar.radio(
    "View",
    ["National Overview", "Map", "Local Authority Explorer", "Household & Housing", "Data Download"],
)
st.sidebar.divider()
total_muslim = df["muslim_population"].sum()
total_pop    = df["total_population"].sum()
total_hh_all = df["total_households"].sum()
muslim_hh_all = df["muslim_households"].sum()
st.sidebar.metric("Muslim population", f"{total_muslim:,.0f}")
st.sidebar.metric("Muslim households", f"{muslim_hh_all:,.0f}")
st.sidebar.metric("Share of E&W", f"{100*total_muslim/total_pop:.1f}%")


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 1 — National Overview
# ══════════════════════════════════════════════════════════════════════════════

if page == "National Overview":
    st.title("Muslim Demographics — England & Wales")
    st.caption("ONS Census 2021 · 21 March 2021")

    # ── Headline KPIs ─────────────────────────────────────────────────────────
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Muslim population", f"{total_muslim:,.0f}")
    c2.metric("Muslim households", f"{muslim_hh_all:,.0f}")
    c3.metric("Share of E&W population", f"{100*total_muslim/total_pop:.1f}%")
    c4.metric("Share of E&W households",
              f"{100*muslim_hh_all/total_hh_all:.1f}%" if muslim_hh_all > 0 else "—")

    st.caption("Up from 4.9% of population in 2011 (+1.16 million people).")
    st.divider()

    # ── Two bar charts side by side ───────────────────────────────────────────
    col_left, col_right = st.columns(2)

    top30_count = df.nlargest(30, "muslim_population").sort_values("muslim_population")
    top30_pct   = df.nlargest(30, "muslim_pct_population").sort_values("muslim_pct_population")

    with col_left:
        fig1 = px.bar(
            top30_count,
            x="muslim_population",
            y="geography_name",
            orientation="h",
            text=top30_count["muslim_population"].map(lambda v: f"{v:,.0f}"),
            color="muslim_population",
            color_continuous_scale="YlOrRd",
            labels={"muslim_population": "Muslim population", "geography_name": ""},
            title="Top 30 — Muslim population (count)",
            height=680,
        )
        fig1.update_traces(textposition="outside")
        fig1.update_coloraxes(showscale=False)
        fig1.update_layout(showlegend=False)
        st.plotly_chart(fig1, use_container_width=True)

    with col_right:
        fig2 = px.bar(
            top30_pct,
            x="muslim_pct_population",
            y="geography_name",
            orientation="h",
            text=top30_pct["muslim_pct_population"].map(lambda v: f"{v:.1f}%"),
            color="muslim_pct_population",
            color_continuous_scale="YlOrRd",
            labels={"muslim_pct_population": "Muslim % of population", "geography_name": ""},
            title="Top 30 — Muslim % of total population",
            height=680,
        )
        fig2.update_traces(textposition="outside")
        fig2.update_coloraxes(showscale=False)
        fig2.update_layout(showlegend=False)
        st.plotly_chart(fig2, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 2 — Map
# ══════════════════════════════════════════════════════════════════════════════

elif page == "Map":
    st.title("Muslim Population by Local Authority")

    metric_options = {
        "Muslim % of total population": "muslim_pct_population",
        "Muslim population (count)": "muslim_population",
        "Muslim % of all households": "muslim_pct_households",
        "Muslim households (count)": "muslim_households",
    }
    metric_label = st.selectbox("Colour by", list(metric_options.keys()))
    metric_col = metric_options[metric_label]

    with st.spinner("Loading boundary data…"):
        gj = load_geojson()

    if gj is None:
        st.warning("Map unavailable — could not load LA boundaries. Check internet connection.")
        st.stop()

    for feat in gj["features"]:
        props = feat.get("properties", {})
        feat["id"] = props.get(GEOJSON_CODE_FIELD, "")

    fig = px.choropleth_mapbox(
        df,
        geojson=gj,
        locations="geography_code",
        color=metric_col,
        hover_name="geography_name",
        hover_data={
            "muslim_population": True,
            "muslim_pct_population": True,
            "muslim_households": True,
            "geography_code": False,
        },
        color_continuous_scale="YlOrRd",
        mapbox_style="carto-positron",
        zoom=5.2,
        center={"lat": 52.5, "lon": -1.5},
        labels={
            metric_col: metric_label,
            "muslim_population": "Muslim pop",
            "muslim_pct_population": "Muslim %",
            "muslim_households": "Muslim HH",
        },
        height=680,
    )
    fig.update_layout(margin={"r": 0, "t": 0, "l": 0, "b": 0})
    st.plotly_chart(fig, use_container_width=True)


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 2 — Rankings
# ══════════════════════════════════════════════════════════════════════════════

elif page == "Rankings_UNUSED":
    st.title("Local Authority Rankings")

    col_left, col_right = st.columns([1, 3])
    with col_left:
        n = st.slider("Top N", min_value=10, max_value=50, value=30, step=5)
    with col_right:
        rank_options = {
            "Muslim population (count)": "muslim_population",
            "Muslim % of total population": "muslim_pct_population",
            "Muslim households (count)": "muslim_households",
            "Muslim % of all households": "muslim_pct_households",
        }
        rank_label = st.selectbox("Rank by", list(rank_options.keys()))
    rank_col = rank_options[rank_label]

    top = df.nlargest(n, rank_col).sort_values(rank_col, ascending=True)

    fmt = ".1f" if "pct" in rank_col else ",.0f"
    suffix = "%" if "pct" in rank_col else ""

    fig = px.bar(
        top,
        x=rank_col,
        y="geography_name",
        orientation="h",
        text=top[rank_col].map(lambda v: f"{v:{fmt}}{suffix}"),
        color=rank_col,
        color_continuous_scale="YlOrRd",
        labels={rank_col: rank_label, "geography_name": "Local Authority"},
        height=max(450, n * 22),
    )
    fig.update_traces(textposition="outside")
    fig.update_coloraxes(showscale=False)
    fig.update_layout(showlegend=False, yaxis_title="")
    st.plotly_chart(fig, use_container_width=True)

    display_cols = [
        "geography_name", "muslim_population", "muslim_pct_population",
        "muslim_households", "muslim_pct_households", "total_population",
    ]
    st.dataframe(
        df.nlargest(n, rank_col)[display_cols].reset_index(drop=True),
        use_container_width=True,
        hide_index=True,
    )


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 3 — Area Deep-Dive
# ══════════════════════════════════════════════════════════════════════════════

elif page == "Local Authority Explorer":
    st.title("Local Authority Explorer")

    from data_merge import _parse_dataset
    from data_fetch import fetch_ons_dataset, AREAS

    tab_la, tab_msoa = st.tabs(["Local Authority", "MSOA / Neighbourhood"])

    # ── shared cached fetchers ────────────────────────────────────────────────
    @st.cache_data(show_spinner=False)
    def _live_religion(area_type, code):
        raw = fetch_ons_dataset("TS030", area_type, code)
        if not raw or "observations" not in raw:
            return pd.DataFrame()
        df_ = _parse_dataset(raw)
        col = [c for c in df_.columns if "religion" in c.lower()]
        if col:
            df_.rename(columns={col[0]: "religion"}, inplace=True)
        return df_

    @st.cache_data(show_spinner=False)
    def _live_age(area_type, code):
        raw = fetch_ons_dataset("TS009", area_type, code)
        if not raw or "observations" not in raw:
            return pd.DataFrame()
        df_ = _parse_dataset(raw)
        sex_col = [c for c in df_.columns if "sex" in c.lower()]
        age_col = [c for c in df_.columns if "age" in c.lower()]
        if sex_col:
            df_.rename(columns={sex_col[0]: "sex"}, inplace=True)
        if age_col:
            df_.rename(columns={age_col[0]: "age_band"}, inplace=True)
        return df_

    def _show_charts(area_type, code, kpi_row=None):
        if kpi_row is not None:
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Total Population", f"{int(kpi_row['total_population']):,}")
            c2.metric("Muslim Population", f"{int(kpi_row['muslim_population']):,}")
            c3.metric("Muslim %", f"{kpi_row['muslim_pct_population']:.1f}%")
            muslim_hh = kpi_row.get("muslim_households")
            c4.metric("Muslim HH", f"{int(muslim_hh):,}" if pd.notna(muslim_hh) else "N/A")
            rank_pop = kpi_row.get("muslim_rank_population")
            if pd.notna(rank_pop):
                st.info(f"National rank: **#{int(rank_pop)}** by Muslim population")
            st.divider()

        col_a, col_b = st.columns(2)
        with col_a:
            with st.spinner("Loading religion data…"):
                rel_df = _live_religion(area_type, code)
            if not rel_df.empty and "religion" in rel_df.columns:
                st.subheader("Religion Breakdown")
                plot = rel_df[rel_df["value"] > 0].sort_values("value")
                fig = px.bar(
                    plot, x="value", y="religion", orientation="h",
                    labels={"value": "Population", "religion": "Religion"},
                    color="religion",
                    color_discrete_sequence=px.colors.qualitative.Set2,
                )
                fig.update_layout(showlegend=False, height=380)
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.warning("Religion data unavailable for this area.")

        with col_b:
            with st.spinner("Loading age data…"):
                age_df = _live_age(area_type, code)
            if not age_df.empty and "sex" in age_df.columns and "age_band" in age_df.columns:
                st.subheader("Age/Sex Pyramid")
                male = age_df[age_df["sex"] == "Male"][["age_band", "value"]].rename(columns={"value": "male"})
                female = age_df[age_df["sex"] == "Female"][["age_band", "value"]].rename(columns={"value": "female"})
                pyramid = male.merge(female, on="age_band").iloc[::5].copy()
                pyramid["male_neg"] = -pyramid["male"]
                fig2 = go.Figure()
                fig2.add_trace(go.Bar(y=pyramid["age_band"], x=pyramid["male_neg"], orientation="h", name="Male", marker_color="#636EFA"))
                fig2.add_trace(go.Bar(y=pyramid["age_band"], x=pyramid["female"], orientation="h", name="Female", marker_color="#EF553B"))
                fig2.update_layout(barmode="relative", xaxis_title="Male ← → Female", height=380)
                st.plotly_chart(fig2, use_container_width=True)
            else:
                st.warning("Age data unavailable.")

    # ── LA tab ────────────────────────────────────────────────────────────────
    with tab_la:
        st.caption("Local Authority level — data from master CSV + ONS Beta API")
        la_name = st.selectbox("Local Authority", sorted(df["geography_name"].tolist()), key="la_select")
        row = df[df["geography_name"] == la_name].iloc[0]
        la_code = row["geography_code"]
        _show_charts("ltla", la_code, kpi_row=row)

    # ── MSOA tab ──────────────────────────────────────────────────────────────
    with tab_msoa:
        st.caption("Middle Super Output Area level — smaller neighbourhoods within a local authority")

        msoa_df = load_msoa()

        if msoa_df is not None:
            # Build dropdown from downloaded MSOA data, top 200 by Muslim population
            # plus the hardcoded known areas
            top_msoa = msoa_df.head(200).copy()
            top_msoa["label"] = (
                top_msoa["geography_name"] + "  (" +
                top_msoa["muslim_pct_population"].map(lambda x: f"{x:.1f}%") + " Muslim)"
            )
            code_lookup = dict(zip(top_msoa["label"], top_msoa["geography_code"]))

            # Also add known areas from data_fetch.py
            known = {name: info["code"] for name, info in AREAS.items() if info["type"] == "msoa"}
            for name, code in known.items():
                row_match = msoa_df[msoa_df["geography_code"] == code]
                if not row_match.empty:
                    lbl = f"{name}  ({row_match.iloc[0]['muslim_pct_population']:.1f}% Muslim)"
                else:
                    lbl = name
                code_lookup[lbl] = code

            options = sorted(code_lookup.keys())
            selected = st.selectbox(
                "Select MSOA (top 200 by Muslim population + your known areas)",
                options,
                key="msoa_select",
            )
            msoa_code = code_lookup[selected]
            st.caption(f"GSS code: `{msoa_code}`")

        else:
            # Fall back to hardcoded known areas + manual entry
            known = {name: info["code"] for name, info in AREAS.items() if info["type"] == "msoa"}
            msoa_mode = st.radio("Select MSOA by", ["Known areas (Coalville, Markfield)", "Enter code manually"], horizontal=True)

            if "Known areas" in msoa_mode and known:
                msoa_label = st.selectbox("MSOA", sorted(known.keys()), key="msoa_select")
                msoa_code = known[msoa_label]
                st.caption(f"GSS code: `{msoa_code}`")
            else:
                msoa_code = st.text_input(
                    "MSOA GSS code  (starts with E02…)",
                    placeholder="e.g. E02005377  ← Markfield",
                ).strip()

            if not msoa_df and not msoa_code:
                st.info(
                    "To unlock a full dropdown of all English MSOAs, download TS030 at MSOA level "
                    "from Nomis → save as `data/ts030_religion_msoa.csv` → run `python pipeline.py`."
                )

        if msoa_code:
            _show_charts("msoa", msoa_code)

    # ── Ethnicity breakdown (RM031) ───────────────────────────────────────────
    st.divider()
    st.subheader("Ethnicity of Muslim population")

    ethnicity_path = DATA_DIR / "rm031_muslim_ethnicity.csv"
    if ethnicity_path.exists():
        eth_df = pd.read_csv(ethnicity_path)
        eth_row = eth_df[eth_df["geography_code"] == la_code]
        if not eth_row.empty:
            eth_row = eth_row.iloc[0]
            eth_cols = [c for c in eth_df.columns if c.startswith("muslim_eth_")]
            eth_labels = [c.replace("muslim_eth_", "").replace("_", " ").title() for c in eth_cols]
            eth_vals = [eth_row[c] for c in eth_cols]
            eth_data = pd.DataFrame({"Ethnicity": eth_labels, "Muslim population": eth_vals})
            eth_data = eth_data[eth_data["Muslim population"] > 0].sort_values("Muslim population", ascending=False)

            fig_eth = px.bar(
                eth_data,
                x="Muslim population",
                y="Ethnicity",
                orientation="h",
                text=eth_data["Muslim population"].map(lambda v: f"{v:,.0f}"),
                color="Muslim population",
                color_continuous_scale="Blues",
                labels={"Muslim population": "Muslim residents", "Ethnicity": ""},
                title=f"Muslim population by ethnicity — {la_name}",
                height=400,
            )
            fig_eth.update_traces(textposition="outside")
            fig_eth.update_coloraxes(showscale=False)
            fig_eth.update_layout(showlegend=False)
            st.plotly_chart(fig_eth, use_container_width=True)
        else:
            st.info("No ethnicity data available for this local authority.")
    else:
        st.info(
            "Ethnicity breakdown not yet available. "
            "Download **RM031** from Nomis → Ready Made Tables → save as "
            "`data/rm031_ethnicity_religion_la.csv` → run `python3 pipeline.py`."
        )


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 4 — Household & Housing
# ══════════════════════════════════════════════════════════════════════════════

elif page == "Household & Housing":
    st.title("Household & Housing Profile")
    st.caption(
        "Total household counts from TS075 (ONS Census 2021). "
        "For Muslim household counts, download RM085 via ONS Cantabular (see below)."
    )

    # ── Household overview across all LAs ─────────────────────────────────
    st.subheader("Households — all local authorities")

    hh_df = df.dropna(subset=["total_households"]).copy()
    hh_df = hh_df[hh_df["total_households"] > 0].copy()
    hh_df["muslims_per_hh"] = (hh_df["muslim_population"] / hh_df["total_households"]).round(3)

    col1, col2 = st.columns([2, 1])

    with col1:
        fig = px.scatter(
            hh_df,
            x="muslim_pct_population",
            y="muslims_per_hh",
            hover_name="geography_name",
            size="muslim_population",
            size_max=40,
            color="muslim_pct_population",
            color_continuous_scale="YlOrRd",
            labels={
                "muslim_pct_population": "Muslim % of population",
                "muslims_per_hh": "Muslims per household (proxy)",
                "muslim_population": "Muslim population",
            },
            title="Muslim concentration vs Muslims per household",
            height=480,
        )
        fig.update_coloraxes(showscale=False)
        st.plotly_chart(fig, use_container_width=True)

    with col2:
        total_hh = int(hh_df["total_households"].sum())
        total_muslim_pop = int(hh_df["muslim_population"].sum())
        national_muslims_per_hh = hh_df["muslim_population"].sum() / hh_df["total_households"].sum()
        st.metric("Total households (E&W)", f"{total_hh:,}")
        st.metric("Total Muslim population (E&W)", f"{total_muslim_pop:,}")
        st.metric("Muslims per household (national avg)", f"{national_muslims_per_hh:.2f}")
        st.caption("Muslim household counts need RM dataset — see Tenure section below.")

        st.markdown("---")
        st.markdown("**Top 5 by Muslim population**")
        top5 = hh_df.nlargest(5, "muslim_population")[["geography_name", "muslim_population", "total_households"]]
        top5.columns = ["LA", "Muslim pop", "Total HH"]
        st.dataframe(top5, use_container_width=True, hide_index=True)

    st.divider()

    # ── Accommodation type breakdown (RM117) ───────────────────────────────
    st.subheader("Accommodation Type — Muslim residents vs national average")

    accom_path = DATA_DIR / "rm117_muslim_accommodation.csv"
    if accom_path.exists():
        accom_df = pd.read_csv(accom_path)
        accom_merged = df.merge(accom_df, on="geography_code", how="inner")

        accom_cols = {
            "muslim_detached":      "Detached",
            "muslim_semi_detached": "Semi-detached",
            "muslim_terraced":      "Terraced",
            "muslim_flat":          "Flat / apartment",
        }

        # National totals
        muslim_totals = {label: accom_merged[col].sum() for col, label in accom_cols.items()}
        muslim_grand  = sum(muslim_totals.values())
        national_totals = {label: accom_merged[col].sum() for col, label in accom_cols.items()}

        # Also get national all-religion totals from RM117 "Total" section via master
        # We use muslim_population as base — show Muslim % per type vs overall national %
        # For national average we use total_population denominator approximation
        # (RM117 Total section not loaded separately; use Muslim share as relative metric)

        chart_data = pd.DataFrame({
            "Accommodation": list(accom_cols.values()),
            "Muslim residents": [muslim_totals[l] for l in accom_cols.values()],
            "Muslim %": [
                100 * muslim_totals[l] / muslim_grand if muslim_grand else 0
                for l in accom_cols.values()
            ],
        })

        col1, col2 = st.columns([2, 1])
        with col1:
            fig = px.bar(
                chart_data,
                x="Muslim %",
                y="Accommodation",
                orientation="h",
                text=chart_data["Muslim %"].map(lambda v: f"{v:.1f}%"),
                color="Accommodation",
                color_discrete_sequence=px.colors.qualitative.Set2,
                labels={"Muslim %": "% of Muslim residents", "Accommodation": ""},
                title="Where do Muslims live? (accommodation type breakdown)",
                height=320,
            )
            fig.update_traces(textposition="outside")
            fig.update_layout(showlegend=False)
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            st.markdown("**National Muslim totals**")
            for label, count in muslim_totals.items():
                st.metric(label, f"{count:,}")

        st.divider()

        # Per-LA breakdown
        st.subheader("Accommodation type by local authority")
        la_options = sorted(accom_merged["geography_name"].tolist())
        selected_la = st.selectbox("Select local authority", la_options, key="accom_la_select")
        la_row = accom_merged[accom_merged["geography_name"] == selected_la].iloc[0]

        la_data = pd.DataFrame({
            "Accommodation": list(accom_cols.values()),
            "Count": [la_row[col] for col in accom_cols],
        })
        la_data["Pct"] = 100 * la_data["Count"] / la_data["Count"].sum()

        fig2 = px.bar(
            la_data,
            x="Pct",
            y="Accommodation",
            orientation="h",
            text=la_data["Pct"].map(lambda v: f"{v:.1f}%"),
            color="Accommodation",
            color_discrete_sequence=px.colors.qualitative.Set2,
            labels={"Pct": "% of Muslim residents in this LA", "Accommodation": ""},
            title=f"Muslim accommodation type — {selected_la}",
            height=300,
        )
        fig2.update_traces(textposition="outside")
        fig2.update_layout(showlegend=False)
        st.plotly_chart(fig2, use_container_width=True)

    else:
        st.info("Accommodation type data not yet processed. Run `python3 pipeline.py` to generate it.")

    st.divider()

    # ── IMD enrichment (loads from imd_processed.csv if pipeline has run) ──
    st.subheader("Deprivation Enrichment (IMD 2019)")
    imd_processed = DATA_DIR / "imd_processed.csv"
    imd_raw = DATA_DIR / "imd_la.xlsx"
    if imd_processed.exists():
        imd_df = pd.read_csv(imd_processed)
        merged = df.merge(imd_df[["geography_code", "imd_score"]], on="geography_code", how="inner")
        if not merged.empty and "imd_score" in merged.columns:
            fig3 = px.scatter(
                merged,
                x="imd_score",
                y="muslim_pct_population",
                hover_name="geography_name",
                size="muslim_population",
                size_max=40,
                labels={
                    "imd_score": "IMD Average Score (higher = more deprived)",
                    "muslim_pct_population": "Muslim % of population",
                },
                title="Muslim concentration vs Deprivation (IMD 2019)",
                height=420,
            )
            st.plotly_chart(fig3, use_container_width=True)
    elif imd_raw.exists():
        st.info("IMD file found — run `python3 pipeline.py` to process it, then restart the app.")
    else:
        st.info(
            "IMD data not downloaded yet. To add deprivation enrichment:\n\n"
            "1. Go to [GOV.UK English Indices of Deprivation 2019]"
            "(https://www.gov.uk/government/statistics/english-indices-of-deprivation-2019)\n"
            "2. Download **File 10: local authority district summaries** (Excel)\n"
            "3. Save as `data/imd_la.xlsx`\n"
            "4. Run `python3 pipeline.py` then restart the app."
        )


# ══════════════════════════════════════════════════════════════════════════════
# PAGE 5 — Export
# ══════════════════════════════════════════════════════════════════════════════

elif page == "Data Download":
    st.title("Data Download")

    st.subheader("Master CSV (one row per local authority)")
    st.dataframe(df, use_container_width=True, hide_index=True)

    csv_bytes = df.to_csv(index=False).encode()
    st.download_button(
        label="Download master_muslim_la.csv",
        data=csv_bytes,
        file_name="master_muslim_la.csv",
        mime="text/csv",
    )

    st.divider()
    st.markdown("""
### Tableau Public

1. Click **Download master_muslim_la.csv** above
2. Open Tableau Public Desktop → Connect to a CSV
3. Load the file — geography_code is the join key for spatial layers
4. For the choropleth: use the geography_code with a UK LA spatial file

Alternatively, export directly from the pipeline:
```bash
python pipeline.py   # regenerates data/master_muslim_la.csv
```
""")
