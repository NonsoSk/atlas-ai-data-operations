"""Render publication-ready summaries from the experiment artifacts. No fitting or imputation."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

base=Path("reports/research")
runs=json.loads((base/"simulations.json").read_text())["runs"][:4]
model=json.loads((base/"model-card.json").read_text())
budget=model["equal_review_capacity"]
fig,axes=plt.subplots(1,2,figsize=(11.5,4.5),layout="constrained")
fig.suptitle("Northstar planning and independent QA evaluation",fontweight="bold",fontsize=16)
ax=axes[0]
labels=["Baseline","Overtime","12 more reviewers","10-day extension"]
bars=ax.barh(labels,[r["expected_accepted"] for r in runs],color=["#78949c","#78949c","#167465","#78949c"])
ax.bar_label(bars,fmt="{:,.0f}",padding=3)
ax.axvline(50000,color="#344955",ls="--",lw=1)
ax.set_xlim(0,57000)
ax.set_title("Modeled volume by deadline")
ax.set_xlabel("Expected accepted tasks · 1,500 trials per plan")
ax.invert_yaxis()
ax=axes[1]
keys=["random","rules","isolation_forest","logistic"]
bars=ax.barh(["Random sample","Rules","Isolation Forest","Logistic regression"],[budget[k]["detected"] for k in keys],color=["#78949c","#78949c","#167465","#78949c"])
ax.bar_label(bars,padding=3)
ax.set_xlim(0,max(b.get_width() for b in bars)*1.2)
ax.set_title("Detected synthetic defects on held-out tasks")
ax.set_xlabel(f'Defects found at {budget["random"]["review_slots"]} review slots per policy')
ax.invert_yaxis()
for ax in axes:
 ax.spines[["top","right","left"]].set_visible(False)
 ax.tick_params(axis="y",length=0)
fig.text(.01,-.03,"Synthetic data • Portfolio simulation",fontsize=9,color="#415964")
fig.savefig(base/"research-figure.png",dpi=160,bbox_inches="tight")
