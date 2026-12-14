"""Fit the demo model and save it as plain JSON (no pickle), with its
cross-validated performance. Run from the project root:
    .venv/Scripts/python.exe app/train_model.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import RepeatedStratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
pat = pd.read_csv(ROOT / "data" / "patients.csv")

FEATS = ["b_male", "b_job_intermediate", "b_job_heavy", "b_fam_hist", "b_age",
         "b_dm_years", "b_bmi", "b_calories", "b_diet", "b_oral_med", "b_insulin",
         "b_htn", "b_heart_dis", "b_sleep_ok", "b_water_ok", "b_smoke",
         "b_zarda_betel", "b_walk", "b_urinate_ok", "b_uti", "b_painkiller"]
C = 0.05  # chosen by CV for calibration slope ~1 (see README)
X, y = pat[FEATS].astype(float), pat["event"].to_numpy()


def make():
    return make_pipeline(StandardScaler(), LogisticRegression(C=C, max_iter=5000))


# internal validation: 5-fold CV repeated 10 times
cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=10, random_state=2026)
aucs, briers, slopes = [], [], []
oof = np.zeros((10, len(y)))
for k, (tr, te) in enumerate(cv.split(X, y)):
    p = make().fit(X.iloc[tr], y[tr]).predict_proba(X.iloc[te])[:, 1]
    oof[k // 5, te] = p
for r in range(10):
    p = np.clip(oof[r], 1e-6, 1 - 1e-6)
    lp = np.log(p / (1 - p))
    aucs.append(roc_auc_score(y, p))
    briers.append(brier_score_loss(y, p))
    slopes.append(sm.GLM(y, sm.add_constant(lp), family=sm.families.Binomial()).fit().params[1])

m = make().fit(X, y)
sc, lr = m.named_steps["standardscaler"], m.named_steps["logisticregression"]
info = {
    "features": FEATS,
    "mean": sc.mean_.tolist(),
    "scale": sc.scale_.tolist(),
    "coef": lr.coef_[0].tolist(),
    "intercept": float(lr.intercept_[0]),
    "C": C,
    "n_patients": int(len(y)),
    "n_events": int(y.sum()),
    "prevalence": float(y.mean()),
    "cv": {"scheme": "5-fold stratified CV repeated 10 times",
           "AUC": float(np.mean(aucs)), "AUC_sd": float(np.std(aucs)),
           "Brier": float(np.mean(briers)), "calibration_slope": float(np.mean(slopes))},
}
(Path(__file__).parent / "model.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
print(json.dumps(info["cv"], indent=1))
