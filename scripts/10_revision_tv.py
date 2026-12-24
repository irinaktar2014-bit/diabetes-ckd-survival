"""Revision analyses A-C, F (time-varying checks, insulin, non-PH, trigger table).
Builds on 01_prepare_data.py (data/long.csv, data/patients.csv).
Outputs to results/revision/.
"""
from pathlib import Path
import warnings, json
import numpy as np, pandas as pd
from scipy import stats
from lifelines import CoxTimeVaryingFitter
warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "revision"; OUT.mkdir(parents=True, exist_ok=True)
long = pd.read_csv(ROOT / "data" / "long.csv").sort_values(["pid", "visit"]).reset_index(drop=True)
pat = pd.read_csv(ROOT / "data" / "patients.csv")

BASE = ["b_male", "b_job_intermediate", "b_job_heavy", "b_fam_hist", "b_age", "b_bmi",
        "b_diet", "b_oral_med", "b_htn", "b_heart_dis", "b_sleep_ok", "b_water_ok",
        "b_smoke", "b_zarda_betel", "b_walk", "b_urinate_ok", "b_uti", "b_painkiller",
        "b_calories"]

# ---- exposures on the FULL 10-record series (so they can be shuffled) ----
g = long.groupby("pid")
long["wchg"] = long["weight_kg"] - g["weight_kg"].transform("first")
long["dw"] = g["weight_kg"].diff().fillna(0.0)
def lagged(col, k, fill_first=True):
    s = g[col].shift(k)
    # no earlier record: use the patient's own first value (k=1: same record, as in the paper)
    return s.fillna(long.groupby("pid")[col].transform("first")) if col in ("insulin", "oral_med") \
        else s.fillna(0.0)
long["ins_l1"] = lagged("insulin", 1); long["ins_l2"] = lagged("insulin", 2); long["ins_l3"] = lagged("insulin", 3)
# NB: for the first interval the paper uses the same record for insulin and 0 weight change
long["ins_l1"] = g["insulin"].shift(1).fillna(long["insulin"])
long["ins_l2"] = g["insulin"].shift(2).fillna(g["insulin"].transform("first"))
long["ins_l3"] = g["insulin"].shift(3).fillna(g["insulin"].transform("first"))
long["w_l1"] = g["wchg"].shift(1).fillna(0.0)
long["dw_l1"] = g["dw"].shift(1).fillna(0.0)
long["oral_l1"] = g["oral_med"].shift(1).fillna(long["oral_med"])

long["ckd_cum"] = long.groupby("pid")["ckd"].cumsum()
pp = long[long["ckd_cum"] <= 1].copy()
pp["event"] = pp["ckd"]; pp["start"] = pp["dm_years"] - 1; pp["stop"] = pp["dm_years"]
pp["yrs_first"] = pp["visit"] - 1
pp = pp.merge(pat[["pid", *BASE, "b_insulin"]], on="pid", how="left")
MU = {c: (pat[c].mean(), pat[c].std()) for c in ["b_age", "b_bmi", "b_calories"]}
for c, (m, s) in MU.items():
    pp[c] = (pp[c] - m) / s
pp["oral_stopped_l1"] = ((pp["b_oral_med"] == 1) & (pp["oral_l1"] == 0)).astype(int)

def fit(d, expo, extra=None, label=""):
    cols = ["pid", "start", "stop", "event", *expo, *BASE, *(extra or [])]
    m = CoxTimeVaryingFitter(penalizer=0.0).fit(d[cols], id_col="pid", start_col="start",
                                                stop_col="stop", event_col="event")
    return m.summary

def row(s, v, label, d, extra=None):
    r = s.loc[v]
    return dict(model=label, term=v, HR=r["exp(coef)"], lo=r["exp(coef) lower 95%"],
                hi=r["exp(coef) upper 95%"], p=r["p"], events=int(d.event.sum()),
                patients=d.pid.nunique(), person_years=len(d))

res = []
# A. window-position checks -------------------------------------------------
pp["ins"] = pp["ins_l1"]; pp["wc"] = pp["w_l1"]; pp["dwc"] = pp["dw_l1"]
for label, d, expo in [
    ("A. Main model (as in the manuscript)", pp, ["ins", "wc"]),
    ("B. + years since first record", pp, ["ins", "wc", "yrs_first"]),
    ("C. Year-on-year weight change", pp, ["ins", "dwc"]),
    ("D. Year-on-year change + years since first record", pp, ["ins", "dwc", "yrs_first"]),
    ("E. Censored at record 9", pp[pp.visit <= 9], ["ins", "wc"]),
    ("F. Censored at record 9 + years since first record", pp[pp.visit <= 9], ["ins", "wc", "yrs_first"]),
]:
    s = fit(d, expo)
    for v in expo:
        res.append(row(s, v, label, d))
    print(label, "events", int(d.event.sum()))
A = pd.DataFrame(res); A.to_csv(OUT / "window_checks.csv", index=False)
print(A.round(3).to_string())

# placebo exposures: whole trajectories reassigned to a random other patient
rng = np.random.default_rng(2026)
pids = np.array(sorted(long.pid.unique()))
traj = long[["pid", "visit", "ins_l1", "w_l1"]]
plc = []
for it in range(100):
    donor = dict(zip(pids, rng.permutation(pids)))
    t = traj.rename(columns={"pid": "donor", "ins_l1": "ins_p", "w_l1": "wc_p"})
    d = pp.copy(); d["donor"] = d.pid.map(donor)
    d = d.merge(t, on=["donor", "visit"], how="left")
    s = fit(d, ["ins_p", "wc_p"])
    plc.append([s.loc["ins_p", "exp(coef)"], s.loc["wc_p", "exp(coef)"]])
plc = np.array(plc)
P = dict(ins_median=float(np.median(plc[:, 0])), ins_lo=float(np.percentile(plc[:, 0], 2.5)), ins_hi=float(np.percentile(plc[:, 0], 97.5)),
         wc_median=float(np.median(plc[:, 1])), wc_lo=float(np.percentile(plc[:, 1], 2.5)), wc_hi=float(np.percentile(plc[:, 1], 97.5)))
json.dump(P, open(OUT / "placebo.json", "w"), indent=1); print("placebo", P)

# conditional Kendall's tau (Tsai) for independence of entry and event time -----
def tsai(L, T, E):
    n = len(L); S = 0; C = 0
    for i in range(n):
        for j in range(i + 1, n):
            if max(L[i], L[j]) <= min(T[i], T[j]):
                lo = i if T[i] < T[j] else j if T[j] < T[i] else None
                if lo is not None and E[lo] == 0:
                    continue
                C += 1
                S += np.sign(L[i] - L[j]) * np.sign(T[i] - T[j])
    return S, C
L, T, E = pat.t_entry.to_numpy(), pat.t_exit.to_numpy(), pat.event.to_numpy()
S, C = tsai(L, T, E); tau = S / C
boots = []
for b in range(200):
    idx = rng.integers(0, len(L), len(L)); s_, c_ = tsai(L[idx], T[idx], E[idx]); boots.append(s_ / c_)
se = np.std(boots); K = dict(tau=float(tau), se=float(se), z=float(tau / se), p=float(2 * stats.norm.sf(abs(tau / se))), pairs=int(C))
json.dump(K, open(OUT / "kendall.json", "w"), indent=1); print("tau", K)

# B. insulin -------------------------------------------------------------------
res = []
def add(s, v, label, d): res.append(row(s, v, label, d))
for k, col in [(1, "ins_l1"), (2, "ins_l2"), (3, "ins_l3")]:
    d = pp.copy(); d["x"] = d[col]
    s = fit(d, ["x", "wc"], ["b_insulin"]); add(s, "x", f"All patients, lag {k} year(s), adjusted for insulin at first record", d)
    s = fit(d, ["x", "wc", "yrs_first"], ["b_insulin"]); add(s, "x", f"  same, + years since first record (lag {k})", d)
d = pp[pp.b_insulin == 0].copy(); d["x"] = d["ins_l1"]
s = fit(d, ["x", "wc"]); add(s, "x", "New starts only: patients not on insulin at first record, lag 1", d)
s = fit(d, ["x", "wc", "yrs_first"]); add(s, "x", "  same, + years since first record", d)
d = pp[pp.b_insulin == 0].copy(); d["x"] = d["ins_l2"]
s = fit(d, ["x", "wc"]); add(s, "x", "New starts only, lag 2", d)
d = pp[pp.b_insulin == 0].copy(); d["x"] = d["ins_l3"]
s = fit(d, ["x", "wc"]); add(s, "x", "New starts only, lag 3", d)
d = pp.copy(); d["x"] = d["ins_l1"]
s = fit(d, ["x", "oral_stopped_l1", "wc"], ["b_insulin"]); add(s, "x", "Insulin + oral drugs stopped (lag 1), all patients", d); add(s, "oral_stopped_l1", "Oral drugs stopped (lag 1), adjusted for insulin", d)
I = pd.DataFrame(res); I.to_csv(OUT / "insulin_checks.csv", index=False); print(I.round(3).to_string())
# how many started insulin
nb = pat[pat.b_insulin == 0]
started = long[(long.pid.isin(nb.pid)) & (long.insulin == 1) & (long.ckd_cum <= 1)].pid.nunique()
print("patients without insulin at first record:", len(nb), "started insulin before/at first CKD record:", started,
      "| on insulin at first record:", int(pat.b_insulin.sum()))

# C. non-proportional hazards: hazard ratios before/after 10 years of diabetes ---
epi = []
for _, r in pp.iterrows():
    pass
d = pp.copy()
cut = 10.0
a = d[d.start < cut].copy(); a["stop"] = np.minimum(a["stop"], cut); a["event"] = np.where(d.loc[a.index, "stop"] > cut, 0, a["event"]); a["per"] = 0
b = d[d.stop > cut].copy(); b["start"] = np.maximum(b["start"], cut); b["per"] = 1
sp = pd.concat([a, b]); sp = sp[sp.stop > sp.start].reset_index(drop=True)
KEY = {"b_bmi": "BMI (per SD)", "b_painkiller": "Painkiller use", "b_htn": "Hypertension", "b_insulin": "Insulin at first record"}
for k in KEY:
    sp[k + "_e"] = sp[k] * (sp.per == 0); sp[k + "_l"] = sp[k] * (sp.per == 1)
# baseline-only Cox on split data (as in aim 2): covariates from first record
sp = sp.drop(columns=[c for c in ["b_insulin"] if c in sp.columns and False])
others = [c for c in BASE if c not in KEY]
cols = ["pid", "start", "stop", "event", *others] + [k + s for k in KEY for s in ("_e", "_l")]
m = CoxTimeVaryingFitter(penalizer=0.0).fit(sp[cols], id_col="pid", start_col="start", stop_col="stop", event_col="event")
S_ = m.summary
rows_ = []
for k, lab in KEY.items():
    for s_, per in (("_e", "up to 10 years of diabetes"), ("_l", "after 10 years")):
        r = S_.loc[k + s_]
        rows_.append(dict(variable=lab, period=per, HR=r["exp(coef)"], lo=r["exp(coef) lower 95%"], hi=r["exp(coef) upper 95%"], p=r["p"]))
NPH = pd.DataFrame(rows_); NPH.to_csv(OUT / "nonph_split.csv", index=False); print(NPH.round(3).to_string())
print("events by period:", int(sp[sp.per == 0].event.sum()), int(sp[sp.per == 1].event.sum()))

# F. trigger rules ----------------------------------------------------------------
full = long.copy()
firstckd = full[full.ckd == 1].groupby("pid")["visit"].min()
res = []
def trigger(name, fire_visit):
    """fire_visit: Series pid -> first visit at which rule is met (NaN if never)."""
    df = pd.DataFrame({"fire": fire_visit.reindex(pat.pid).values, "onset": firstckd.reindex(pat.pid).values,
                       "event": pat.event.values}, index=pat.pid)
    flagged_any = df.fire.notna()
    # a flag counts for a case only if it came BEFORE the first CKD record
    caught = (df.event == 1) & df.fire.notna() & (df.fire < df.onset)
    flag_before = flagged_any & ((df.event == 0) | (df.fire < df.onset))
    lead = (df.onset - df.fire)[caught]
    res.append(dict(rule=name, flagged_pct=100 * flag_before.mean(), flagged_n=int(flag_before.sum()),
                    cases_caught_pct=100 * caught.sum() / (df.event == 1).sum(), cases_caught_n=int(caught.sum()),
                    ppv_pct=100 * caught.sum() / max(flag_before.sum(), 1),
                    lead_median=float(lead.median()) if len(lead) else np.nan,
                    lead_iqr=(float(lead.quantile(.25)), float(lead.quantile(.75))) if len(lead) else None))
fv = lambda mask: long[mask].groupby("pid")["visit"].min()
ins_new = fv((long.insulin == 1) & (long.pid.isin(pat[pat.b_insulin == 0].pid)))
ins_any = fv(long.insulin == 1)
w3 = fv(long.wchg >= 3); w5 = fv(long.wchg >= 5)
either = pd.concat([ins_new, w3], axis=1).min(axis=1)
trigger("Any insulin use (including at first record)", ins_any)
trigger("New insulin start (not on insulin at first record)", ins_new)
trigger("Weight gain of 3 kg or more since first record", w3)
trigger("Weight gain of 5 kg or more since first record", w5)
trigger("New insulin start OR weight gain of 3 kg or more", either)
T_ = pd.DataFrame(res); T_.to_csv(OUT / "trigger.csv", index=False); print(T_.round(2).to_string())
print("cases n", int(pat.event.sum()), "of", len(pat))
