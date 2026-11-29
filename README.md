# PlayCurve

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?style=flat-square&logo=streamlit&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?style=flat-square&logo=scikitlearn&logoColor=white)
![pandas](https://img.shields.io/badge/pandas-150458?style=flat-square&logo=pandas&logoColor=white)
![CI](https://github.com/1mdan/playcurve/actions/workflows/ci.yml/badge.svg)

**Do Steam games keep their audience after launch, and can we tell early?**

PlayCurve collects the monthly player history of ~435 Steam games, studies how audiences decay after release, and serves a Streamlit data story with an interactive per-game lookup and a simple, explainable early-warning model.

![PlayCurve: overview](docs/hero.png)

## Key findings

| # | Finding | Evidence |
|---|---|---|
| 1 | **Most of the audience is lost early.** The median game keeps only ~23% of its month-1 average online by month 4; most of the drop happens in the first 2-3 months. | Median across 337 games with a captured launch. The curve is a per-month median across games, not the trajectory of one game. |
| 2 | **Free-to-play games hold their audience far better.** Median share of month-1 players still online in month 4: **0.61** vs **0.21** for paid games. | Bootstrap 95% CI 0.47-0.82 vs 0.19-0.23; n = 46 vs 291. The free group is small, so exact percentages are approximate. |
| 3 | **Genre matters little compared to price.** Among paid games, median month-4 retention ranges from 0.16 (RPG) to 0.25 (Casual). | Confidence intervals mostly overlap, so most genre differences are not established. |
| 4 | **A 1.0 release works as a "second launch".** For games whose history starts long before the release date (likely Early Access), online players in the release month were a median **3x** higher than the month before. | 98 games; online grew in 95% of them. The Early Access flag is inferred from the date gap, not observed directly. |
| 5 | **Month-2 retention is the key early signal.** One feature (month-2 / month-1 online) ranks surviving games with ROC AUC 0.89 in cross-validation. | A compact logistic regression reaches 0.90 in CV and 0.87 on a temporal hold-out (train: releases before 2024, test: 2024+, n = 74), which is **not distinguishable from the single-feature rule** (0.86). Launch-month data alone gives AUC of about 0.73-0.79. |

![Early retention vs month-4 retention](docs/retention_scatter.png)

Feature engineering note: log-transforming the heavy-tailed ratio features lifted logistic regression from AUC 0.80 to 0.90 with no new information.

### What this could mean for a publisher or live-ops team
- Watch month-2 retention: it is the earliest reliable warning that a launch will not hold its audience.
- For Early Access titles, plan marketing and server capacity around the 1.0 release as a second launch.
- Do not expect genre alone to explain retention.

These are hypotheses from observational data on a biased sample (see Limitations), not causal claims.

## Interactive lookup

The last section of the app lets you pick any game from the dataset and see its online curve, the model's survival probability, what actually happened, and how it compares with the cohort median. Early Access games are flagged, and their outcome is replaced by the 1.0 uplift.

![Game lookup](docs/game.png)

## How it works

```mermaid
flowchart LR
    S1["SteamSpy<br/>game list"] --> C["collector/<br/>(resumable stages)"]
    S2["Steam Store API<br/>release date, genres"] --> C
    S3["SteamCharts<br/>monthly player history"] --> C
    C --> DB[("SQLite<br/>data/playcurve.db")]
    DB --> N["notebooks/<br/>EDA, features, model"]
    N --> M["model/survival_lr.joblib"]
    DB --> SV["app/<br/>service layer"]
    M --> SV
    SV --> UI["Streamlit app<br/>streamlit_app.py"]
```

**Dataset.** 1,219 candidate games from SteamSpy (`appid >= 1,000,000` as a rough proxy for newer titles) -> 442 are games released between 2019-01 and 2026-06 -> 435 have SteamCharts history (23,525 monthly rows).

**Cohorts.** 337 games whose history starts within 0-2 months of the release date ("clean launches") are used for the model. The other 98 games, whose history starts much earlier, are analysed separately as the Early Access / 1.0 uplift.

**Target.** A game "survives" if, in month 4, it keeps at least 25% of its month-1 average online (46% of the clean-launch cohort).

**Features (computed only from the first two months).** `log_ret1` (month-2 / month-1 online), `log_avg0` (launch size), `log_peak_ratio0` (spikiness), `is_free`.

**Validation.** Repeated stratified 5-fold cross-validation (5 repeats), a temporal hold-out, and simple baselines (a single-feature rule). Columns that summarise the whole future (owners, review totals) are excluded to avoid data leakage. The feature code lives in `app/features.py` and is covered by unit tests, including a check that the saved model expects exactly the features the code produces, to prevent train/serve skew.

## Limitations

- **Selection bias.** The game list is sorted by lifetime owners, and only games tracked by SteamCharts are included, so popular and surviving games are over-represented. The share of games that kept their audience dropped from 0.50 (train) to 0.31 (test), consistent with this effect, but the cause was not verified.
- **Price is the current price** (SteamSpy snapshot), not the launch price.
- **"First month" is the first month in the data,** which may be a partial month. Early Access games are flagged as unreliable.
- **Small free-to-play group** (n = 46).
- Retention is relative to month 1, so very large launches look worse by construction.
- Data comes from third-party sources (SteamSpy, SteamCharts) and Steam's public store API. This project is not affiliated with Valve, and the collected data is not redistributed in this repository.

## Quick start

```bash
git clone https://github.com/1mdan/playcurve.git
cd playcurve
python -m venv .venv
# Windows: .venv\Scripts\Activate.ps1   |   Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

**1. Collect the data** (about 2 hours in total; every stage is resumable and can be interrupted with Ctrl+C). SteamSpy allows one `all` request per minute and sometimes returns "Too many connections"; in that case rerun with `--start N`.

```bash
python -m collector.collect games --pages 6
python -m collector.collect details
python -m collector.collect history
python -m collector.collect status
```

**2. (Optional) Reproduce the analysis:** `notebooks/01_eda.ipynb` and `notebooks/02_model.ipynb` (the second one regenerates `model/survival_lr.joblib`).

**3. Run the app:**

```bash
streamlit run streamlit_app.py
```

Open http://localhost:8501. The app needs the SQLite database created in step 1; the database is not included in the repository.

**Tests:**

```bash
pytest -v
```

CI (GitHub Actions) runs `ruff` and `pytest` on every push.

## Project structure

```text
playcurve/
├── collector/          # data collection: SteamSpy, Steam Store API, SteamCharts -> SQLite
├── app/                # feature engineering and the model/analytics service layer
├── streamlit_app.py    # the Streamlit data story and game lookup
├── .streamlit/         # theme
├── notebooks/          # 01_eda.ipynb, 02_model.ipynb
├── model/              # trained logistic regression
├── tests/              # parsers and feature-engineering tests
├── docs/               # screenshots and figures
└── .github/workflows/  # CI: ruff + pytest
```

## Tech stack

Python, pandas, scikit-learn, Streamlit, Altair, SQLite, httpx, pytest, ruff, GitHub Actions.

## Possible next steps

- Look up any Steam game on demand (live requests) instead of only the collected sample.
- Test whether early review velocity improves the launch-only model.
- Replace the random hold-out comparisons with a rolling-origin validation.

## Data sources and disclaimer

[Steam Store API](https://store.steampowered.com), [SteamCharts](https://steamcharts.com) and [SteamSpy](https://steamspy.com) are used for personal, non-commercial portfolio research. Please check their terms before collecting data yourself. This project is not affiliated with or endorsed by Valve or the data providers.