import numpy as np, pandas as pd, matplotlib, shutil; matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.size":9})
F="results/revfig/"; shutil.copy("results/figures/fig2_forest.png",F+"fig2_forest.png")
L=pd.read_csv("results/revision/leak2x2_raw.csv")
fig,ax=plt.subplots(figsize=(6.2,3.6))
order=[("Random records","All variables"),("Random records","Summary variables removed"),("Whole patients","All variables"),("Whole patients","Summary variables removed")]
cols=["#c0504d","#e8a09d","#1f4e79","#7fa6cc"]; rng=np.random.default_rng(1)
for i,(s,v) in enumerate(order):
    d=L[(L.split==s)&(L["vars"]==v)].groupby("repeat").AUC.mean()
    ax.scatter(np.full(len(d),i)+rng.uniform(-.12,.12,len(d)),d,color=cols[i],s=14,alpha=.8,zorder=3)
    ax.hlines(d.mean(),i-.28,i+.28,color="black",lw=2,zorder=4); ax.text(i,d.mean()+0.02,f"{d.mean():.2f}",ha="center",fontsize=9,fontweight="bold")
ax.axhline(.5,ls="--",c="grey"); ax.set_xticks(range(4)); ax.set_xticklabels(["Random records\nall variables","Random records\nsummary variables\nremoved","Whole patients\nall variables","Whole patients\nsummary variables\nremoved"],fontsize=8)
ax.set_ylabel("Test AUC"); ax.set_ylim(.55,1.0); ax.grid(axis="y",alpha=.25)
fig.tight_layout(); fig.savefig(F+"fig3_leakage.png",dpi=200); plt.close(fig)
try:
    z=np.load("results/revision/oof.npz"); y=z["y"]; names=[k for k in z.files if k!="y"]
    fig,axs=plt.subplots(2,4,figsize=(8.6,4.6),sharex=True,sharey=True)
    for a,n in zip(axs.ravel(),names):
        o=z[n]
        pts=[]
        for r in range(o.shape[0]):
            b=pd.qcut(o[r],10,labels=False,duplicates="drop"); d=pd.DataFrame({"p":o[r],"y":y,"b":b}).groupby("b").mean(); pts.append(d.values)
        m=np.mean(pts,axis=0); a.plot([0,1],[0,1],"--",c="grey",lw=1); a.plot(m[:,0],m[:,1],"o-",ms=3,c="#1f4e79")
        a.set_title(n,fontsize=8.5); a.set_xlim(0,1); a.set_ylim(0,1); a.grid(alpha=.2)
    for a in axs.ravel()[len(names):]: a.axis("off")
    fig.supxlabel("Predicted probability (deciles)",fontsize=9); fig.supylabel("Observed proportion with CKD",fontsize=9)
    fig.tight_layout(); fig.savefig(F+"fig4_calibration.png",dpi=200); plt.close(fig)
except Exception as e: print("fig4 skipped",e)
