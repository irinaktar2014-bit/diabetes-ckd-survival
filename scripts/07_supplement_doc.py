"""Step 7: online supplementary tables (drafts/Supplement_BMJ_Open.docx).

Table S1: number of patients in whom each variable changed across their ten annual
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

OUT.parent.mkdir(exist_ok=True)
doc.save(OUT)
print(df.to_string(index=False))
print(f"Saved {OUT}")
