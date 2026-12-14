"""Step 1: clean the BIRDEM diabetic CKD dataset and build analysis files.

Outputs (in data/):
  long.csv     one row per patient-year, short column names, quality flags
  patients.csv one row per patient: baseline covariates (first record),
               survival times on the diabetes-duration scale, exposures
  results/tables/data_checks.txt  verification notes for the Methods/Results
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "DiabeticCKD_dataset.csv"
OUT_DATA = ROOT / "data"
OUT_TAB = ROOT / "results" / "tables"
OUT_TAB.mkdir(parents=True, exist_ok=True)

NAMES = [
    "pid", "sex", "job", "fam_hist", "height_cm", "dm_years", "age",
    "avg_age", "weight_kg", "avg_weight_kg", "bmi_supplied", "diet",
    "oral_med", "insulin", "htn", "heart_dis", "sleep_ok", "water_ok",
    "smoke", "zarda_betel", "walk", "urinate_ok", "uti", "painkiller",
    "calories", "ckd",
]

# Variables that are constant within patient (recorded once at interview)
STATIC = ["sex", "job", "fam_hist", "height_cm", "calories", "sleep_ok",
          "water_ok", "smoke", "zarda_betel", "walk", "urinate_ok", "uti",
          "painkiller"]


def main() -> None:
    raw = pd.read_csv(RAW)
    assert raw.shape[1] == len(NAMES), raw.shape
    d = raw.copy()
    d.columns = NAMES
    d["male"] = (d["sex"] == "M").astype(int)
    d = d.sort_values(["pid", "dm_years"]).reset_index(drop=True)
    d["visit"] = d.groupby("pid").cumcount() + 1

    notes = []
    g = d.groupby("pid")
    notes.append(f"Rows: {len(d)}; patients: {d.pid.nunique()}; "
                 f"records per patient: {sorted(int(x) for x in g.size().unique())}")

    # --- quality checks -------------------------------------------------
    age_step = g["age"].diff()
    bad_age = sorted(int(x) for x in d.loc[age_step.notna() & (age_step != 1), "pid"].unique())
    dm_step = g["dm_years"].diff()
    bad_dm = sorted(int(x) for x in d.loc[dm_step.notna() & (dm_step != 1), "pid"].unique())
    notes.append(f"Age not increasing by 1 year: {bad_age}")
    notes.append(f"Diabetes duration not increasing by 1 year: {bad_dm}")

    reverted = d.groupby("pid")["ckd"].apply(lambda s: (s.cummax() > s).any())
    notes.append(f"Patients whose CKD reverts to 0: {int(reverted.sum())}")

    bmi_check = d["avg_weight_kg"] / (d["height_cm"] / 100) ** 2
    notes.append("Supplied BMI = average weight / height^2 (max abs diff "
                 f"{(bmi_check - d['bmi_supplied']).abs().max():.3f})")

    feats = [c for c in NAMES if c not in ("pid",)]
    wide = d.pivot(index="pid", columns="visit", values=feats)
    dup_pairs = []
    keys = d.drop(columns=["pid"]).astype(str).agg("|".join, axis=1)
    row_dup = d.assign(k=keys).groupby("k")["pid"].unique()
    for pids in row_dup:
        if len(pids) > 1:
            dup_pairs.append(tuple(sorted(int(x) for x in pids)))
    dup_pairs = sorted(set(dup_pairs))
    notes.append(f"Patient pairs sharing identical yearly rows: {dup_pairs}")
    for a, b in dup_pairs:
        diff = (wide.loc[a] != wide.loc[b])
        notes.append(f"  {a} vs {b} differ in {int(diff.sum())} of "
                     f"{diff.size} values: "
                     f"{sorted(set(str(i[0]) + '@y' + str(i[1]) for i in diff[diff].index))}")

    varying = {c: int((g[c].nunique() > 1).sum()) for c in
               ["job", "diet", "oral_med", "insulin", "htn", "heart_dis",
                "weight_kg"] + STATIC}
    notes.append("Patients in whom each variable changes over the 10 years: "
                 + ", ".join(f"{k}={v}" for k, v in varying.items()))

    flag_pids = set(bad_age) | set(bad_dm) | {p for pair in dup_pairs for p in pair[1:]}
    d["qc_flag"] = d["pid"].isin(flag_pids).astype(int)

    # --- patient-level file --------------------------------------------
    first = d[d.visit == 1].set_index("pid")
    last = d[d.visit == d.groupby("pid")["visit"].transform("max")].set_index("pid")
    onset = d[d.ckd == 1].groupby("pid")["dm_years"].min()
    onset_visit = d[d.ckd == 1].groupby("pid")["visit"].min()

    p = pd.DataFrame(index=first.index)
    p["event"] = p.index.isin(onset.index).astype(int)
    # Diabetes-duration time scale with delayed entry. CKD is assessed
    # annually, so a first CKD record at duration t means onset in (t-1, t].
    p["t_entry"] = first["dm_years"] - 1
    p["t_exit"] = np.where(p["event"] == 1,
                           onset.reindex(p.index), last["dm_years"])
    p["onset_visit"] = onset_visit.reindex(p.index)
    p["onset_in_final_record"] = (p["onset_visit"] == 10).astype(int)

    base_cols = ["male", "job", "fam_hist", "age", "dm_years", "diet",
                 "oral_med", "insulin", "htn", "heart_dis", "sleep_ok",
                 "water_ok", "smoke", "zarda_betel", "walk", "urinate_ok",
                 "uti", "painkiller", "calories", "height_cm", "weight_kg"]
    for c in base_cols:
        p[f"b_{c}"] = first[c]
    p["b_bmi"] = first["weight_kg"] / (first["height_cm"] / 100) ** 2
    p["b_job_intermediate"] = (first["job"] == 2).astype(int)
    p["b_job_heavy"] = (first["job"] == 3).astype(int)

    # Changes during follow-up, using records before onset only
    pre = d[(d.ckd == 0)]
    p["ever_insulin_preonset"] = pre.groupby("pid")["insulin"].max().reindex(p.index)
    p["insulin_started_preonset"] = ((p["b_insulin"] == 0)
                                     & (p["ever_insulin_preonset"] == 1)).astype(int)
    slope = pre.groupby("pid").apply(
        lambda x: np.polyfit(x["visit"], x["weight_kg"], 1)[0]
        if len(x) >= 3 else np.nan, include_groups=False)
    p["weight_slope_kg_per_yr_preonset"] = slope.reindex(p.index)
    p["qc_flag"] = first["qc_flag"]

    notes.append(f"CKD patients: {int(p.event.sum())}; non-CKD: {int((1 - p.event).sum())}")
    notes.append(f"CKD first recorded in final record: "
                 f"{int(p.onset_in_final_record.sum())} of {int(p.event.sum())}")
    notes.append(f"Delayed entry (first record after diabetes year 1): "
                 f"{int((p.t_entry > 0).sum())} patients")
    notes.append("Pre-onset weight slope (kg/year): "
                 + p["weight_slope_kg_per_yr_preonset"].describe().round(2).to_string().replace("\n", "; "))
    notes.append(f"Patients flagged for sensitivity exclusion: {sorted(flag_pids)}")

    d.to_csv(OUT_DATA / "long.csv", index=False)
    p.reset_index().to_csv(OUT_DATA / "patients.csv", index=False)
    (OUT_TAB / "data_checks.txt").write_text("\n".join(notes), encoding="utf-8")
    print("\n".join(notes))


if __name__ == "__main__":
    main()
