import numpy as np, pandas as pd, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from lifelines import KaplanMeierFitter
import importlib.util
spec=importlib.util.spec_from_file_location("s2","scripts/02_table1_km_cox.py"); s2=importlib.util.module_from_spec(spec); spec.loader.exec_module(s2)
p=s2.p; XMAX=25; TIMES=[5,10,15,20,25]
plt.rcParams.update({"font.size":9,"font.family":"DejaVu Sans"})
fig,axes=plt.subplots(2,3,figsize=(11,5.6),sharex="col",gridspec_kw={"height_ratios":[3.2,1],"hspace":0.08,"wspace":0.32})
groups=[("All patients",None,{}),("By sex","b_male",{0:"Women",1:"Men"}),("By hypertension at first record","b_htn",{0:"No",1:"Yes"})]
cols=["#1f4e79","#c0504d"]
for j,(title,col,labels) in enumerate(groups):
    ax,tb=axes[0,j],axes[1,j]
    subs=[("All",p)] if col is None else [(labels[v],p[p[col]==v]) for v in (0,1)]
    for i,(lab,s) in enumerate(subs):
        k=KaplanMeierFitter().fit(s.t_exit,s.event,entry=s.t_entry,label=lab)
        k.plot_survival_function(ax=ax,ci_show=True,color=cols[i] if col else cols[0],ci_alpha=.15)
        n=[int(((s.t_entry<max(t,1e-9))&(s.t_exit>=t)).sum()) for t in TIMES]
        tb.text(-0.8,0.78-0.42*i,lab,ha="right",va="center",color=cols[i] if col else cols[0])
        for t,v in zip(TIMES,n): tb.text(t,0.78-0.42*i,str(v),ha="center",va="center")
    ax.set_title(title if col is None else f"{title} (log-rank p={s2.logrank_delayed(col):.2f})")
    ax.set_xlim(0,XMAX); ax.set_ylim(0,1.02); ax.set_xlabel("")
    if j==0: ax.set_ylabel("Proportion free of recorded CKD")
    ax.grid(alpha=.25)
    tb.set_xlim(0,XMAX); tb.set_ylim(0,1); tb.set_yticks([]); tb.set_xticks(TIMES)
    for sp in ("top","right","left"): tb.spines[sp].set_visible(False)
    tb.set_xlabel("Years since diabetes diagnosis"); 
    if j==0: tb.text(12.5,0.98,"Number at risk",ha="center",fontsize=8,style="italic")
fig.savefig("results/revfig/fig1_km.png",dpi=200,bbox_inches="tight")
