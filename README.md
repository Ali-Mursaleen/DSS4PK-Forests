# Forest Decision-Support & Simulation (Pakistan)

This project provides a lightweight, data-driven simulation and an interactive decision-support app that projects forest area and emissions under different planting and fire-management strategies for Pakistan (3–5 year projections by default).

---

## What is included
- **Simulation engine**: `modules/simulation.py` — modular, stochastic Monte Carlo simulator for forest-area dynamics (baseline loss, fire-driven loss, planting gains).
- **Notebook**: `notebooks/simulation_dss_pakistan.ipynb` — EDA, default parameter selection from the datasets, scenario definitions and example runs.
- **Interactive app**: `app.py` — Streamlit app with full UI to configure scenarios, run simulations, visualize results and an animated map of planting/loss events.
- **Species catalog**: `data/species_catalog.csv` — default species types; editable in-app (session-only edits by default).
- **Scripts**: `scripts/setup_and_run.sh` (one-command setup + run), `scripts/run_app.sh` (start app).
- **Data**: `data/cleaned_tree_cover_loss_annual.csv`, `data/cleaned_fire_alerts_weekly.csv`, plus generated outputs in-app (explicit export optional).

---

## Default parameter choices (data-driven)
These defaults are automatically computed from the recent Pakistan rows in the dataset and used across the notebook and app:
- Initial forest area: median annual loss × 100 (≈ **19,130 ha**) — pragmatic default when total forest area is not supplied
- Baseline (non-fire) loss: recent_mean_loss × 0.7
- Annual fire rate: mean annual fires (≈ **1,540 fires/year**) 
- Avg loss per fire: ≈ **0.0535 ha / fire**
- Planting presets: **Low = 95 ha/yr**, **Med = 191 ha/yr**, **High = 573 ha/yr**
- Survival rates: native = **0.7**, non-native = **0.5**, manmade = **0.45**
- Fire management effectiveness presets: none = **0.0**, medium = **0.3**, high = **0.6**
- Extreme fire events: **5%** annual probability; severity modeled by a lognormal multiplier (mean ≈ 3×)

Notes: All defaults are editable in the app and notebook to let you explore sensitivity and alternative assumptions.

---

## Quick start (one command)
1. From the project root run:

```bash
./scripts/setup_and_run.sh
```

This will: create a virtualenv at `.venv` (if missing), install required packages from `requirements.txt`, and launch the Streamlit app at `http://localhost:8501` in the background.

If you prefer to run manually:
- Create/activate a Python virtualenv, install `requirements.txt`, and run:

```bash
PYTHONPATH=. ./.venv/bin/streamlit run app.py
```

---

## Using the Streamlit app (UI & UX)
- **Sidebar controls**: projection horizon (1–10 years), Monte Carlo runs, planting units (ha or trees), planting preset (Low/Med/High/Custom), species selector, location (Natural / Manmade), fire management slider (0–1), initial forest area override.
- **Species editor**: available in the sidebar as an in-app editor — add or remove species for the session (changes are stored in session only and not auto-exported unless you explicitly choose to save).
- **Scenario management**: save named scenarios and run them; results are kept in session state. The app does **not** auto-write files to disk unless you explicitly choose to export a saved scenario (checkbox per scenario) to prevent accidental writes.
- **Visual outputs**:
  - Time-series (mean and 10–90% band) of forest area
  - DSS summary table and KPIs (mean final area, quantiles, estimated emissions)
  - **Animated map** (pydeck) showing planting (green) and loss (red) dots appearing by year — illustrative placement by default, with controls for hectares-per-dot and dot scale
- **Download**: results can be downloaded explicitly from the UI as CSV for the last run or exported per-scenario when you choose to do so.

---

## Spatial realism & map notes
- The map animation currently places synthetic points randomly within an approximate Pakistan bounding box. If you want more realistic placement I can add:
  - province-level placement (requires province geometry or a mapping to provinces), or
  - land-cover / forest suitability masks so plantings are placed only in suitable locations.

Ask me which spatial source you prefer and I’ll integrate it.

---

## Extending the project
Suggestions and planned improvements:
- Add cost-effectiveness metrics (cost/ha planted, maintenance) and ROI/KPIs
- Add province-level or coordinate-level inputs and real planting sites
- Add export of map animations (MP4 / GIF) for presentations (explicit action)
- Add tests, a Dockerfile and a simple CI for reproducible deploys

---

## Troubleshooting
- If the app is not reachable after running `setup_and_run.sh`, check running processes: `pgrep -af streamlit` and view logs in the terminal where the script was run.
- To stop the app: `pkill -f streamlit` or kill the process returned by `pgrep`.

---

## Contact or next actions
Tell me which improvements you want next (e.g., realistic spatial placement, cost model, animated export, Dockerfile) and I’ll add it to the implementation plan and proceed.

Thank you — you can now run the app at `http://localhost:8501` and explore scenarios interactively.