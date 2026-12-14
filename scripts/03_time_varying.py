"""Step 3: time-varying analysis of insulin use and weight change (aim 3).

Counting-process data: one interval (dm_years-1, dm_years] per yearly record,
follow-up stops at the first CKD record. Time scale = diabetes duration, so
delayed entry is handled by the interval start.

Exposures are lagged by one record: the interval ending at record k uses the
insulin status / weight at record k-1 (first interval uses its own record,
because there is no earlier one). This avoids using values recorded at the same
visit as the CKD diagnosis.

Models
  A. Time-varying Cox (lifelines CoxTimeVaryingFitter), lagged exposures
  B. Discrete-time cloglog model on the same person-years (statsmodels GLM),
     baseline hazard = B-spline of diabetes duration, cluster-robust SE by patient
  C. Sensitivity: unlagged (same-record) exposures, to show reverse-causation pull
  D. Sensitivity: QC-flagged patients excluded

Outputs: results/tables/tv_cox_lag1.csv, tv_cox_unlagged.csv,
         tv_cox_lag1_qc_excluded.csv, cloglog_lag1.csv, tv_summary.txt
"""
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
import statsmodels.api as sm
from lifelines import CoxTimeVaryingFitter

ROOT = Path(__file__).resolve().parents[1]
TAB = ROOT / "results" / "tables"

long = pd.read_csv(ROOT / "data" / "long.csv").sort_values(["pid", "visit"])
pat = pd.read_csv(ROOT / "data" / "patients.csv")

# keep records up to and including the first CKD record
long["ckd_cum"] = long.groupby("pid")["ckd"].cumsum()
pp = long[long["ckd_cum"] <= 1].copy()
pp["event"] = pp["ckd"]
pp["start"] = pp["dm_years"] - 1
pp["stop"] = pp["dm_years"]

# exposures
g = pp.groupby("pid")
pp["weight_change"] = pp["weight_kg"] - g["weight_kg"].transform("first")
pp["insulin_lag1"] = g["insulin"].shift(1).fillna(pp["insulin"])
pp["weight_change_lag1"] = g["weight_change"].shift(1).fillna(0.0)

# baseline adjusters (from first record), continuous ones standardised
# all aim-2 covariates except first-record insulin (insulin enters as time-varying)
BASE = ["b_male", "b_job_intermediate", "b_job_heavy", "b_fam_hist", "b_age", "b_bmi",
        "b_diet", "b_oral_med", "b_htn", "b_heart_dis", "b_sleep_ok", "b_water_ok",
        "b_smoke", "b_zarda_betel", "b_walk", "b_urinate_ok", "b_uti", "b_painkiller",
        "b_calories"]
pp = pp.merge(pat[["pid", *BASE]], on="pid", how="left")
for c in ["b_age", "b_bmi", "b_calories"]:
    pp[c] = (pp[c] - pat[c].mean()) / pat[c].std()

LABEL = {"insulin_lag1": "Insulin (previous record)",
         "weight_change_lag1": "Weight change since first record, per kg (previous record)",
         "insulin": "Insulin (same record)",
         "weight_change": "Weight change since first record, per kg (same record)",
         "b_male": "Male sex", "b_age": "Age at first record (per SD)",
         "b_bmi": "BMI at first record (per SD)", "b_fam_hist": "Family history",
         "b_oral_med": "Oral medication at first record", "b_htn": "Hypertension at first record",
         "b_heart_dis": "Heart disease at first record", "b_smoke": "Smoking at first record",
         "b_painkiller": "Painkiller use at first record",
         "b_job_intermediate": "Intermediate work", "b_job_heavy": "Heavy work",
         "b_diet": "Follows suggested diet", "b_sleep_ok": "Sufficient sleep",
         "b_water_ok": "Sufficient water intake", "b_zarda_betel": "Zarda or betel leaf",
         "b_walk": "Walks regularly", "b_urinate_ok": "Urinates normally",
         "b_uti": "Urinary tract infection", "b_calories": "Calorie intake (per SD)"}


def tv_cox(d: pd.DataFrame, expo: list[str], tag: str) -> pd.DataFrame:
    cols = ["pid", "start", "stop", "event", *expo, *BASE]
    m = CoxTimeVaryingFitter(penalizer=0.0)
    m.fit(d[cols], id_col="pid", start_col="start", stop_col="stop", event_col="event")
    s = m.summary
    out = pd.DataFrame({
        "variable": [LABEL.get(i, i) for i in s.index],
        "HR": s["exp(coef)"].round(3),
        "CI_low": s["exp(coef) lower 95%"].round(3),
        "CI_high": s["exp(coef) upper 95%"].round(3),
        "p": s["p"].round(4),
    })
    out.to_csv(TAB / f"{tag}.csv", index=False)
    print(f"\n== {tag}: {d.pid.nunique()} patients, {len(d)} person-years, "
          f"{int(d.event.sum())} events ==")
    print(out.to_string(index=False))
    return out


def cloglog(d: pd.DataFrame, expo: list[str], tag: str) -> pd.DataFrame:
    f = "event ~ bs(stop, df=4) + " + " + ".join(expo + BASE)
    m = smf.glm(f, data=d, family=sm.families.Binomial(link=sm.families.links.CLogLog()))
    r = m.fit(cov_type="cluster", cov_kwds={"groups": d["pid"]})
    keep = [c for c in r.params.index if c in expo + BASE]
    ci = r.conf_int().loc[keep]
    out = pd.DataFrame({
        "variable": [LABEL.get(i, i) for i in keep],
        "HR": np.exp(r.params[keep]).round(3),
        "CI_low": np.exp(ci[0]).round(3),
        "CI_high": np.exp(ci[1]).round(3),
        "p": r.pvalues[keep].round(4),
    })
    out.to_csv(TAB / f"{tag}.csv", index=False)
    print(f"\n== {tag} (discrete-time cloglog, cluster-robust SE) ==")
    print(out.to_string(index=False))
    return out


if __name__ == "__main__":
    lines = [
        f"Person-years: {len(pp)}; patients: {pp.pid.nunique()}; events: {int(pp.event.sum())}",
        f"Patients ever on insulin before/at end of follow-up: "
        f"{pp.groupby('pid')['insulin'].max().sum()}",
        f"Weight change since first record (person-years): mean "
        f"{pp.weight_change.mean():.2f} kg, SD {pp.weight_change.std():.2f}, "
        f"range {pp.weight_change.min():.0f} to {pp.weight_change.max():.0f}",
    ]
    print("\n".join(lines))

    lag = ["insulin_lag1", "weight_change_lag1"]
    a = tv_cox(pp, lag, "tv_cox_lag1")
    b = cloglog(pp, lag, "cloglog_lag1")
    c = tv_cox(pp, ["insulin", "weight_change"], "tv_cox_unlagged")
    d = tv_cox(pp[pp.qc_flag == 0], lag, "tv_cox_lag1_qc_excluded")

    with open(TAB / "tv_summary.txt", "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
        for name, t in [("Time-varying Cox, lag 1", a), ("Discrete-time cloglog, lag 1", b),
                        ("Time-varying Cox, unlagged", c), ("TV Cox lag 1, QC excluded", d)]:
            fh.write(f"\n{name}\n{t.to_string(index=False)}\n")
