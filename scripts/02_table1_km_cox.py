"""Step 2: Table 1, Kaplan-Meier curves (aim 1) and baseline Cox model (aim 2).

Run after 01_prepare_data.py.
Outputs: results/tables/table1.csv, km_summary.csv, cox_baseline.csv,
         ph_check.txt; results/figures/fig1_km.png, fig2_forest.png
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from lifelines import CoxPHFitter, KaplanMeierFitter
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
TAB = ROOT / "results" / "tables"
FIG = ROOT / "results" / "figures"
FIG.mkdir(parents=True, exist_ok=True)

p = pd.read_csv(ROOT / "data" / "patients.csv")

CONT = {"b_age": "Age, years", "b_dm_years": "Diabetes duration at first record, years",
        "b_bmi": "BMI, kg/m²", "b_weight_kg": "Weight, kg", "b_calories": "Calorie intake, kcal/day"}
BIN = {"b_male": "Male sex", "b_job_intermediate": "Intermediate work",
       "b_job_heavy": "Heavy work", "b_fam_hist": "Family history of diabetes",
       "b_diet": "Follows suggested diet", "b_oral_med": "Oral diabetes medication",
       "b_insulin": "Insulin", "b_htn": "Hypertension", "b_heart_dis": "Heart disease",
       "b_sleep_ok": "Sufficient sleep", "b_water_ok": "Sufficient water intake",
       "b_smoke": "Smoking", "b_zarda_betel": "Zarda or betel leaf",
       "b_walk": "Walks regularly", "b_urinate_ok": "Urinates normally",
       "b_uti": "Urinary tract infection", "b_painkiller": "Regular painkiller use"}


def table1() -> None:
    rows = []
    g1, g0 = p[p.event == 1], p[p.event == 0]
    rows.append(["Patients, n", f"{len(p)}", f"{len(g1)}", f"{len(g0)}", ""])
    for c, lab in CONT.items():
        f = lambda s: f"{s.median():.1f} ({s.quantile(.25):.1f}–{s.quantile(.75):.1f})"
        pv = stats.mannwhitneyu(g1[c], g0[c]).pvalue
        rows.append([lab + ", median (IQR)", f(p[c]), f(g1[c]), f(g0[c]), f"{pv:.3f}"])
    for c, lab in BIN.items():
        f = lambda s: f"{int(s.sum())} ({100 * s.mean():.1f})"
        ct = pd.crosstab(p[c], p.event)
        pv = stats.chi2_contingency(ct)[1] if ct.shape == (2, 2) else np.nan
        rows.append([lab + ", n (%)", f(p[c]), f(g1[c]), f(g0[c]), f"{pv:.3f}"])
    t = pd.DataFrame(rows, columns=["Characteristic", "All", "CKD", "No CKD", "p"])
    t.to_csv(TAB / "table1.csv", index=False)
    print(t.to_string(index=False))


def logrank_delayed(col: str) -> float:
    """Log-rank test allowing delayed entry: the score test of a univariable
    Cox model with Breslow ties, evaluated at beta = 0."""
    import statsmodels.api as sm
    mod = sm.PHReg(p["t_exit"], p[[col]].astype(float), status=p["event"],
                   entry=p["t_entry"], ties="breslow")
    b0 = np.zeros(1)
    u, h = mod.score(b0), mod.hessian(b0)
    chi2 = float(u @ np.linalg.solve(-h, u))
    return float(stats.chi2.sf(chi2, 1))


def km() -> None:
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.2), sharey=True)
    summ = []
    groups = [("Overall", None, {}), ("Sex", "b_male", {0: "Female", 1: "Male"}),
              ("Hypertension at first record", "b_htn", {0: "No", 1: "Yes"})]
    for ax, (title, col, labels) in zip(axes, groups):
        subsets = [("All", p)] if col is None else [(labels[v], p[p[col] == v]) for v in (0, 1)]
        for lab, s in subsets:
            k = KaplanMeierFitter()
            k.fit(s.t_exit, s.event, entry=s.t_entry, label=lab)
            k.plot_survival_function(ax=ax, ci_show=True)
            for t in (10, 15, 20):
                sf = float(k.survival_function_at_times(t).iloc[0])
                ci = k.confidence_interval_survival_function_
                lo = float(ci[ci.index <= t].iloc[-1, 0]); hi = float(ci[ci.index <= t].iloc[-1, 1])
                summ.append([title, lab, t, 1 - sf, 1 - hi, 1 - lo])
        if col is not None:
            ax.set_title(f"{title}\n(log-rank p={logrank_delayed(col):.3f})")
        else:
            ax.set_title(title)
        ax.set_xlabel("Years since diabetes diagnosis")
        ax.set_xlim(0, 40)
    axes[0].set_ylabel("Proportion free of recorded CKD")
    fig.tight_layout()
    fig.savefig(FIG / "fig1_km.png", dpi=300)
    pd.DataFrame(summ, columns=["panel", "group", "years", "cum_incidence", "lo95", "hi95"]) \
        .round(3).to_csv(TAB / "km_summary.csv", index=False)


# Diabetes duration is the time scale, so it is not also entered as a covariate.
COX_COV = ["b_male", "b_job_intermediate", "b_job_heavy", "b_fam_hist", "b_age",
           "b_bmi", "b_diet", "b_oral_med", "b_insulin", "b_htn", "b_heart_dis",
           "b_sleep_ok", "b_water_ok", "b_smoke", "b_zarda_betel", "b_walk",
           "b_urinate_ok", "b_uti", "b_painkiller", "b_calories"]
STANDARDISE = ["b_age", "b_bmi", "b_calories"]


def cox(data: pd.DataFrame, covs: list[str], tag: str) -> CoxPHFitter:
    x = data[["t_entry", "t_exit", "event"] + covs].copy()
    for c in STANDARDISE:
        if c in x:
            x[c] = (x[c] - x[c].mean()) / x[c].std()
    m = CoxPHFitter()
    m.fit(x, duration_col="t_exit", event_col="event", entry_col="t_entry")
    s = m.summary[["exp(coef)", "exp(coef) lower 95%", "exp(coef) upper 95%", "p"]]
    s.columns = ["HR", "lo95", "hi95", "p"]
    s.round(3).to_csv(TAB / f"cox_{tag}.csv")
    print(f"\nCox ({tag}): n={len(x)}, events={int(x.event.sum())}, "
          f"concordance={m.concordance_index_:.3f}")
    print(s.round(3).to_string())
    return m, x


def ph_check(x: pd.DataFrame, covs: list[str]) -> pd.DataFrame:
    """Proportional-hazards check that allows delayed entry.

    lifelines cannot compute Schoenfeld residuals with entry times, so the
    model is refitted with statsmodels PHReg (Efron ties, delayed entry) and
    each covariate's Schoenfeld residuals are correlated with the rank of
    the event time (Spearman), in the spirit of the Grambsch-Therneau test.
    """
    import statsmodels.api as sm
    res = sm.PHReg(x["t_exit"], x[covs], status=x["event"], entry=x["t_entry"],
                   ties="efron").fit()
    sr = pd.DataFrame(res.schoenfeld_residuals, columns=covs)
    ev = x["event"].to_numpy() == 1
    t = x["t_exit"].to_numpy()[ev]
    out = []
    for c in covs:
        r, pv = stats.spearmanr(sr.loc[ev, c], stats.rankdata(t))
        out.append([c, round(r, 3), round(pv, 4)])
    return pd.DataFrame(out, columns=["covariate", "rho", "p"]).set_index("covariate")


def forest(m: CoxPHFitter) -> None:
    lab = {**CONT, **BIN, "b_age": "Age (per SD)", "b_bmi": "BMI (per SD)",
           "b_calories": "Calorie intake (per SD)"}
    s = m.summary.iloc[::-1]
    fig, ax = plt.subplots(figsize=(7, 7))
    y = np.arange(len(s))
    ax.errorbar(s["exp(coef)"], y, xerr=[s["exp(coef)"] - s["exp(coef) lower 95%"],
                s["exp(coef) upper 95%"] - s["exp(coef)"]], fmt="o", color="black", capsize=2)
    ax.axvline(1, color="grey", ls="--")
    ax.set_yticks(y, [lab.get(i, i) for i in s.index])
    ax.set_xscale("log")
    from matplotlib.ticker import FixedLocator, NullLocator, ScalarFormatter
    ax.xaxis.set_major_locator(FixedLocator([0.5, 0.75, 1, 1.5, 2, 3]))
    ax.xaxis.set_minor_locator(NullLocator())
    ax.xaxis.set_major_formatter(ScalarFormatter())
    ax.set_xlabel("Hazard ratio (95% CI), log scale")
    fig.tight_layout()
    fig.savefig(FIG / "fig2_forest.png", dpi=300)


if __name__ == "__main__":
    table1()
    km()
    m, x = cox(p, COX_COV, "baseline")
    forest(m)
    ph = ph_check(x, COX_COV)
    (TAB / "ph_check.txt").write_text(ph.to_string(), encoding="utf-8")
    print("\nProportional hazards (Schoenfeld residuals vs rank of event time):")
    print(ph.to_string())
    # Sensitivity: exclude flagged patients; exclude possible reverse-cause items
    cox(p[p.qc_flag == 0], COX_COV, "sens_qc_excluded")
    cox(p, [c for c in COX_COV if c not in ("b_urinate_ok", "b_uti", "b_painkiller")],
        "sens_no_urinary")
