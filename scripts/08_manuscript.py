"""Step 8: assemble the full manuscript (drafts/Manuscript_BMJ_Open.docx).

Order: title page; abstract and strengths box; Introduction; Methods (tracked
changes accepted); Results (tables and figures); Discussion; Declarations;
References 1-15. Inputs: Introduction_BMJ_Open_v2.docx,
drafts/Methods_BMJ_Open_v2_tracked.docx, drafts/Results_BMJ_Open.docx,
drafts/Abstract_Discussion_BMJ_Open.docx. Rerun after editing any of them.
"""
import copy
import io
import re
import zipfile
from pathlib import Path

from docx import Document
from docx.enum.text import WD_BREAK
from docx.shared import Cm, Pt
from docxcompose.composer import Composer

ROOT = Path(__file__).resolve().parents[1]
DR = ROOT / "drafts"
import sys
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else DR / "Manuscript_BMJ_Open.docx"
REPO = "https://github.com/irinaktar2014-bit/diabetes-ckd-survival"
APP = "https://diabetes-ckd-survival-dmz4umtexygdubbeef4asy.streamlit.app/"

AUTHOR = "Irin Aktar"
NEW_REFS = {
    "Bash": "Bash LD, Selvin E, Steffes M, Coresh J, Astor BC. Poor glycemic control in "
            "diabetes and the risk of incident chronic kidney disease even in the absence of "
            "albuminuria and retinopathy: Atherosclerosis Risk in Communities (ARIC) Study. "
            "Arch Intern Med. 2008;168(22):2440–2447. doi:10.1001/archinte.168.22.2440",
    "Klein": "Klein JP, Moeschberger ML. Survival Analysis: Techniques for Censored and "
             "Truncated Data. 2nd ed. New York: Springer; 2003.",
}
AFFIL = "Independent researcher"
# personal contact details live in drafts/author_details.json (gitignored, never pushed)
_det = DR / "author_details.json"
_d = __import__("json").loads(_det.read_text(encoding="utf-8")) if _det.exists() else {}
EMAIL = _d.get("email", "[email address]")
ORCID = _d.get("orcid", "[ORCID iD]")


# ---------------------------------------------------------------- helpers
def accepted(path: Path) -> Document:
    """Open a .docx with all tracked changes accepted."""
    buf = io.BytesIO()
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/document.xml":
                x = data.decode("utf-8")
                x = re.sub(r"<w:del [^>]*>.*?</w:del>", "", x, flags=re.S)
                x = re.sub(r"<w:ins [^>]*>(.*?)</w:ins>", r"\1", x, flags=re.S)
                data = x.encode("utf-8")
            zout.writestr(item, data)
    buf.seek(0)
    return Document(buf)


def body_elems(doc):
    return [e for e in doc.element.body.iterchildren() if not e.tag.endswith("sectPr")]


def text_of(e) -> str:
    return "".join(t.text or "" for t in e.iter() if t.tag.endswith("}t"))


def cut_from(doc, start: str) -> None:
    """Remove the paragraph starting with `start` and everything after it."""
    hit = False
    for e in body_elems(doc):
        if not hit and text_of(e).startswith(start):
            hit = True
        if hit:
            e.getparent().remove(e)


def cut_before(doc, start: str) -> None:
    for e in body_elems(doc):
        if text_of(e).startswith(start):
            return
        e.getparent().remove(e)


def replace_text(doc, old: str, new: str) -> None:
    for p in doc.paragraphs:
        for r in p.runs:
            if old in r.text:
                r.text = r.text.replace(old, new)


def main_text_words(doc) -> int:
    """Words in body paragraphs, excluding headings, table/figure captions and notes."""
    n = 0
    for p in doc.paragraphs:
        t = p.text.strip()
        if not t or p.style.name.startswith("Heading") or re.match(r"(Table|Figure) \d", t):
            continue
        sizes = {r.font.size for r in p.runs if r.text.strip()}
        if sizes and all(s is not None and s <= Pt(10) for s in sizes):
            continue
        n += len(t.split())
    return n


def page_break(doc) -> None:
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# ---------------------------------------------------------------- parts
intro = accepted(DR / "Introduction_BMJ_Open_v3_tracked.docx")
intro_refs = [p.text for p in intro.paragraphs if re.match(r"\d+\.\t", p.text)]
cut_from(intro, "References")

methods = accepted(DR / "Methods_BMJ_Open_v2_tracked.docx")
methods_refs = [p.text for p in methods.paragraphs if re.match(r"\d+\.\t", p.text)]
cut_from(methods, "References")
replace_text(methods, "[repository URL]", REPO)
for p in methods.paragraphs:                      # drop the highlighted ethics placeholder
    rs = p.runs
    for k, r in enumerate(rs):
        if r.text.strip() == "[confirm with your institution]":
            r.text = ""
            if k > 0:
                rs[k - 1].text = rs[k - 1].text.rstrip()

results = Document(DR / "Results_BMJ_Open.docx")

absdisc = DR / "Abstract_Discussion_BMJ_Open.docx"
front = Document(absdisc)
title = [p.text for p in front.paragraphs][1]
cut_before(front, "Abstract")
cut_from(front, "Discussion")
disc = Document(absdisc)
disc_refs = [p.text for p in disc.paragraphs if re.match(r"\d+\.\t", p.text)]
cut_before(disc, "Discussion")
cut_from(disc, "References")

words = sum(main_text_words(d) for d in (intro, methods, results, disc))

# references: old numbers from the section drafts plus new keyed references,
# renumbered in order of first citation across the manuscript
OLD = {}
for r in intro_refs + methods_refs + disc_refs:
    num, _, txt = r.partition(".\t")
    OLD.setdefault(num, txt)
OLD.update(NEW_REFS)
order = []
cite_runs = []
for part in (intro, methods, disc):
    for p in part.paragraphs:
        for r in p.runs:
            if r.font.superscript and re.fullmatch(r"[\w]+(,[\w]+)*", r.text.strip()):
                keys = r.text.strip().split(",")
                if all(k in OLD for k in keys):
                    cite_runs.append((r, keys))
                    for k in keys:
                        if k not in order:
                            order.append(k)
newnum = {k: i + 1 for i, k in enumerate(order)}
for r, keys in cite_runs:
    r.text = ",".join(str(newnum[k]) for k in keys)
unused = [k for k in OLD if k not in newnum]
if unused:
    print("WARNING: references never cited:", unused)
ref_list = [f"{newnum[k]}.\t{OLD[k]}" for k in order]

# ---------------------------------------------------------------- title page
master = Document()
st = master.styles["Normal"]
st.font.name, st.font.size = "Calibri", Pt(11)
st.paragraph_format.space_after = Pt(6)
st.paragraph_format.line_spacing = 1.15
sec = master.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(sec, side, Cm(2.54))

t = master.add_paragraph()
r = t.add_run(title)
r.bold, r.font.size = True, Pt(16)
p = master.add_paragraph()
p.add_run(AUTHOR).bold = True
p = master.add_paragraph()
p.add_run(AFFIL)
master.add_paragraph()
for label, val in [("Correspondence to", f"{AUTHOR}; {EMAIL}"), ("ORCID", ORCID),
                   ("Word count", f"{words:,} (main text, excluding title page, abstract, "
                                  f"tables, figure legends and references)"),
                   ("Tables and figures", "4 tables, 4 figures; online supplementary tables "
                                          "S1–S3"),
                   ("Keywords", "Chronic renal failure; Diabetes & endocrinology; "
                                "Epidemiology; Statistics & research methods; Bangladesh")]:
    p = master.add_paragraph()
    p.add_run(f"{label}: ").bold = True
    p.add_run(val)
page_break(master)

comp = Composer(master)
comp.append(front)
page_break(comp.doc)
for part in (intro, methods, results, disc):
    comp.append(part)

# ---------------------------------------------------------------- declarations
doc = comp.doc
doc.add_heading("Declarations", level=1)
for head, txt in [
    ("Contributors", f"{AUTHOR} conceived and designed the study, carried out all analyses, "
                     f"interpreted the results and wrote the manuscript. {AUTHOR} is the "
                     f"guarantor and accepts full responsibility for the work."),
    ("Use of artificial intelligence", "Claude (Anthropic), an AI assistant, was used to help "
     "write and check the analysis code and to draft and edit parts of the manuscript text. "
     "The author reviewed and verified all code, results and text and takes full "
     "responsibility for the content. [Edit to describe your actual use.]"),
    ("Funding", "The author has not declared a specific grant for this research from any "
                "funding agency in the public, commercial or not-for-profit sectors."),
    ("Competing interests", "None declared."),
    ("Patient consent for publication", "Not applicable."),
    ("Data availability statement", "Data are available in a public, open access "
     "repository. The dataset is available from Mendeley Data (doi:10.17632/hjkzgbxgv5.2) "
     f"under a CC BY 4.0 licence. All analysis code is available at {REPO}. An interactive "
     f"research demonstration (not for clinical use) is available at {APP}."),
]:
    p = doc.add_paragraph()
    p.add_run(f"{head}. ").bold = True
    p.add_run(txt)

doc.add_heading("References", level=1)
for r in ref_list:
    doc.add_paragraph(r)

comp.save(OUT)
print(f"Title: {title}\nMain-text words: {words}\nReferences: {len(ref_list)}\nSaved {OUT}")
