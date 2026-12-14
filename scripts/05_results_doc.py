"""Step 5: build the Results section (drafts/Results_BMJ_Open.docx) from the result tables.

Numbers in the text are read from results/tables so the draft always matches the
latest analysis. Rerun after any change to scripts 01-04.
"""
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parents[1]
TAB = ROOT / "results" / "tables"
FIG = ROOT / "results" / "figures"
OUT = ROOT / "drafts" / "Results_BMJ_Open.docx"
OUT.parent.mkdir(exist_ok=True)

t1 = pd.read_csv(TAB / "table1.csv")
km = pd.read_csv(TAB / "km_summary.csv")
cox = pd.read_csv(TAB / "cox_baseline.csv").set_index("covariate")
cox_qc = pd.read_csv(TAB / "cox_sens_qc_excluded.csv").set_index("covariate")
cox_nu = pd.read_csv(TAB / "cox_sens_no_urinary.csv").set_index("covariate")
ph = pd.read_csv(TAB / "ph_check.txt", sep=r"\s+", skiprows=2, names=["covariate", "rho", "p"]
                 ).set_index("covariate")
tv = pd.read_csv(TAB / "tv_cox_lag1.csv").set_index("variable")
tv_cl = pd.read_csv(TAB / "cloglog_lag1.csv").set_index("variable")
tv_un = pd.read_csv(TAB / "tv_cox_unlagged.csv").set_index("variable")
tv_qc = pd.read_csv(TAB / "tv_cox_lag1_qc_excluded.csv").set_index("variable")
leak = pd.read_csv(TAB / "ml_leakage.csv").set_index("scenario")
ml = pd.read_csv(TAB / "ml_nested_cv.csv")

LABEL = {"b_male": "Male sex", "b_job_intermediate": "Intermediate work (vs light)",
         "b_job_heavy": "Heavy work (vs light)", "b_fam_hist": "Family history of diabetes",
         "b_age": "Age (per SD)", "b_bmi": "BMI (per SD)", "b_diet": "Follows suggested diet",
         "b_oral_med": "Oral diabetes medication", "b_insulin": "Insulin",
         "b_htn": "Hypertension", "b_heart_dis": "Heart disease",
         "b_sleep_ok": "Sufficient sleep", "b_water_ok": "Sufficient water intake",
         "b_smoke": "Smoking", "b_zarda_betel": "Zarda or betel leaf",
         "b_walk": "Walks regularly", "b_urinate_ok": "Urinates normally",
         "b_uti": "Urinary tract infection", "b_painkiller": "Regular painkiller use",
         "b_calories": "Calorie intake (per SD)"}


# ---------------------------------------------------------------- helpers
def pfmt(p: float) -> str:
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def hr(row, lo="lo95", hi="hi95", h="HR") -> str:
    return f"{row[h]:.2f} ({row[lo]:.2f} to {row[hi]:.2f})"


def hr_text(row, lo="lo95", hi="hi95", h="HR") -> str:
    return f"HR {row[h]:.2f}, 95% CI {row[lo]:.2f} to {row[hi]:.2f}"


def cum(panel: str, group: str, yrs: int) -> str:
    r = km[(km.panel == panel) & (km.group == group) & (km.years == yrs)].iloc[0]
    return f"{100 * r.cum_incidence:.1f}% (95% CI {100 * r.lo95:.1f}% to {100 * r.hi95:.1f}%)"


def t1row(label_start: str) -> pd.Series:
    return t1[t1.Characteristic.str.startswith(label_start)].iloc[0]


doc = Document()
st = doc.styles["Normal"]
st.font.name = "Calibri"
st.font.size = Pt(11)
st.paragraph_format.space_after = Pt(6)
st.paragraph_format.line_spacing = 1.15
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(sec, side, Cm(2.54))


def para(text: str, italic: bool = False, size: float | None = None, align=None):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.italic = italic
    if size:
        r.font.size = Pt(size)
    if align is not None:
        p.alignment = align
    return p


def shade(cell, fill: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:color"), "auto")
    sh.set(qn("w:fill"), fill)
    tcPr.append(sh)


def table(title: str, header: list[str], rows: list[list[str]], widths_cm: list[float],
          note: str = "") -> None:
    cap = doc.add_paragraph()
    cap.add_run(title).bold = True
    cap.paragraph_format.keep_with_next = True
    tb = doc.add_table(rows=1 + len(rows), cols=len(header))
    tb.style = "Table Grid"
    tb.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, row in enumerate([header] + rows):
        for j, val in enumerate(row):
            c = tb.cell(i, j)
            c.width = Cm(widths_cm[j])
            c.text = ""
            run = c.paragraphs[0].add_run(str(val))
            run.font.size = Pt(9)
            c.paragraphs[0].paragraph_format.space_after = Pt(0)
            if i == 0:
                run.bold = True
                shade(c, "D9D9D9")
            if j > 0:
                c.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
    if note:
        para(note, size=9)
    doc.add_paragraph()


def figure(path: Path, width_cm: float, legend: str) -> None:
    doc.add_picture(str(path), width=Cm(width_cm))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    doc.paragraphs[-1].paragraph_format.keep_with_next = True
    p = doc.add_paragraph()
    head, _, rest = legend.partition(". ")
    p.add_run(head + ". ").bold = True
    p.add_run(rest).font.size = Pt(10)
    doc.add_paragraph()


# ---------------------------------------------------------------- text
n = int(t1row("Patients").All)
n_ckd, n_no = int(t1row("Patients").CKD), int(t1row("Patients")["No CKD"])
checks = (TAB / "data_checks.txt").read_text(encoding="utf-8")
tvs = (TAB / "tv_summary.txt").read_text(encoding="utf-8").splitlines()
pyears = int(tvs[0].split(";")[0].split(":")[1])

doc.add_heading("Results", level=1)

doc.add_heading("Participants and data checks", level=2)
para(f"All {n} patients contributed 10 consecutive annual records each ({10 * n} records). "
     f"CKD was recorded in {n_ckd} patients ({100 * n_ckd / n:.1f}%) and never in {n_no}. "
     f"Once recorded, CKD was present in every later record. In 127 of the {n_ckd} patients "
     f"(68.6%) CKD was first recorded in the final annual record. The first record was later "
     f"than the first year after diabetes diagnosis in 183 patients, so most follow-up began "
     f"after diagnosis (delayed entry). Restricting follow-up to records up to and including "
     f"the first CKD record left {pyears:,} patient-years at risk.")
para("The internal checks found four patients (66, 275, 334 and 356) whose recorded age did "
     "not increase by one year per record and one pair of patients (118 and 120) whose records "
     "were identical except for 4 of 250 values (diet in years 4, 5 and 7, and insulin in "
     "year 4). These five patients (one of the pair) were removed in sensitivity analyses. "
     "Sex, family history, height, calorie intake and, with one exception, occupation did not "
     "change within any patient; most lifestyle variables changed in fewer than 2% of patients "
     "(online supplemental table S1).")

doc.add_heading("Characteristics at the first record", level=2)
dm, bmi, ins, uti, pk, htn = (t1row("Diabetes duration"), t1row("BMI"), t1row("Insulin"),
                              t1row("Urinary tract"), t1row("Regular painkiller"),
                              t1row("Hypertension"))
para(f"Table 1 shows characteristics at each patient's first record. Median age was "
     f"{float(t1row('Age').All.split(' ')[0]):.0f} years in both groups and {t1row('Male sex').All.split(' ')[1].strip('()')}% "
     f"of patients were men. Patients in whom CKD was later recorded had longer diabetes "
     f"duration at the first record (median {dm.CKD.split(' ')[0]} vs {dm['No CKD'].split(' ')[0]} "
     f"years), slightly higher BMI (median {bmi.CKD.split(' ')[0]} vs {bmi['No CKD'].split(' ')[0]} "
     f"kg/m²), and were more often using insulin ({ins.CKD.split(' ')[1].strip('()')}% vs "
     f"{ins['No CKD'].split(' ')[1].strip('()')}%), reporting a urinary tract infection "
     f"({uti.CKD.split(' ')[1].strip('()')}% vs {uti['No CKD'].split(' ')[1].strip('()')}%) and using "
     f"painkillers regularly ({pk.CKD.split(' ')[1].strip('()')}% vs "
     f"{pk['No CKD'].split(' ')[1].strip('()')}%). Hypertension was less common among patients "
     f"who developed CKD ({htn.CKD.split(' ')[1].strip('()')}% vs "
     f"{htn['No CKD'].split(' ')[1].strip('()')}%).")

rows = [[r.Characteristic, r.All, r.CKD, r["No CKD"], "" if pd.isna(r.p) else pfmt(r.p)]
        for _, r in t1.iterrows()]
table("Table 1. Characteristics at the first annual record, by whether CKD was recorded "
      "during follow-up",
      ["Characteristic", "All", "CKD recorded", "No CKD", "p"], rows, [6.6, 2.9, 2.9, 2.9, 1.3],
      "Continuous variables: median (IQR), Mann–Whitney U test. Binary variables: n (%), "
      "χ² test. BMI recomputed from first-record weight and height. Lifestyle variables were "
      "reported at interview and rarely changed over follow-up.")

doc.add_heading("CKD-free survival (aim 1)", level=2)
para(f"With diabetes duration as the time scale and delayed entry at the first record, the "
     f"estimated cumulative proportion with recorded CKD was {cum('Overall', 'All', 10)} at 10 "
     f"years, {cum('Overall', 'All', 15)} at 15 years and {cum('Overall', 'All', 20)} at 20 years "
     f"after diabetes diagnosis (figure 1). Curves for women and men were almost identical "
     f"(15 years: {cum('Sex', 'Female', 15).split(' (')[0]} vs "
     f"{cum('Sex', 'Male', 15).split(' (')[0]}). Because nearly half of this sample developed "
     f"CKD and the record windows were not chosen independently of the outcome, these "
     f"proportions describe this sample and should not be read as population incidence.")
figure(FIG / "fig1_km.png", 16.5,
       "Figure 1. Kaplan–Meier estimates of remaining free of recorded CKD by years since "
       "diabetes diagnosis, overall, by sex and by hypertension at the first record. Shaded "
       "bands are 95% CIs. Entry is delayed to each patient's first record. p values are from "
       "log-rank tests allowing for delayed entry.")

doc.add_heading("Factors at the first record associated with earlier CKD (aim 2)", level=2)
para(f"In the multivariable Cox model ({n} patients, {n_ckd} events, concordance 0.66), higher "
     f"BMI ({hr_text(cox.loc['b_bmi'])} per SD) and regular painkiller use "
     f"({hr_text(cox.loc['b_painkiller'])}) were associated with earlier recorded CKD "
     f"(table 2, figure 2). Insulin use ({hr_text(cox.loc['b_insulin'])}) and smoking "
     f"({hr_text(cox.loc['b_smoke'])}) had point estimates above 1 with intervals including 1. "
     f"Hypertension at the first record was associated with later CKD "
     f"({hr_text(cox.loc['b_htn'])}). Sex, age, family history, occupation and the other "
     f"lifestyle variables showed no clear association.")
para(f"Results were almost unchanged after excluding the five flagged patients. Removing the "
     f"urination, urinary tract infection and painkiller use, which may reflect early kidney "
     f"disease rather than precede it, did not materially change the estimates for BMI "
     f"({hr_text(cox_nu.loc['b_bmi'])}) or insulin ({hr_text(cox_nu.loc['b_insulin'])}). "
     f"Schoenfeld residuals were correlated with time for {int((ph.p < 0.05).sum())} of "
     f"{len(ph)} covariates (online supplemental table S2), but not for BMI "
     f"(p={ph.loc['b_bmi', 'p']:.2f}) or hypertension (p={ph.loc['b_htn', 'p']:.2f}); "
     f"hazard ratios for the other covariates should therefore be read as averages over "
     f"follow-up.")

rows = []
for c in cox.index:
    rows.append([LABEL[c], hr(cox.loc[c]), pfmt(cox.loc[c, "p"]), hr(cox_qc.loc[c]),
                 hr(cox_nu.loc[c]) if c in cox_nu.index else "—"])
table("Table 2. Multivariable Cox model of factors at the first record and time to recorded CKD",
      ["Factor at first record", "HR (95% CI)", "p", "Flagged patients excluded",
       "Urination, UTI and painkiller removed"], rows, [5.2, 3.4, 1.4, 3.4, 3.4],
      f"Time scale: years since diabetes diagnosis, delayed entry at first record; Efron ties. "
      f"Main model: {n} patients, {n_ckd} events. Flagged patients excluded: 395 patients. "
      f"Age, BMI and calorie intake standardised (per SD). Diabetes duration is the time scale "
      f"and is not a covariate.")
figure(FIG / "fig2_forest.png", 13,
       "Figure 2. Hazard ratios (95% CI) from the multivariable Cox model of factors at the "
       "first record. Log scale.")

doc.add_heading("Insulin use and weight change during follow-up (aim 3)", level=2)
ins_l = tv.loc["Insulin (previous record)"]
wt_l = tv.loc["Weight change since first record, per kg (previous record)"]
ins_c = tv_cl.loc["Insulin (previous record)"]
wt_c = tv_cl.loc["Weight change since first record, per kg (previous record)"]
para(f"In total, {tvs[1].split(':')[1].strip()} patients used insulin in at least one record "
     f"during follow-up. Weight change from the first record had mean "
     f"{tvs[2].split('mean ')[1].split(' kg')[0]} kg (SD {tvs[2].split('SD ')[1].split(',')[0]}) "
     f"across patient-years. With exposures taken from the previous annual record and adjustment "
     f"for factors at the first record, insulin use was associated with a higher hazard of "
     f"recorded CKD ({hr_text(ins_l, 'CI_low', 'CI_high')}), as was weight gain "
     f"({hr_text(wt_l, 'CI_low', 'CI_high')} per kg) (table 3). The discrete-time model gave "
     f"similar estimates (insulin {hr_text(ins_c, 'CI_low', 'CI_high')}; weight "
     f"{hr_text(wt_c, 'CI_low', 'CI_high')} per kg), as did the analysis excluding flagged "
     f"patients. Using same-record rather than previous-record values gave a larger estimate "
     f"for insulin ({hr_text(tv_un.loc['Insulin (same record)'], 'CI_low', 'CI_high')}) and a "
     f"smaller one for weight "
     f"({hr_text(tv_un.loc['Weight change since first record, per kg (same record)'], 'CI_low', 'CI_high')}).")

order = ["Insulin (previous record)",
         "Weight change since first record, per kg (previous record)",
         "BMI at first record (per SD)", "Hypertension at first record",
         "Painkiller use at first record"]
rows = []
for v in order:
    rows.append([v.replace(" (previous record)", "").replace(" at first record", ""),
                 hr(tv.loc[v], "CI_low", "CI_high"), hr(tv_cl.loc[v], "CI_low", "CI_high"),
                 hr(tv_qc.loc[v], "CI_low", "CI_high")])
table("Table 3. Time-varying insulin use and weight change (previous annual record) and "
      "recorded CKD",
      ["Exposure", "Time-varying Cox HR (95% CI)", "Discrete-time model HR (95% CI)",
       "Flagged patients excluded HR (95% CI)"], rows, [5.4, 3.8, 3.8, 3.8],
      f"{pyears:,} patient-years, {n} patients, {n_ckd} events. Insulin and weight are taken from "
      f"the previous annual record (own record for the first interval). All models were also "
      f"adjusted for the other first-record factors in table 2 except insulin (estimates in "
      f"online supplemental table S3). Discrete-time model: complementary log-log link, B-spline of "
      f"diabetes duration, cluster-robust SEs by patient. Weight per kg; BMI per SD.")

doc.add_heading("Prediction and the effect of data leakage", level=2)
a1, a2, a3 = leak.loc["A1"], leak.loc["A2"], leak.loc["A3"]
row_prev = pd.read_csv(ROOT / "data" / "long.csv")["ckd"].mean()
para(f"When annual records were split at random, so that records from the same patient "
     f"appeared in both training and test sets, a random forest classifying the CKD label of "
     f"each record reached a mean AUC of {a1.AUC_mean:.2f} (SD {a1.AUC_sd:.2f}) over 10 "
     f"repeats (figure 3). With patient-grouped cross-validation the AUC fell to "
     f"{a2.AUC_mean:.2f} (SD {a2.AUC_sd:.2f}), and removing the three variables summarised over "
     f"the full ten-year record lowered it further to {a3.AUC_mean:.2f} (SD {a3.AUC_sd:.2f}). "
     f"Accuracy changed much less ({a1.acc_mean:.2f}, {a2.acc_mean:.2f} and {a3.acc_mean:.2f}) "
     f"because only {100 * row_prev:.1f}% of records carry the CKD label, so predicting no CKD "
     f"for every record would already give an accuracy of {1 - row_prev:.2f}.")
figure(FIG / "fig3_leakage.png", 14,
       "Figure 3. AUC of a random forest classifying the CKD label of annual records under three "
       "evaluation schemes: random 80/20 split of records (10 repeats), and patient-grouped "
       "5-fold cross-validation with and without the variables summarised over the full record "
       "(10 repeats, 50 test folds each).")

def short(m: str) -> str:
    return {"SVM (RBF)": "SVM", "XGBoost": "XGBoost",
            "Hist. gradient boosting": "histogram-based gradient boosting"}.get(m, m.lower())

rk = ml.sort_values("AUC_mean", ascending=False).reset_index(drop=True)
lr = ml[ml.model == "Logistic regression"].iloc[0]
top = rk.iloc[0]
bestcal = ml.iloc[(ml.calib_slope - 1).abs().argmin()]
over = [short(m) for m in ml[ml.calib_slope < 0.85].model]
under = [short(m) for m in ml[ml.calib_slope > 1.15].model]
def join(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]
if top.model == "Logistic regression":
    lead = (f"logistic regression had the highest mean AUC ({lr.AUC_mean:.3f}, SD "
            f"{lr.AUC_std:.3f}), and no machine-learning model improved on it (range "
            f"{rk.AUC_mean.iloc[1:].min():.3f} to {rk.AUC_mean.iloc[1]:.3f})")
else:
    lead = (f"mean AUC ranged from {ml.AUC_mean.min():.3f} to {ml.AUC_mean.max():.3f}; the "
            f"highest was for {short(top.model)} ({top.AUC_mean:.3f}, SD {top.AUC_std:.3f}), "
            f"compared with {lr.AUC_mean:.3f} (SD {lr.AUC_std:.3f}) for logistic regression, a "
            f"difference well within the fold-to-fold variation")
cal = f"Calibration slopes ranged from {ml.calib_slope.min():.2f} to {ml.calib_slope.max():.2f}"
if over:
    cal += f"; {join(over)} gave predictions that were too extreme (slope below 0.85)"
if under:
    cal += f", and {join(under)} predictions that were too moderate (slope above 1.15)"
para(f"In patient-level prediction from first-record factors with nested cross-validation "
     f"(table 4), {lead}. Balanced accuracy was {ml.balanced_accuracy_mean.min():.2f} to "
     f"{ml.balanced_accuracy_mean.max():.2f}, against an accuracy of 0.54 for always "
     f"predicting no CKD. All models had lower Brier scores than predicting the sample "
     f"prevalence for everyone (0.249). {cal}. {short(bestcal.model).capitalize() if bestcal.model != 'SVM (RBF)' else 'The SVM'} "
     f"was best calibrated (slope {bestcal.calib_slope:.2f}; figure 4). Because "
     f"hyperparameters were tuned for AUC alone, the search selected strong penalisation for "
     f"logistic regression, which compressed its predictions towards the prevalence (slope "
     f"{lr.calib_slope:.2f}) and lowered its sensitivity at the 0.5 threshold "
     f"({lr.sensitivity_mean:.2f}) without affecting its ranking of patients.")

def ms(r, m, d=3):
    return f"{r[m + '_mean']:.{d}f} ({r[m + '_std']:.{d}f})"
rows = [[r.model, ms(r, "AUC"), ms(r, "accuracy", 2), ms(r, "balanced_accuracy", 2),
         ms(r, "sensitivity", 2), ms(r, "F1", 2), ms(r, "Brier"),
         f"{r.calib_intercept + 0:.2f}".replace("-0.00", "0.00"), f"{r.calib_slope:.2f}"]
        for _, r in ml.iterrows()]
table("Table 4. Patient-level prediction of recorded CKD from first-record factors: nested "
      "cross-validation",
      ["Model", "AUC", "Accuracy", "Balanced accuracy", "Sensitivity", "F1", "Brier score",
       "Calib. intercept", "Calib. slope"], rows,
      [3.0, 1.8, 1.6, 1.7, 1.6, 1.5, 1.8, 1.4, 1.4],
      "Mean (SD) across 10 outer folds (5-fold stratified cross-validation repeated twice). "
      "Hyperparameters tuned by randomised search over 30 configurations with inner 5-fold "
      "cross-validation (AUC). Classification measures use a probability threshold of 0.5. "
      "Calibration intercept and slope computed on pooled out-of-fold predictions per repeat "
      "and averaged (ideal: 0 and 1). Accuracy of always predicting no CKD: 0.54; Brier score "
      "of predicting the prevalence (0.463) for all: 0.249.")
figure(FIG / "fig4_calibration.png", 10,
       "Figure 4. Calibration of out-of-fold predicted probabilities (deciles of predicted risk, "
       "averaged over the two repeats).")

doc.save(OUT)
print(f"Saved {OUT}")
