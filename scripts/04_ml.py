"""Step 4: machine-learning analyses (secondary analysis; TRIPOD+AI).

Part A, leakage demonstration (row-level task, as in earlier studies):
  predict the CKD label of each yearly record from that record's columns.
  A1 random 80/20 split of records (same patient in train and test), 10 repeats
  A2 patient-grouped 5-fold CV (StratifiedGroupKFold), 10 repeats
  A3 as A2, without the columns averaged over all 10 years
     (avg_age, avg_weight_kg, bmi_supplied)
  Random forest, 300 trees.

Part B, patient-level prediction with nested cross-validation:
  one row per patient, predictors from the first record only,
  outcome = CKD recorded by the end of follow-up.
  Outer: 5-fold stratified CV repeated twice (10 outer folds).
  Inner: randomised search over 30 configurations, 5-fold CV, AUC.
  Measures per outer fold: accuracy, balanced accuracy, AUC, sensitivity, F1, Brier;
  calibration intercept and slope on pooled out-of-fold predictions per repeat.

Outputs: results/tables/ml_leakage.csv, ml_nested_cv.csv;
         results/figures/fig3_leakage.png, fig4_calibration.png
"""
from pathlib import Path
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import loguniform, randint, uniform
from sklearn.base import clone
from sklearn.ensemble import (ExtraTreesClassifier, GradientBoostingClassifier,
                              HistGradientBoostingClassifier, RandomForestClassifier)
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, balanced_accuracy_score, brier_score_loss,
                             f1_score, recall_score, roc_auc_score)
from sklearn.model_selection import (RandomizedSearchCV, RepeatedStratifiedKFold,
                                     StratifiedGroupKFold, StratifiedKFold,
                                     train_test_split)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from xgboost import XGBClassifier

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
TAB = ROOT / "results" / "tables"
FIG = ROOT / "results" / "figures"
SEED = 2026
N_ITER = 30

long = pd.read_csv(ROOT / "data" / "long.csv")
pat = pd.read_csv(ROOT / "data" / "patients.csv")

# ---------------------------------------------------------------- Part A
ROW_FEATS = ["male", "job", "fam_hist", "height_cm", "dm_years", "age", "avg_age",
             "weight_kg", "avg_weight_kg", "bmi_supplied", "diet", "oral_med", "insulin",
             "htn", "heart_dis", "sleep_ok", "water_ok", "smoke", "zarda_betel", "walk",
             "urinate_ok", "uti", "painkiller", "calories"]
AVERAGED = ["avg_age", "avg_weight_kg", "bmi_supplied"]
SCEN = {"A1": "Random 80/20 split of records",
        "A2": "Patient-grouped 5-fold CV",
        "A3": "Patient-grouped 5-fold CV, averaged columns removed"}


def leakage_demo(n_rep: int = 10) -> pd.DataFrame:
    y, groups = long["ckd"].to_numpy(), long["pid"].to_numpy()
    rf = RandomForestClassifier(n_estimators=300, n_jobs=-1, random_state=SEED)
    no_avg = [f for f in ROW_FEATS if f not in AVERAGED]
    rows = []

    def score(tr, te, feats, key, r):
        m = clone(rf).fit(long.iloc[tr][feats], y[tr])
        pr = m.predict_proba(long.iloc[te][feats])[:, 1]
        rows.append({"scenario": key, "repeat": r, "AUC": roc_auc_score(y[te], pr),
                     "accuracy": accuracy_score(y[te], pr >= 0.5),
                     "balanced_accuracy": balanced_accuracy_score(y[te], pr >= 0.5)})

    for r in range(n_rep):
        tr, te = train_test_split(np.arange(len(long)), test_size=0.2, stratify=y,
                                  random_state=SEED + r)
        score(tr, te, ROW_FEATS, "A1", r)
        cv = StratifiedGroupKFold(5, shuffle=True, random_state=SEED + r)
        for tr, te in cv.split(long, y, groups):
            score(tr, te, ROW_FEATS, "A2", r)
            score(tr, te, no_avg, "A3", r)
    res = pd.DataFrame(rows)
    summ = (res.groupby("scenario")
               .agg(AUC_mean=("AUC", "mean"), AUC_sd=("AUC", "std"),
                    acc_mean=("accuracy", "mean"), acc_sd=("accuracy", "std"),
                    bacc_mean=("balanced_accuracy", "mean"),
                    bacc_sd=("balanced_accuracy", "std"), n_evaluations=("AUC", "size"))
               .round(3).reset_index())
    summ.insert(1, "description", summ.scenario.map(SCEN))
    summ.to_csv(TAB / "ml_leakage.csv", index=False)
    print("\n== Part A: leakage demonstration (random forest) ==")
    print(summ.to_string(index=False))

    fig, ax = plt.subplots(figsize=(7.5, 3.5))
    keys = ["A3", "A2", "A1"]
    ax.boxplot([res.loc[res.scenario == k, "AUC"] for k in keys], vert=False,
               tick_labels=["Patient-grouped CV,\naveraged columns removed",
                            "Patient-grouped CV", "Random split of records"])
    ax.axvline(0.5, ls="--", c="grey")
    ax.set_xlabel("Test AUC")
    ax.set_xlim(0.4, 1.01)
    fig.tight_layout()
    fig.savefig(FIG / "fig3_leakage.png", dpi=300)
    plt.close(fig)
    return summ


# ---------------------------------------------------------------- Part B
PAT_FEATS = ["b_male", "b_job_intermediate", "b_job_heavy", "b_fam_hist", "b_age",
             "b_dm_years", "b_bmi", "b_calories", "b_diet", "b_oral_med", "b_insulin",
             "b_htn", "b_heart_dis", "b_sleep_ok", "b_water_ok", "b_smoke",
             "b_zarda_betel", "b_walk", "b_urinate_ok", "b_uti", "b_painkiller"]


def models() -> dict:
    s = SEED
    trees = {"n_estimators": randint(100, 600), "max_depth": [2, 3, 4, 6, 8, None],
             "min_samples_leaf": randint(1, 20), "max_features": ["sqrt", 0.5, 1.0]}
    return {
        "Logistic regression": (
            make_pipeline(StandardScaler(), LogisticRegression(max_iter=5000)),
            {"logisticregression__C": loguniform(1e-3, 1e2)}),
        "SVM (RBF)": (
            make_pipeline(StandardScaler(), SVC(probability=True, random_state=s)),
            {"svc__C": loguniform(1e-2, 1e2), "svc__gamma": loguniform(1e-4, 1e0)}),
        "Random forest": (RandomForestClassifier(random_state=s, n_jobs=1), trees),
        "Extra trees": (ExtraTreesClassifier(random_state=s, n_jobs=1), trees),
        "Gradient boosting": (
            GradientBoostingClassifier(random_state=s),
            {"n_estimators": randint(50, 400), "max_depth": randint(1, 5),
             "learning_rate": loguniform(1e-2, 3e-1), "subsample": uniform(0.6, 0.4),
             "min_samples_leaf": randint(1, 20)}),
        "Hist. gradient boosting": (
            HistGradientBoostingClassifier(random_state=s),
            {"max_depth": [2, 3, 4, None], "learning_rate": loguniform(1e-2, 3e-1),
             "max_iter": randint(50, 400), "min_samples_leaf": randint(5, 40),
             "l2_regularization": loguniform(1e-4, 1e1)}),
        "XGBoost": (
            XGBClassifier(random_state=s, n_jobs=1, eval_metric="logloss", verbosity=0),
            {"n_estimators": randint(50, 400), "max_depth": randint(1, 6),
             "learning_rate": loguniform(1e-2, 3e-1), "subsample": uniform(0.6, 0.4),
             "colsample_bytree": uniform(0.5, 0.5), "min_child_weight": randint(1, 10),
             "reg_lambda": loguniform(1e-2, 1e1)}),
    }


def calib(y: np.ndarray, p: np.ndarray) -> tuple[float, float]:
    """Calibration intercept (slope fixed at 1) and calibration slope."""
    p = np.clip(p, 1e-6, 1 - 1e-6)
    lp = np.log(p / (1 - p))
    slope = sm.GLM(y, sm.add_constant(lp), family=sm.families.Binomial()).fit().params[1]
    icpt = sm.GLM(y, np.ones_like(lp), family=sm.families.Binomial(), offset=lp).fit().params[0]
    return icpt, slope


def nested_cv(n_rep: int = 2) -> tuple[pd.DataFrame, dict]:
    X, y = pat[PAT_FEATS], pat["event"].to_numpy()
    outer = RepeatedStratifiedKFold(n_splits=5, n_repeats=n_rep, random_state=SEED)
    inner = StratifiedKFold(5, shuffle=True, random_state=SEED)
    fold_rows, cal_rows, oof_store = [], [], {}
    for name, (est, dist) in models().items():
        oof = np.zeros((n_rep, len(y)))
        for k, (tr, te) in enumerate(outer.split(X, y)):
            rs = RandomizedSearchCV(est, dist, n_iter=N_ITER, scoring="roc_auc", cv=inner,
                                    random_state=SEED + k, n_jobs=-1)
            rs.fit(X.iloc[tr], y[tr])
            pr = rs.predict_proba(X.iloc[te])[:, 1]
            oof[k // 5, te] = pr
            yh = pr >= 0.5
            fold_rows.append({"model": name, "fold": k,
                              "accuracy": accuracy_score(y[te], yh),
                              "balanced_accuracy": balanced_accuracy_score(y[te], yh),
                              "AUC": roc_auc_score(y[te], pr),
                              "sensitivity": recall_score(y[te], yh),
                              "F1": f1_score(y[te], yh),
                              "Brier": brier_score_loss(y[te], pr)})
        for r in range(n_rep):
            ci, cs = calib(y, oof[r])
            cal_rows.append({"model": name, "calib_intercept": ci, "calib_slope": cs})
        oof_store[name] = oof.mean(axis=0)
        print(f"  done: {name}")
    f = pd.DataFrame(fold_rows)
    metrics = ["accuracy", "balanced_accuracy", "AUC", "sensitivity", "F1", "Brier"]
    summ = f.groupby("model", sort=False)[metrics].agg(["mean", "std"])
    summ.columns = [f"{m}_{s}" for m, s in summ.columns]
    cal = pd.DataFrame(cal_rows).groupby("model", sort=False).mean()
    summ = summ.join(cal).round(3).reset_index()
    summ.to_csv(TAB / "ml_nested_cv.csv", index=False)
    print(f"\nMajority-class accuracy: {max(y.mean(), 1 - y.mean()):.3f}; "
          f"reference Brier (prevalence {y.mean():.3f}): {y.mean() * (1 - y.mean()):.3f}")
    print(summ.to_string(index=False))
    return summ, oof_store


def calib_plot(y: np.ndarray, oof: dict, names: list[str]) -> None:
    fig, ax = plt.subplots(figsize=(5, 5))
    ax.plot([0, 1], [0, 1], ls="--", c="grey", label="Ideal")
    for n in names:
        p = oof[n]
        bins = pd.qcut(p, 10, labels=False, duplicates="drop")
        d = pd.DataFrame({"p": p, "y": y, "b": bins}).groupby("b").mean()
        ax.plot(d.p, d.y, marker="o", label=n)
    ax.set_xlabel("Predicted probability (deciles)")
    ax.set_ylabel("Observed proportion with CKD")
    ax.set_xlim(0, 1); ax.set_ylim(0, 1)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(FIG / "fig4_calibration.png", dpi=300)
    plt.close(fig)


if __name__ == "__main__":
    leakage_demo()
    print("\n== Part B: nested CV, one row per patient, first-record predictors ==")
    summ, oof = nested_cv()
    ranked = summ.sort_values("AUC_mean", ascending=False).model.tolist()
    show = ["Logistic regression"] + [m for m in ranked if m != "Logistic regression"][:1]
    calib_plot(pat["event"].to_numpy(), oof, show)
