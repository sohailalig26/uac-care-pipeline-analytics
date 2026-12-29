# UAC Care Pipeline Analytics Dashboard

An interactive Streamlit dashboard and analysis of daily reporting for the
Unaccompanied Alien Children (UAC) program. The project reframes operational
counts as a care pipeline, making handoffs, discharge outcomes, and
backlog-growth patterns easier to inspect.

## Problem statement

Daily CBP and HHS snapshots describe different points in the UAC process, but
volume totals alone do not show how effectively children move through care.
This project compares reporting-day apprehensions, transfers, active custody,
HHS care, and discharges, while making the limitations of snapshot-based
metrics explicit.

## Care-pipeline framing

**CBP apprehension → CBP custody → transfer to HHS care → sponsor discharge**

The stages are operationally related, but the daily dataset does not identify
individual children or link a day's arrivals to that day's exits. Ratios in
this dashboard are descriptive comparisons of aggregate reporting snapshots;
they should not be read as person-level conversion probabilities or as
cohort-based processing times.

## KPI definitions

| KPI | Formula | Interpretation |
| --- | --- | --- |
| Transfer Efficiency Ratio (TER) | Daily children transferred out of CBP custody ÷ daily children in CBP custody; dashboard KPI is the mean of valid daily ratios | Relative CBP transfer activity against the reported CBP custody stock |
| Discharge Effectiveness (DE) | Daily HHS discharges ÷ daily children in HHS care; dashboard KPI is the mean of valid daily ratios | Relative sponsor-discharge activity against the reported HHS care stock |
| Pipeline Throughput | Sum of HHS discharges ÷ sum of CBP apprehensions over the selected period | Aggregate discharge volume relative to aggregate apprehension volume; not a linked cohort rate |
| Net flow | Daily CBP apprehensions − daily HHS discharges | Positive values indicate more arrivals than exits in that observation |
| Backlog-growth day share | Observations with positive net flow ÷ all selected observations × 100 | Share of reported observations with positive net flow |
| Outcome Stability Score | 100 ÷ (1 + coefficient of variation of daily DE) | Descriptive inverse-variability score; unavailable when DE variation cannot be calculated |

Zero or missing denominators are excluded from ratio KPIs rather than treated
as zero.

## Key empirical findings

The bundled source contains **720 valid reporting dates** from January 12,
2023 through December 21, 2025, after removing **450 fully blank rows**.
Comparing the mean of valid daily ratios by calendar year:

| Year | Mean daily TER | Mean daily DE |
| --- | ---: | ---: |
| 2023 | 0.830 | 3.336% |
| 2024 | 0.783 | 2.897% |
| 2025 | 0.460 | 0.898% |

Between 2023 and 2025, mean daily DE fell by about **73%**, and mean daily TER
fell by about **45%**. This points to a pronounced efficiency decline in the
available reporting snapshots; it is not evidence of an individual-level
outcome change or a causal effect.

## Data-quality caveats

- The original CSV has **450 fully blank rows**, which are removed during
  loading.
- Source reporting omits **Saturdays and most Fridays**. Charts therefore show
  reporting observations, not a complete daily census; rolling windows count
  reporting observations rather than calendar days.
- Metrics compare aggregate daily counts and stocks. They do not connect
  individuals across stages, measure a true cohort conversion rate, or provide
  time-to-discharge.
- Uploads must include the six required date, apprehension, custody, transfer,
  HHS-care, and discharge columns. Column labels are normalized, and comma
  separators in numeric values are accepted.

## Project files

```text
.
├── .gitignore
├── HHS_Unaccompanied_Alien_Children_Program.csv
├── README.md
├── requirements.txt
├── tests/
│   └── test_uac_app.py
├── uac_pipeline_dashboard_app.py
└── uac_pipeline_utils.py
```

PDF deliverables can be added at the repository root; the ignore rules do not
exclude PDFs or the source CSV.

## Run locally

Python 3.10 or later is recommended.

```bash
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate
python -m pip install -r requirements.txt
streamlit run uac_pipeline_dashboard_app.py
```

The app loads `HHS_Unaccompanied_Alien_Children_Program.csv` from beside the
dashboard script by default. If that file is unavailable, use **Upload UAC
CSV** in the sidebar. The dashboard can also be deployed with the CSV committed
to the repository or by uploading a compatible file after launch.

Run the automated checks with:

```bash
python -m pytest -v
```

## Streamlit Community Cloud

- **Main file path:** `uac_pipeline_dashboard_app.py`
- **Live app:** [Add the deployed Streamlit Community Cloud URL here](https://your-app-name.streamlit.app)
