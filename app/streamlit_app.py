"""Research demo: CKD in patients with diabetes (BIRDEM longitudinal dataset).

NOT FOR CLINICAL USE. Run locally from the project root:
    .venv/Scripts/streamlit run app/streamlit_app.py
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

APP = Path(__file__).resolve().parent
ROOT = APP.parent
TAB = ROOT / "results" / "tables"
FIG = ROOT / "results" / "figures"
REV = ROOT / "results" / "revision"
REVFIG = ROOT / "results" / "revfig"

st.set_page_config(page_title="Diabetes and CKD: research demo", layout="wide")


@st.cache_data
def load_model() -> dict:
    return json.loads((APP / "model.json").read_text(encoding="utf-8"))


M = load_model()

LABELS = {
    "b_male": "Male sex", "b_job_intermediate": "Intermediate work",
    "b_job_heavy": "Heavy work", "b_fam_hist": "Family history of diabetes",
    "b_age": "Age", "b_dm_years": "Years since diabetes diagnosis", "b_bmi": "BMI",
    "b_calories": "Daily calorie intake", "b_diet": "Follows suggested diet",
    "b_oral_med": "Oral diabetes medication", "b_insulin": "Uses insulin",
    "b_htn": "Hypertension", "b_heart_dis": "Heart disease",
    "b_sleep_ok": "Sleeps enough", "b_water_ok": "Drinks enough water",
    "b_smoke": "Smokes", "b_zarda_betel": "Uses zarda or betel leaf",
    "b_walk": "Walks regularly", "b_urinate_ok": "Urinates normally",
    "b_uti": "Urinary tract infection", "b_painkiller": "Regular painkiller use",
}

st.title("Chronic kidney disease in people with diabetes: research demo")
st.error(
    "**Research demonstration only. Not for clinical use.** This tool illustrates a "
    "research paper. It has not been externally validated, it was built on a sample in "
    "which almost half of patients developed CKD, and it must not be used to make decisions "
    "about any person's care.", icon="⚠️")

tab_risk, tab_find, tab_leak, tab_about = st.tabs(
    ["Model explorer", "Study findings", "Why data leakage matters", "About"])

# ------------------------------------------------------------------ model explorer
with tab_risk:
    st.markdown(
        "Enter the characteristics recorded at a patient's **first annual visit**. The model "
        "shows how this profile compares with the **average patient in the study sample**. "
        "It does not give a risk for any real patient: the sample was selected so that almost "
        "half of patients had CKD, and the observation windows were placed around the outcome.")
    with st.form("inputs"):
        c1, c2, c3 = st.columns(3)
        with c1:
            st.subheader("Person")
            sex = st.radio("Sex", ["Female", "Male"], horizontal=True)
            age = st.number_input("Age (years)", 16, 80, 46)
            dm = st.number_input("Years since diabetes diagnosis", 1, 32, 1)
            job = st.selectbox("Type of work", ["Light/normal", "Intermediate", "Heavy"])
            fam = st.checkbox("Family history of diabetes")
        with c2:
            st.subheader("Body and diet")
            height = st.number_input("Height (cm)", 130.0, 185.0, 157.5, step=0.5)
            weight = st.number_input("Weight (kg)", 30.0, 95.0, 60.0, step=0.5)
            cal = st.select_slider("Daily calorie intake (kcal)",
                                   options=list(range(1000, 2500, 100)), value=1400)
            diet = st.checkbox("Follows suggested diet", value=True)
            walk = st.checkbox("Walks regularly", value=True)
            sleep = st.checkbox("Sleeps enough", value=True)
            water = st.checkbox("Drinks enough water", value=True)
        with c3:
            st.subheader("Treatment and health")
            oral = st.checkbox("Oral diabetes medication", value=True)
            insulin = st.checkbox("Uses insulin")
            htn = st.checkbox("Hypertension")
            heart = st.checkbox("Heart disease")
            smoke = st.checkbox("Smokes")
            zarda = st.checkbox("Uses zarda or betel leaf")
            urin = st.checkbox("Urinates normally", value=True)
            uti = st.checkbox("Urinary tract infection")
            pain = st.checkbox("Regular painkiller use")
        go = st.form_submit_button("Estimate", type="primary")

    bmi = weight / (height / 100) ** 2
    x = {"b_male": sex == "Male", "b_job_intermediate": job == "Intermediate",
         "b_job_heavy": job == "Heavy", "b_fam_hist": fam, "b_age": age, "b_dm_years": dm,
         "b_bmi": bmi, "b_calories": cal, "b_diet": diet, "b_oral_med": oral,
         "b_insulin": insulin, "b_htn": htn, "b_heart_dis": heart, "b_sleep_ok": sleep,
         "b_water_ok": water, "b_smoke": smoke, "b_zarda_betel": zarda, "b_walk": walk,
         "b_urinate_ok": urin, "b_uti": uti, "b_painkiller": pain}
    v = np.array([float(x[f]) for f in M["features"]])
    z = (v - np.array(M["mean"])) / np.array(M["scale"])
    contrib = z * np.array(M["coef"])
    lp = M["intercept"] + contrib.sum()
    prob = 1 / (1 + np.exp(-lp))

    st.divider()
    r1, r2 = st.columns([1, 2])
    with r1:
        rel = prob / M["prevalence"]
        band = ("lower than" if rel < 0.85 else "higher than" if rel > 1.15
                else "similar to")
        st.metric("Relative score (average patient in the sample = 1.0)", f"{rel:.1f}×",
                  f"{band} the sample average", delta_color="off")
        st.warning("This score compares profiles within one hospital research sample. "
                   "It is **not** a probability of CKD and must not be read as a risk "
                   "for any patient.", icon="⚠️")
        st.caption(f"BMI from height and weight: {bmi:.1f} kg/m²")
        cv = M["cv"]
        st.caption(
            f"Internal validation ({cv['scheme']}): AUC {cv['AUC']:.2f}, Brier score "
            f"{cv['Brier']:.3f}, calibration slope {cv['calibration_slope']:.2f}. An AUC of "
            f"0.74 means the model separates patients only moderately well.")
    with r2:
        st.markdown("**What moved this estimate** (compared with an average patient in the "
                    "sample; log-odds scale)")
        d = pd.DataFrame({"factor": [LABELS[f] for f in M["features"]], "effect": contrib})
        d = d[d.effect.abs() > 0.02].sort_values("effect")
        if d.empty:
            st.write("All inputs are close to the sample average.")
        else:
            st.bar_chart(d.set_index("factor"), horizontal=True, y_label="",
                         x_label="Pushes estimate down  ←  →  pushes estimate up")
    st.info(
        "These are associations in one hospital sample, not causes. For example, insulin use "
        "most likely marks harder-to-control diabetes, and the lower estimate with "
        "hypertension probably reflects treatment or monitoring, not protection.")

# ------------------------------------------------------------------ findings
with tab_find:
    st.markdown("Survival analysis of 400 patients, each with 10 annual records, using years "
                "since diabetes diagnosis as the time scale.")
    km = pd.read_csv(TAB / "km_summary.csv")
    ov = km[(km.panel == "Overall") & (km.years.isin([10, 15]))]
    cols = st.columns(2)
    for c, (_, r) in zip(cols, ov.iterrows()):
        c.metric(f"CKD recorded by {r.years} years of diabetes",
                 f"{100 * r.cum_incidence:.0f}%",
                 f"95% CI {100 * r.lo95:.0f}–{100 * r.hi95:.0f}%", delta_color="off")
    st.caption("Specific to this case-enriched sample; not population risk.")
    st.image(str(REVFIG / "fig1_km.png"), caption="Kaplan–Meier curves (figure 1 of the paper)")

    st.subheader("Changes during follow-up")
    wc = pd.read_csv(REV / "window_checks.csv")
    wa = pd.read_csv(REV / "window_alt.csv")
    def hr(df, model, term):
        r = df[(df.model == model) & (df.term == term)].iloc[0]
        return f"{r.HR:.2f} ({r.lo:.2f} to {r.hi:.2f})"
    st.table(pd.DataFrame([
        {"Exposure": "Insulin use in the previous year",
         "Main model": hr(wc, "A. Main model (as in the manuscript)", "ins"),
         "Check for the record-window design": hr(wa, "final-record indicator", "ins") + " (final-record indicator added)"},
        {"Exposure": "Weight change, per kg",
         "Main model": hr(wc, "A. Main model (as in the manuscript)", "wc") + " (since first record)",
         "Check for the record-window design": hr(wc, "C. Year-on-year weight change", "dwc") + " (year-on-year change)"},
    ]).set_index("Exposure"))
    st.caption("Hazard ratios from time-varying Cox models. Both associations shrink once the "
               "outcome-dependent record windows are allowed for, so they are tentative; reverse "
               "causation is likely for insulin.")
    st.image(str(REVFIG / "fig2_forest.png"), width=520,
             caption="Factors at the first visit (multivariable Cox model, figure 2)")

# ------------------------------------------------------------------ leakage
with tab_leak:
    st.markdown(
        "Each patient appears 10 times in the dataset, once per year. If those rows are "
        "split **at random** into training and test sets, the model is tested on patients it "
        "has already seen, and some columns (average age, average weight, BMI) are averages "
        "over all 10 years, so they contain future information. The result looks far better "
        "than it really is.")
    lk = pd.read_csv(REV / "leak2x2.csv")
    c = st.columns(4)
    for col, (_, r) in zip(c, lk.iterrows()):
        col.metric(f"{r.split}, {r.vars.lower()}", f"AUC {r['mean']:.2f}",
                   f"SD {r['std']:.2f}", delta_color="off")
    st.image(str(REVFIG / "fig3_leakage.png"), width=650)
    st.markdown(
        "Random forest AUC under each combination of splitting (random records or whole "
        "patients) and variables (all, or the three ten-year summary variables removed). "
        "Holding out whole patients is what matters most.")
    st.subheader("Seven models, evaluated correctly (one row per patient, nested CV)")
    ml = pd.read_csv(REV / "nested_summary.csv")
    st.dataframe(
        ml[["model", "AUC_mean", "balanced_accuracy_mean", "Brier_mean", "calib_slope"]]
        .rename(columns={"model": "Model", "AUC_mean": "AUC",
                         "balanced_accuracy_mean": "Balanced accuracy",
                         "Brier_mean": "Brier score", "calib_slope": "Calibration slope"}),
        hide_index=True)
    st.caption("No machine-learning model beat logistic regression on AUC.")

# ------------------------------------------------------------------ about
with tab_about:
    st.markdown(f"""
**Data.** Anan A, *et al.* A dataset of demographic and lifestyle risk factors for assessing
chronic kidney disease development in diabetic patients. *Data in Brief* 2026;64:112414.
doi:10.1016/j.dib.2025.112414. Mendeley Data doi:10.17632/hjkzgbxgv5.2 (CC BY 4.0).
400 patients at BIRDEM General Hospital, Dhaka, Bangladesh, 10 annual records each.

**Model in the explorer.** Logistic regression on the 21 factors recorded at the first visit,
with L2 penalty (C = {M['C']}) chosen by cross-validation so that predicted probabilities are
well calibrated. Fitted on all {M['n_patients']} patients ({M['n_events']} with CKD).

**Main limitations.**
- The sample is case-enriched (46% developed CKD) and observation windows appear to have been
  placed around the outcome, so probabilities do not apply to the general clinic population.
- CKD status has no eGFR, albuminuria or staging; HbA1c, blood pressure and medication details
  are not available.
- Lifestyle factors were reported at interview and rarely changed over the 10 years.
- No external validation.

**Paper.** Preprint link to be added.
""")
