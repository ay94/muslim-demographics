# Streamlit Deployment Guide

## How it works

Streamlit Cloud hosts your app on their servers and connects it to your GitHub repo.
When someone visits the public URL, the app runs on Streamlit's servers — not your laptop.
Your laptop can be off and the app stays live.

All the data files (CSVs, GeoJSON) are committed to the repo, so the app starts up
immediately with all data ready. No pipeline needs to run on the server.

If you update the code and push to GitHub, Streamlit Cloud detects the change and
redeploys automatically within a minute or two.

---

## One-time setup steps

### Step 1 — Create the GitHub repo

1. Go to github.com and sign in
2. Click the **+** icon (top right) → **New repository**
3. Name it: `muslim-demographics`
4. Set visibility to **Public**
5. Leave everything else unticked (no README, no .gitignore)
6. Click **Create repository**

### Step 2 — Push code to GitHub

Run these two commands in your terminal (replace `ay94` with your GitHub username):

```bash
git remote add origin https://github.com/ay94/muslim-demographics.git
git push -u origin main
```

You may be asked to log in to GitHub. If so, use your GitHub username and a
personal access token (not your password). To create a token:
- GitHub → Settings → Developer settings → Personal access tokens → Generate new token
- Tick the `repo` scope → Generate → copy the token → paste it as your password

### Step 3 — Deploy on Streamlit Cloud

1. Go to **share.streamlit.io**
2. Sign in with your GitHub account
3. Click **New app**
4. Fill in:
   - **Repository:** `ay94/muslim-demographics`
   - **Branch:** `main`
   - **Main file path:** `app_national.py`
5. Click **Deploy**

Streamlit will install packages from `requirements.txt` and launch the app.
This takes about 2 minutes on first deploy.

You will get a public URL like:
```
https://ay94-muslim-demographics-app-national-xxxxx.streamlit.app
```

Share this URL with anyone — no login required to view.

---

## Updating the app after deployment

Every time you make a change locally:

```bash
git add <changed files>
git commit -m "description of change"
git push
```

Streamlit Cloud detects the push and redeploys automatically.

---

## Important notes

- **Data files are in the repo** — the app reads from committed CSVs, not from a live pipeline run.
  If you add new data (e.g. download a new Nomis file and run pipeline.py), you must commit
  the updated processed CSVs and push for the live app to reflect the change.

- **ONS API calls** — the religion chart and age pyramid in the LA Explorer fetch live data
  from the ONS Beta API. These go out from Streamlit's servers. If ONS's API is slow or down,
  those two charts won't load, but all other pages work fine from the committed CSVs.

- **Free tier** — one public app, always on, no cost. That's all you need here.

---

## File structure committed to GitHub

```
muslim-demographics/
├── app_national.py          # Main Streamlit app — this is what Streamlit runs
├── pipeline.py              # Data processing pipeline (run locally, not on server)
├── data_fetch.py            # ONS API helper
├── data_merge.py            # Data parsing helper
├── requirements.txt         # Python packages Streamlit installs automatically
├── .gitignore               # Excludes venv/, __pycache__, .DS_Store
└── data/
    ├── master_muslim_la.csv         # 318 LAs — core dataset
    ├── master_muslim_msoa.csv       # 7,264 MSOAs — neighbourhood dropdown
    ├── la_boundaries.geojson        # Map boundary shapes
    ├── imd_processed.csv            # Deprivation scores
    ├── rm031_muslim_ethnicity.csv   # Muslim population by ethnic group
    ├── rm117_muslim_accommodation.csv  # Muslim population by accommodation type
    ├── ts030_religion_la.csv        # Raw Nomis download — TS030 LA level
    ├── ts030_religion_msoa.csv      # Raw Nomis download — TS030 MSOA level
    ├── ts075_religion_hh_la.csv     # Raw Nomis download — TS075 households
    ├── rm031_ethnicity_religion_la.csv  # Raw Nomis download — RM031
    ├── rm061_religion_hrp_la.csv    # Raw Nomis download — RM061
    ├── rm117_religion_accommodation_la.csv  # Raw Nomis download — RM117
    └── imd_la.xlsx                  # Raw IMD download from GOV.UK
```
