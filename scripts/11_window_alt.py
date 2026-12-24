import sys; sys.argv=['x']
exec(open('scripts/10_revision_tv.py').read().split('# A. window-position checks')[0])
pp["ins"]=pp.ins_l1; pp["wc"]=pp.w_l1; pp["dwc"]=pp.dw_l1
pp["final"]=(pp.visit==10).astype(int)
pp["v46"]=pp.visit.between(4,6).astype(int); pp["v79"]=pp.visit.between(7,9).astype(int)
print(pp.groupby("visit").event.agg(['sum','size']).T.to_string())
out=[]
for label,expo in [("final-record indicator",["ins","wc","final"]),("final-record indicator, yearly wt change",["ins","dwc","final"]),
                   ("visit bands (1-3 ref, 4-6, 7-9, 10)",["ins","wc","v46","v79","final"]),("visit bands, yearly wt change",["ins","dwc","v46","v79","final"])]:
    s=fit(pp,expo)
    for v in ["ins","wc","dwc"]:
        if v in expo:
            r=s.loc[v]; out.append(dict(model=label,term=v,HR=r["exp(coef)"],lo=r["exp(coef) lower 95%"],hi=r["exp(coef) upper 95%"],p=r["p"]))
O=pd.DataFrame(out); O.to_csv(OUT/"window_alt.csv",index=False); print(O.round(3).to_string())
# new starts with final indicator
d=pp[pp.b_insulin==0]
s=fit(d,["ins_l1","wc","final"]); print("new starts + final:",s.loc["ins_l1",["exp(coef)","exp(coef) lower 95%","exp(coef) upper 95%","p"]].round(3).tolist())
s=fit(d,["ins_l1","dwc","final"]); print("new starts + final, dwc:",s.loc["ins_l1",["exp(coef)","exp(coef) lower 95%","exp(coef) upper 95%","p"]].round(3).tolist())
d9=pp[(pp.visit<=9)&(pp.b_insulin==0)]
s=fit(d9,["ins_l1","wc"]); print("new starts censored at 9:",int(d9.event.sum()),s.loc["ins_l1",["exp(coef)","exp(coef) lower 95%","exp(coef) upper 95%","p"]].round(3).tolist())
