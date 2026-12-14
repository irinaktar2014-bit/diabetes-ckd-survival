"""Step 7: online supplementary tables (drafts/Supplement_BMJ_Open.docx).

Table S1: patients in whom each variable changed across their ten annual records;
Table S2: proportional-hazards check; Table S3: full time-varying models.
S1 detail: number of patients in whom each variable changed across their ten annual
records, overall and by whether CKD was recorded.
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
OUT = ROOT / "drafts" / "Supplement_BMJ_Open.docx"
TAB = ROOT / "results" / "tables"

long = pd.read_csv(ROOT / "data" / "long.csv")
ckd_pids = set(long.loc[long.ckd == 1, "pid"])

# (column, label, group)
VARS = [
    ("sex", "Sex", "Demographic and anthropometric"),
    ("job", "Type of work", "Demographic and anthropometric"),
    ("fam_hist", "Family history of diabetes", "Demographic and anthropometric"),
    ("height_cm", "Height", "Demographic and anthropometric"),
    ("weight_kg", "Weight", "Demographic and anthropometric"),
    ("diet", "Follows suggested diet", "Treatment"),
    ("oral_med", "Oral diabetes medication", "Treatment"),
    ("insulin", "Insulin", "Treatment"),
    ("htn", "Hypertension", "Comorbidity"),
    ("heart_dis", "Heart disease", "Comorbidity"),
    ("sleep_ok", "Sufficient sleep", "Lifestyle"),
    ("water_ok", "Sufficient water intake", "Lifestyle"),
    ("smoke", "Smoking", "Lifestyle"),
    ("zarda_betel", "Zarda or betel leaf", "Lifestyle"),
    ("walk", "Walks regularly", "Lifestyle"),
    ("calories", "Calorie intake", "Lifestyle"),
    ("urinate_ok", "Urinates normally", "Urinary and medication"),
    ("uti", "Urinary tract infection", "Urinary and medication"),
    ("painkiller", "Regular painkiller use", "Urinary and medication"),
]
BINARY_DIRECTION = {"diet", "oral_med", "insulin", "htn", "heart_dis", "sleep_ok", "water_ok",
                    "smoke", "zarda_betel", "walk", "urinate_ok", "uti", "painkiller"}


def table_s1() -> pd.DataFrame:
    g = long.sort_values(["pid", "visit"]).groupby("pid")
    n_all, n_ckd = long.pid.nunique(), len(ckd_pids)
    n_no = n_all - n_ckd
    rows = []
    for col, lab, grp in VARS:
        changed = g[col].nunique() > 1
        ids = set(changed[changed].index)
        k_all, k_ckd = len(ids), len(ids & ckd_pids)
        k_no = k_all - k_ckd
        if col in BINARY_DIRECTION:
            first, last = g[col].first(), g[col].last()
            up = int(((first == 0) & (last == 1)).sum())
            down = int(((first == 1) & (last == 0)).sum())
            direction = f"{up} / {down}"
        else:
            direction = "—"
        rows.append({"group": grp, "Variable": lab,
                     "All": f"{k_all} ({100 * k_all / n_all:.1f})",
                     "CKD": f"{k_ckd} ({100 * k_ckd / n_ckd:.1f})",
                     "No CKD": f"{k_no} ({100 * k_no / n_no:.1f})",
                     "No→Yes / Yes→No": direction})
    df = pd.DataFrame(rows)
    df.to_csv(TAB / "supp_s1_within_patient_change.csv", index=False)
    return df, n_all, n_ckd, n_no


def shade(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    for k, v in (("w:val", "clear"), ("w:color", "auto"), ("w:fill", fill)):
        sh.set(qn(k), v)
    tcPr.append(sh)


def write_cell(c, text, bold=False, italic=False, center=False, size=9):
    c.text = ""
    p = c.paragraphs[0]
    r = p.add_run(text)
    r.bold, r.italic, r.font.size = bold, italic, Pt(size)
    p.paragraph_format.space_after = Pt(0)
    if center:
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER


doc = Document()
st = doc.styles["Normal"]
st.font.name, st.font.size = "Calibri", Pt(11)
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(sec, side, Cm(2.54))

doc.add_heading("Online supplementary material", level=1)

df, n_all, n_ckd, n_no = table_s1()
cap = doc.add_paragraph()
cap.add_run("Table S1. ").bold = True
cap.add_run("Patients in whom each variable changed at least once across their ten annual "
            "records, overall and by whether CKD was recorded during follow-up")
head = ["Variable", f"All (n={n_all})\nn (%)", f"CKD (n={n_ckd})\nn (%)",
        f"No CKD (n={n_no})\nn (%)", "Change from first to last record\nNo→Yes / Yes→No"]
widths = [5.2, 2.5, 2.5, 2.5, 3.2]
groups = list(dict.fromkeys(df.group))
tb = doc.add_table(rows=1, cols=len(head))
tb.style = "Table Grid"
tb.alignment = WD_TABLE_ALIGNMENT.CENTER
for j, h in enumerate(head):
    write_cell(tb.rows[0].cells[j], h, bold=True, center=j > 0)
    shade(tb.rows[0].cells[j], "D9D9D9")
for grp in groups:
    cells = tb.add_row().cells
    merged = cells[0].merge(cells[-1])
    write_cell(merged, grp, italic=True)
    shade(merged, "F2F2F2")
    for _, r in df[df.group == grp].iterrows():
        cells = tb.add_row().cells
        for j, key in enumerate(["Variable", "All", "CKD", "No CKD", "No→Yes / Yes→No"]):
            write_cell(cells[j], r[key], center=j > 0)
for row in tb.rows:
    for j, c in enumerate(row.cells):
        c.width = Cm(widths[min(j, len(widths) - 1)])

note = doc.add_paragraph()
note.paragraph_format.space_before = Pt(4)
nr = note.add_run(
    "A variable was counted as changed if it took more than one value across a patient's ten "
    "records, including records after CKD was first recorded. The last column compares the "
    "first and last records only, so patients whose value changed and changed back are not "
    "counted there. Weight was recorded to the nearest kilogram, so small fluctuations count "
    "as changes. Type of work changed in one patient (ID 217). Average age, average weight "
    "and supplied BMI are summaries over all ten records and are not shown.")
nr.font.size = Pt(9)

def simple_table(title_bold: str, title: str, head: list[str], rows: list[list[str]],
                 widths: list[float], note: str) -> None:
    doc.add_page_break()
    cap = doc.add_paragraph()
    cap.add_run(title_bold).bold = True
    cap.add_run(title)
    t = doc.add_table(rows=1, cols=len(head))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for j, h in enumerate(head):
        write_cell(t.rows[0].cells[j], h, bold=True, center=j > 0)
        shade(t.rows[0].cells[j], "D9D9D9")
    for r in rows:
        cells = t.add_row().cells
        for j, v in enumerate(r):
            write_cell(cells[j], v, center=j > 0)
    for row in t.rows:
        for j, c in enumerate(row.cells):
            c.width = Cm(widths[j])
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(4)
    p.add_run(note).font.size = Pt(9)


COX_LABEL = {"b_male": "Male sex", "b_job_intermediate": "Intermediate work (vs light)",
             "b_job_heavy": "Heavy work (vs light)", "b_fam_hist": "Family history of diabetes",
             "b_age": "Age (per SD)", "b_bmi": "BMI (per SD)",
             "b_diet": "Follows suggested diet", "b_oral_med": "Oral diabetes medication",
             "b_insulin": "Insulin", "b_htn": "Hypertension", "b_heart_dis": "Heart disease",
             "b_sleep_ok": "Sufficient sleep", "b_water_ok": "Sufficient water intake",
             "b_smoke": "Smoking", "b_zarda_betel": "Zarda or betel leaf",
             "b_walk": "Walks regularly", "b_urinate_ok": "Urinates normally",
             "b_uti": "Urinary tract infection", "b_painkiller": "Regular painkiller use",
             "b_calories": "Calorie intake (per SD)"}


def pfmt(p: float) -> str:
    return "<0.001" if p < 0.001 else f"{p:.3f}"


# ---------------------------------------------------------------- Table S2
ph = pd.read_csv(TAB / "ph_check.txt", sep=r"\s+", skiprows=2, names=["covariate", "rho", "p"])
cox = pd.read_csv(TAB / "cox_baseline.csv").set_index("covariate")
rows_s2 = [[COX_LABEL[r.covariate], f"{cox.loc[r.covariate, 'HR']:.2f}", f"{r.rho:.2f}",
            pfmt(r.p), "Yes" if r.p < 0.05 else "No"] for r in ph.itertuples()]
n_viol = int((ph.p < 0.05).sum())
simple_table(
    "Table S2. ", "Assessment of the proportional hazards assumption in the multivariable Cox "
    "model of factors at the first record (main model, table 2)",
    ["Factor at first record", "HR", "Spearman ρ", "p", "Evidence of non-proportional hazards "
     "(p<0.05)"],
    rows_s2, [5.6, 1.6, 2.2, 1.9, 4.6],
    f"Schoenfeld residuals from the main model refitted in statsmodels PHReg (Efron ties, "
    f"delayed entry) were correlated with the rank of event time among the 185 events. A "
    f"negative ρ indicates that the hazard ratio decreases with longer diabetes duration, and "
    f"a positive ρ that it increases. {n_viol} of {len(ph)} covariates "
    f"showed evidence of non-proportional hazards; their HRs should be read as averages over "
    f"follow-up. This pattern is consistent with the outcome-dependent placement of the "
    f"observation windows (see Discussion).")

# ---------------------------------------------------------------- Table S3
specs = [("tv_cox_lag1.csv", "Time-varying Cox, previous record (main)"),
         ("cloglog_lag1.csv", "Discrete-time model, previous record"),
         ("tv_cox_unlagged.csv", "Time-varying Cox, same record"),
         ("tv_cox_lag1_qc_excluded.csv", "Time-varying Cox, flagged patients excluded")]


def key(v: str) -> str:
    return (v.replace(" (same record)", "").replace(" (previous record)", "")
             .replace(" at first record", ""))


mods = []
for fname, _ in specs:
    t = pd.read_csv(TAB / fname)
    t["key"] = t.variable.map(key)
    mods.append(t.set_index("key"))
order = list(mods[0].index)
LAB3 = {"Insulin": "Insulin use (time-varying)",
        "Weight change since first record, per kg": "Weight change since first record, per kg "
        "(time-varying)", "Family history": "Family history of diabetes",
        "Oral medication": "Oral diabetes medication", "Painkiller use": "Regular painkiller use",
        "Smoking": "Smoking", "Intermediate work": "Intermediate work (vs light)",
        "Heavy work": "Heavy work (vs light)", "Age (per SD)": "Age (per SD)", "BMI (per SD)": "BMI (per SD)"}
rows_s3 = []
for k in order:
    cells = [LAB3.get(k, k)]
    for m in mods:
        r = m.loc[k]
        cells.append(f"{r.HR:.2f} ({r.CI_low:.2f} to {r.CI_high:.2f})")
    rows_s3.append(cells)
simple_table(
    "Table S3. ", "Full results of the time-varying analyses of insulin use and weight change "
    "(aim 3): hazard ratios (95% CI) for all covariates",
    ["Variable"] + [s[1] for s in specs], rows_s3, [4.2, 2.9, 2.9, 2.9, 2.9],
    "Counting-process data with one interval per annual record, follow-up ending at the first "
    "CKD record; time scale years since diabetes diagnosis. Main, discrete-time and same-record "
    "models: 400 patients, 3799 patient-years, 185 events; flagged patients excluded: 395 "
    "patients, 3749 patient-years, 182 events. Insulin and weight change are time-varying, "
    "taken from the previous annual record (own record for the first interval) except in the "
    "same-record model; all other covariates are fixed at the first record. Discrete-time "
    "model: complementary log–log link, B-spline of diabetes duration (4 df), cluster-robust "
    "SEs by patient. Age, BMI and calorie intake standardised (per SD).")

OUT.parent.mkdir(exist_ok=True)
doc.save(OUT)
print(df.to_string(index=False))
print("\nS2:"); [print(r) for r in rows_s2]
print("\nS3:"); [print(r) for r in rows_s3]
print(f"Saved {OUT}")
