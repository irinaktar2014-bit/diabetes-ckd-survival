"""Step 6: draft Title, Abstract, Strengths and limitations box, and Discussion
(drafts/Abstract_Discussion_BMJ_Open.docx). Numbers are read from results/tables.
"""
from pathlib import Path

import pandas as pd
from docx import Document
from docx.shared import Cm, Pt

ROOT = Path(__file__).resolve().parents[1]
TAB = ROOT / "results" / "tables"
OUT = ROOT / "drafts" / "Abstract_Discussion_BMJ_Open.docx"

km = pd.read_csv(TAB / "km_summary.csv")
cox = pd.read_csv(TAB / "cox_baseline.csv").set_index("covariate")
tv = pd.read_csv(TAB / "tv_cox_lag1.csv").set_index("variable")
cl = pd.read_csv(TAB / "cloglog_lag1.csv").set_index("variable")
leak = pd.read_csv(TAB / "ml_leakage.csv").set_index("scenario")
ml = pd.read_csv(TAB / "ml_nested_cv.csv").set_index("model")

INS, WT = "Insulin (previous record)", "Weight change since first record, per kg (previous record)"


def hr(r, h="HR", lo="lo95", hi="hi95") -> str:
    return f"HR {r[h]:.2f}, 95% CI {r[lo]:.2f} to {r[hi]:.2f}"


def ci_tv(v: str) -> str:
    return hr(tv.loc[v], lo="CI_low", hi="CI_high")


def cum(yrs: int) -> str:
    r = km[(km.panel == "Overall") & (km.years == yrs)].iloc[0]
    return f"{100 * r.cum_incidence:.0f}% (95% CI {100 * r.lo95:.0f}% to {100 * r.hi95:.0f}%)"


lr = ml.loc["Logistic regression"]
auc_lo, auc_hi = ml.AUC_mean.min(), ml.AUC_mean.max()
a1, a2 = leak.loc["A1"], leak.loc["A2"]

doc = Document()
st = doc.styles["Normal"]
st.font.name, st.font.size = "Calibri", Pt(11)
st.paragraph_format.space_after = Pt(6)
st.paragraph_format.line_spacing = 1.15
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(sec, side, Cm(2.54))


def para(text: str = "", label: str = "") -> None:
    p = doc.add_paragraph()
    if label:
        p.add_run(label + " ").bold = True
    import re
    for k, part in enumerate(re.split(r"\[\^([0-9,–-]+)\]", text)):
        r = p.add_run(part)
        r.font.superscript = bool(k % 2)


def bullet(text: str) -> None:
    doc.add_paragraph(text, style="List Bullet")


# ---------------------------------------------------------------- title
doc.add_heading("Title (suggested)", level=1)
para("Time to chronic kidney disease after diagnosis of diabetes, and its association with "
     "insulin use and weight gain: survival analysis of a 10-year longitudinal dataset from "
     "Bangladesh")

# ---------------------------------------------------------------- abstract
doc.add_heading("Abstract", level=1)
para("To estimate CKD-free survival by years of diabetes, identify factors associated with "
     "earlier CKD, assess whether insulin use and weight gain precede CKD, and quantify the "
     "effect of data leakage on machine-learning evaluations.", "Objectives")
para("Secondary analysis of a publicly available longitudinal dataset.", "Design")
para("BIRDEM General Hospital, Dhaka, Bangladesh.", "Setting")
para("400 adults with diabetes, each with 10 consecutive annual records (4000 records).",
     "Participants")
para("Time from diabetes diagnosis to first recorded CKD (Kaplan–Meier, Cox, time-varying "
     "Cox and discrete-time models with delayed entry). Secondary: discrimination and "
     "calibration of seven prediction models under nested cross-validation.",
     "Primary and secondary outcome measures")
para(f"CKD was recorded in 185 patients (46%). Within this case-enriched sample, the "
     f"cumulative proportion with CKD was {cum(10)} at 10 years and {cum(20)} at 20 years after "
     f"diagnosis. Higher BMI at first record ({hr(cox.loc['b_bmi'])} per SD) and regular "
     f"painkiller use ({hr(cox.loc['b_painkiller'])}) were associated with earlier CKD. Insulin "
     f"use in the previous year ({ci_tv(INS)}) and weight gain since the first record "
     f"({ci_tv(WT)} per kg) were associated with subsequent CKD. Splitting records rather than patients between training and test "
     f"sets inflated the AUC of a random forest from {a2.AUC_mean:.2f} to {a1.AUC_mean:.2f}. "
     f"With patient-level nested cross-validation, AUCs ranged from {auc_lo:.2f} to "
     f"{auc_hi:.2f}, and logistic regression ({lr.AUC_mean:.2f}) performed as well as the "
     f"machine-learning models.", "Results")
para("In this hospital cohort, insulin use and weight gain were followed by a higher hazard of "
     "recorded CKD, consistent with these changes marking worsening metabolic status. Data "
     "leakage substantially overstates the predictive performance of models built on "
     "repeated records from the same patients, and the outcome-dependent design of this "
     "dataset limits absolute risk estimates.", "Conclusions")

# ---------------------------------------------------------------- strengths box
doc.add_heading("Strengths and limitations of this study", level=1)
bullet("Survival analysis with diabetes duration as the time scale and delayed entry uses "
       "the year in which CKD was first recorded, which cross-sectional classifiers ignore.")
bullet("Insulin use and weight were modelled as time-varying exposures lagged by one year, "
       "and results were checked with a discrete-time model and several sensitivity analyses.")
bullet("The effect of data leakage on prediction performance was measured directly, and "
       "models were compared with nested cross-validation and calibration measures.")
bullet("Observation windows appear to have been placed according to outcome, and nearly half "
       "of the sample developed CKD, so absolute risks do not generalise to the clinic "
       "population.")
bullet("The dataset contains no laboratory measures (eGFR, albuminuria, HbA1c), CKD staging or "
       "medication details, and lifestyle factors were reported at interview and rarely "
       "changed.")

# ---------------------------------------------------------------- discussion
doc.add_heading("Discussion", level=1)
doc.add_heading("Principal findings", level=2)
para(f"In this 10-year longitudinal dataset of 400 patients with diabetes in Bangladesh, about "
     f"a quarter of patients had CKD recorded by 10 years of diabetes and about three quarters "
     f"by 20 years, although these proportions reflect a case-enriched sample. Higher BMI and "
     f"regular painkiller use at the first record were associated with earlier CKD. During "
     f"follow-up, insulin use in the previous year was associated with roughly twice the "
     f"hazard of recorded CKD, and each kilogram of weight gained since the first record with "
     f"about 11% higher hazard; both associations were consistent across modelling approaches "
     f"and sensitivity analyses. Prediction performance was modest when evaluated correctly: "
     f"splitting annual records rather than patients inflated the AUC from {a2.AUC_mean:.2f} "
     f"to {a1.AUC_mean:.2f}, and under nested cross-validation no machine-learning model "
     f"outperformed logistic regression.")

doc.add_heading("Comparison with other studies", level=2)
para("The association with BMI agrees with longitudinal evidence that obesity and weight gain "
     "are associated with incident CKD in type 2 diabetes[^7] and with a higher risk of renal "
     "events at higher BMI in a large trial cohort.[^8] Our time-varying estimate for weight "
     "gain extends this by showing that weight change recorded in one year was associated "
     "with CKD recorded in later years. The association with regular painkiller use is "
     "consistent with population-based evidence linking NSAIDs to reduced kidney function,[^9] "
     "although the dataset does not record which painkillers were used, and painkiller use "
     "could also reflect symptoms of early kidney disease or its complications.")
para("Insulin use should not be read as a cause of kidney damage. In type 2 diabetes, insulin "
     "is usually started when glycaemic control deteriorates on oral therapy, and longer or "
     "poorer glycaemic control is an established risk factor for CKD [CITATION NEEDED]. "
     "Without HbA1c, we cannot separate the effect of insulin from that of the hyperglycaemia "
     "that prompted it, so the association most plausibly marks worsening metabolic status "
     "(confounding by indication). Insulin initiation may nonetheless be a practical trigger "
     "for closer kidney monitoring where laboratory testing is limited.")
para("Hypertension at first record was associated with later rather than earlier CKD, which "
     "conflicts with the established role of hypertension in diabetic kidney disease, "
     "including in Bangladesh.[^3] Likely explanations are treatment of diagnosed hypertension "
     "with renin–angiotensin system blockers, which slow kidney disease in diabetes,[^6] closer "
     "monitoring of patients known to be hypertensive, and the outcome-dependent placement of "
     "observation windows. The dataset records neither antihypertensive drugs nor blood "
     "pressure, so we do not interpret this finding as protective.")
para(f"Earlier analyses of this dataset applied machine-learning classifiers to individual "
     f"annual records and reported high accuracy [CITATION NEEDED: Cahyono et al. and other "
     f"studies]. Our results suggest that such estimates are likely to be inflated: when "
     f"records from the same patient appear in both training and test sets, the model can "
     f"recognise patients from characteristics that do not change, and three supplied "
     f"variables summarise all ten years and so contain information from after the record "
     f"being classified. This form of leakage is a recognised source of over-optimistic "
     f"results in machine-learning research.[^13] Accuracy was also uninformative here, because "
     f"about 90% of records carry no CKD label. The lack of benefit of machine learning over "
     f"logistic regression for tabular clinical data is in line with a systematic review of "
     f"clinical prediction models.[^14] Calibration was poor for several models, including "
     f"logistic regression, for which tuning on AUC alone selected heavy penalisation that "
     f"compressed predictions towards the prevalence (calibration slope "
     f"{lr.calib_slope:.1f}). Models intended to give individual risks should therefore be "
     f"tuned and reported with calibration as well as discrimination.[^15]")

doc.add_heading("Strengths and limitations", level=2)
para("This study uses the longitudinal structure of the dataset rather than treating it as "
     "cross-sectional. Using diabetes duration as the time scale with delayed entry accounts "
     "for patients entering observation at different stages of diabetes, lagging the "
     "time-varying exposures by one year reduces the chance that exposures were recorded "
     "after kidney disease had begun, and the main findings were consistent in a "
     "discrete-time model that respects the annual assessment of CKD status. We verified "
     "the internal consistency of the data before analysis, excluded variables that contain "
     "future information, and reported prediction models according to TRIPOD+AI with "
     "nested cross-validation and calibration.")
para("The study has important limitations. First, the observation windows do not appear "
     "independent of the outcome: nearly half the sample developed CKD, and in 127 of 185 "
     "patients CKD was first recorded in the final record. Absolute risks are therefore "
     "specific to this sample, and hazard ratios may also be affected; the widespread "
     "violations of the proportional hazards assumption are consistent with this design. "
     "Second, the outcome was a recorded CKD status without eGFR, albuminuria or staging, "
     "and the dataset lacks HbA1c, blood pressure and medication details, leaving residual "
     "confounding likely. Third, lifestyle variables were reported at interview and almost "
     "never changed across the ten years, so they may reflect recall at the time of "
     "interview rather than true annual exposures, with potential for recall bias and "
     "reverse causation. Fourth, we found inconsistencies in the data (four patients with "
     "non-sequential ages and a near-duplicate pair), although excluding them did not "
     "change the results. Finally, the data come from a single tertiary centre, and the "
     "prediction models were not externally validated.")

doc.add_heading("Implications for practice and research", level=2)
para("Weight gain and the start of insulin therapy are recorded routinely and could prompt "
     "kidney function testing in settings where annual screening of every patient is not "
     "feasible, although this needs evaluation in a cohort with laboratory-confirmed CKD. "
     "For researchers, longitudinal clinical datasets should be analysed with methods that "
     "respect their time structure, and prediction models must be evaluated with patients, "
     "not records, as the unit of splitting. Prospective cohorts in Bangladesh with "
     "systematic eGFR and albuminuria measurement, glycaemic control and medication data "
     "are needed to estimate absolute CKD risk and to confirm these associations.")

doc.add_heading("Conclusion", level=2)
para("In this hospital cohort of patients with diabetes in Bangladesh, higher BMI, painkiller "
     "use, insulin use and weight gain were associated with earlier recorded CKD. Simple "
     "logistic regression predicted CKD as well as machine-learning models, and evaluating "
     "models on records rather than patients markedly overstated their performance.")

doc.add_heading("References (continuing from the Methods; verify each by DOI)", level=1)
for r in [
    "13.\tKapoor S, Narayanan A. Leakage and the reproducibility crisis in machine-learning-"
    "based science. Patterns. 2023;4(9):100804. doi:10.1016/j.patter.2023.100804",
    "14.\tChristodoulou E, Ma J, Collins GS, Steyerberg EW, Verbakel JY, Van Calster B. A "
    "systematic review shows no performance benefit of machine learning over logistic "
    "regression for clinical prediction models. J Clin Epidemiol. 2019;110:12–22. "
    "doi:10.1016/j.jclinepi.2019.02.004",
    "15.\tVan Calster B, McLernon DJ, van Smeden M, Wynants L, Steyerberg EW. Calibration: "
    "the Achilles heel of predictive analytics. BMC Med. 2019;17(1):230. "
    "doi:10.1186/s12916-019-1466-7",
]:
    para(r)

OUT.parent.mkdir(exist_ok=True)
doc.save(OUT)
print(f"Saved {OUT}")
