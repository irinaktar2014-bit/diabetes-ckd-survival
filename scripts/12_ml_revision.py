"""Revision: 2x2 leakage design and nested CV tuned on log-loss (5 outer repeats)."""
import importlib.util, sys, json, warnings
from pathlib import Path
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
spec = importlib.util.spec_from_file_location("ml", "scripts/04_ml.py"); ml = importlib.util.module_from_spec(spec); spec.loader.exec_module(ml)
from sklearn.model_selection import RepeatedStratifiedKFold, StratifiedKFold, RandomizedSearchCV, StratifiedGroupKFold, train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.base import clone
from sklearn.metrics import *
OUT = Path("results/revision"); OUT.mkdir(parents=True, exist_ok=True)
long, pat, SEED = ml.long, ml.pat, ml.SEED

# ---- 2x2 leakage: split (random records / whole patients) x variables (all / without 10-year summaries)
y, groups = long["ckd"].to_numpy(), long["pid"].to_numpy()
no_avg = [f for f in ml.ROW_FEATS if f not in ml.AVERAGED]
rf = RandomForestClassifier(n_estimators=300, n_jobs=-1, random_state=SEED)
rows = []
def sc(tr, te, feats, key, r):
    m = clone(rf).fit(long.iloc[tr][feats], y[tr]); pr = m.predict_proba(long.iloc[te][feats])[:, 1]
    rows.append(dict(split=key[0], vars=key[1], repeat=r, AUC=roc_auc_score(y[te], pr)))
for r in range(10):
    # random split: 5-fold over RECORDS (same patient can sit in train and test), matched in size to grouped CV
    from sklearn.model_selection import StratifiedKFold as SKF
    for tr, te in SKF(5, shuffle=True, random_state=SEED + r).split(long, y):
        sc(tr, te, ml.ROW_FEATS, ("Random records", "All variables"), r)
        sc(tr, te, no_avg, ("Random records", "Summary variables removed"), r)
    for tr, te in StratifiedGroupKFold(5, shuffle=True, random_state=SEED + r).split(long, y, groups):
        sc(tr, te, ml.ROW_FEATS, ("Whole patients", "All variables"), r)
        sc(tr, te, no_avg, ("Whole patients", "Summary variables removed"), r)
L = pd.DataFrame(rows); L.to_csv(OUT / "leak2x2_raw.csv", index=False)
S = L.groupby(["split", "vars"]).AUC.agg(["mean", "std"]).round(3); S.to_csv(OUT / "leak2x2.csv"); print(S)

# ---- nested CV tuned on log-loss, 5 outer repeats
NREP = 5
X, yy = pat[ml.PAT_FEATS], pat["event"].to_numpy()
outer = RepeatedStratifiedKFold(n_splits=5, n_repeats=NREP, random_state=SEED)
inner = StratifiedKFold(5, shuffle=True, random_state=SEED)
fold_rows, cal_rows, oof = [], [], {}
for name, (est, dist) in ml.models().items():
    o = np.zeros((NREP, len(yy)))
    for k, (tr, te) in enumerate(outer.split(X, yy)):
        rs = RandomizedSearchCV(est, dist, n_iter=ml.N_ITER, scoring="neg_log_loss", cv=inner, random_state=SEED + k, n_jobs=-1)
        rs.fit(X.iloc[tr], yy[tr]); pr = rs.predict_proba(X.iloc[te])[:, 1]; o[k // 5, te] = pr; yh = pr >= 0.5
        fold_rows.append(dict(model=name, fold=k, accuracy=accuracy_score(yy[te], yh), balanced_accuracy=balanced_accuracy_score(yy[te], yh),
                              AUC=roc_auc_score(yy[te], pr), sensitivity=recall_score(yy[te], yh), F1=f1_score(yy[te], yh),
                              Brier=brier_score_loss(yy[te], pr), logloss=log_loss(yy[te], pr)))
    for r in range(NREP):
        ci, cs = ml.calib(yy, o[r]); cal_rows.append(dict(model=name, rep=r, calib_intercept=ci, calib_slope=cs))
    oof[name] = o; print("done", name, flush=True)
F = pd.DataFrame(fold_rows); F.to_csv(OUT / "nested_folds.csv", index=False)
C = pd.DataFrame(cal_rows); C.to_csv(OUT / "nested_cal.csv", index=False)
np.savez(OUT / "oof.npz", **{k: v for k, v in oof.items()}, y=yy)
mets = ["accuracy", "balanced_accuracy", "AUC", "sensitivity", "F1", "Brier", "logloss"]
summ = F.groupby("model", sort=False)[mets].agg(["mean", "std"]); summ.columns = [f"{m}_{s}" for m, s in summ.columns]
summ = summ.join(C.groupby("model", sort=False)[["calib_intercept", "calib_slope"]].mean()).round(3).reset_index()
summ.to_csv(OUT / "nested_summary.csv", index=False); print(summ.to_string())
# paired comparison with logistic regression: Nadeau-Bengio corrected resampled t-test on fold AUC
from scipy import stats
ref = F[F.model == "Logistic regression"].set_index("fold").AUC
res = []
for n in F.model.unique():
    if n == "Logistic regression": continue
    d = (F[F.model == n].set_index("fold").AUC - ref).to_numpy(); k = len(d)
    se = np.sqrt((1 / k + 0.25) * d.var(ddof=1)); t = d.mean() / se; df = k - 1
    ci = stats.t.ppf(.975, df) * se
    res.append(dict(model=n, diff=d.mean(), lo=d.mean() - ci, hi=d.mean() + ci, p=2 * stats.t.sf(abs(t), df)))
P = pd.DataFrame(res).round(3); P.to_csv(OUT / "nested_paired.csv", index=False); print(P.to_string())
print("prevalence", yy.mean(), "majority acc", max(yy.mean(), 1 - yy.mean()), "brier ref", yy.mean() * (1 - yy.mean()))
