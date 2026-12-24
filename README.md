# Time to CKD in people with diabetes, and the impact of data leakage on prediction models

Analysis code and a research demo app for a study of the BIRDEM diabetes–CKD dataset
(400 patients, 10 annual records each), Dhaka, Bangladesh. The record windows were placed
according to the outcome, so the sample is closer to a case-control sample than to a cohort.

**Live demo:** https://diabetes-ckd-survival-dmz4umtexygdubbeef4asy.streamlit.app/

> **The demo app is for research illustration only and is not for clinical use.**

## Key findings

- About 25% of patients (95% CI 21–30%) had CKD recorded by 10 years of diabetes and 50% by 15 years. This describes the case-enriched sample, not population risk.
- Insulin use in the previous year was associated with a higher hazard of CKD (HR 2.20, 95% CI 1.53–3.14), falling to 1.55 (1.07–2.27) after allowing for the pile-up of first CKD records in the final record. The weight-gain association (HR 1.11 per kg) disappeared with year-on-year weight change (HR 0.97, 0.90–1.04). Both findings are tentative; reverse causation is likely for insulin.
- Data leakage had the clearest effect: a random forest reached AUC 0.93 with records split at random, but 0.67 when whole patients were held out and the three ten-year summary variables were removed. With patient-level nested cross-validation, seven models reached AUC 0.72–0.75 and none beat logistic regression.

## Data

Anan A, *et al.* A dataset of demographic and lifestyle risk factors for assessing chronic
kidney disease development in diabetic patients. *Data in Brief* 2026;64:112414.
doi:10.1016/j.dib.2025.112414. Data: Mendeley Data, doi:10.17632/hjkzgbxgv5.2 (CC BY 4.0).
A copy is in `data/DiabeticCKD_dataset.csv`.

## Analyses

| Script | What it does |
|---|---|
| `scripts/01_prepare_data.py` | Renames columns, checks internal consistency, builds person-year and per-patient files |
| `scripts/02_table1_km_cox.py` | Table 1, Kaplan–Meier with delayed entry, log-rank tests, baseline Cox model, proportional-hazards check, sensitivity models |
| `scripts/03_time_varying.py` | Time-varying Cox and discrete-time cloglog models for insulin use and weight change (1-year lag) |
| `scripts/04_ml.py` | Leakage demonstration (record split vs patient-grouped CV) and nested CV of seven models with calibration |
| `scripts/05_results_doc.py`, `06_abstract_discussion_doc.py` | Build manuscript sections from the result tables |
| `scripts/10_revision_tv.py` | Revision: checks of the record-window design, insulin timing and new starts, placebo test, conditional Kendall's tau, split-period Cox model |
| `scripts/11_window_alt.py` | Revision: final-record indicator and visit-band models |
| `scripts/12_ml_revision.py` | Revision: 2×2 leakage design and nested CV tuned on log-loss, with calibration and corrected paired tests |
| `scripts/13_fig1.py`, `14_figs.py` | Revision: figures 1–4 |

Outputs are written to `results/tables` and `results/figures` (first version) and to
`results/revision` and `results/revfig` (revised analyses used in the current manuscript).

### Reproduce

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt      # Windows; use .venv/bin on macOS/Linux
.venv/Scripts/python scripts/01_prepare_data.py
.venv/Scripts/python scripts/02_table1_km_cox.py
.venv/Scripts/python scripts/03_time_varying.py
.venv/Scripts/python scripts/04_ml.py              # about 20 minutes
.venv/Scripts/python scripts/10_revision_tv.py
.venv/Scripts/python scripts/11_window_alt.py
.venv/Scripts/python scripts/13_fig1.py
.venv/Scripts/python scripts/12_ml_revision.py     # about 70 minutes
.venv/Scripts/python scripts/14_figs.py
```

Python 3.13; package versions in `requirements.txt`.

## Demo app

`app/streamlit_app.py` shows the main findings, the effect of data leakage, and a model
explorer based on penalised logistic regression. The explorer shows a relative score
(average patient in the sample = 1.0), not a probability (`app/model.json`, created by
`app/train_model.py`; penalty chosen by cross-validation for a calibration slope near 1).

```bash
.venv/Scripts/streamlit run app/streamlit_app.py
```

The app needs only the packages in `app/requirements.txt`.

## Limitations

The sample is case-enriched (46% developed CKD) and observation windows appear to depend on
the outcome, so absolute risks do not generalise. CKD status lacks eGFR, albuminuria and
staging; HbA1c, blood pressure and medication details are unavailable; no external
validation was performed.

## Author

Irin Aktar, independent researcher. A preprint link will be added here once posted.

## Licence

Code: MIT (see `LICENSE`). Data: CC BY 4.0 (original authors). Citation details in `CITATION.cff`.
