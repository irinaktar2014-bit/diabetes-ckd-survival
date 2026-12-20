# Time to CKD in people with diabetes, and the impact of data leakage on prediction models

Analysis code and a research demo app for a study of the BIRDEM longitudinal
diabetes–CKD dataset (400 patients, 10 annual records each), Dhaka, Bangladesh.

**Live demo:** https://diabetes-ckd-survival-dmz4umtexygdubbeef4asy.streamlit.app/

> **The demo app is for research illustration only and is not for clinical use.**

## Key findings

- About 25% of patients had CKD recorded by 10 years of diabetes and 73% by 20 years (case-enriched sample; not population risk).
- Insulin use in the previous year (HR 2.20, 95% CI 1.53–3.14) and weight gain (HR 1.11 per kg) were followed by a higher hazard of CKD.
- Splitting yearly records at random inflated a random forest's AUC from 0.71 to 0.93 (data leakage); evaluated correctly, seven models reached AUC 0.71–0.75 and none beat logistic regression.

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

Outputs are written to `results/tables` and `results/figures`.

### Reproduce

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt      # Windows; use .venv/bin on macOS/Linux
.venv/Scripts/python scripts/01_prepare_data.py
.venv/Scripts/python scripts/02_table1_km_cox.py
.venv/Scripts/python scripts/03_time_varying.py
.venv/Scripts/python scripts/04_ml.py              # about 20 minutes
```

Python 3.13; package versions in `requirements.txt`.

## Demo app

`app/streamlit_app.py` shows the main findings, the effect of data leakage, and a model
explorer based on penalised logistic regression (`app/model.json`, created by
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
