"""Independently fit audit models. The operational database and simulation labels are read only."""
import argparse
import hashlib
import json
import math
import re
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
import sklearn
from sklearn.ensemble import IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, confusion_matrix, f1_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[2]
FEATURES = ["difficulty", "minutes", "latency", "evidence_length", "answer_length", "missing_evidence", "missing_tool", "identifier"]
SEEDS = [11, 23, 42, 71, 101]
PII = re.compile(r"\b[\w.+%-]+@[\w.-]+\.[a-z]{2,}\b|\b\d{3}-\d{2}-\d{4}\b", re.I)


def read_frame(path):
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as c:
        text, digest = c.execute("select payload,sha256 from world_manifest where id=1").fetchone()
        assert hashlib.sha256(text.encode()).hexdigest() == digest
        manifest = json.loads(text)
        c.create_function("contains_identifier", 2, lambda x, y: bool(PII.search((x or "").strip()+" "+(y or "").strip())))
        data = pd.read_sql_query("""select a.id,a.task_id,a.contributor_id,w.template_id,w.domain_id,w.cohort,w.guideline_version,
            substr(a.submitted_at,1,10) as day,w.difficulty,a.active_minutes as minutes,a.tool_latency_ms as latency,
            length(trim(a.evidence)) as evidence_length,length(trim(a.answer)) as answer_length,
            length(trim(a.evidence))=0 as missing_evidence,length(trim(a.tool))=0 as missing_tool,
            contains_identifier(a.answer,a.evidence) as identifier from attempts a join work_items w on w.id=a.task_id
            order by a.submitted_at,a.id""", c)
    labelpath = path.with_name(path.name + ".evaluation.sqlite")
    with sqlite3.connect(labelpath.resolve().as_uri() + "?mode=ro", uri=True) as c:
        target = pd.read_sql_query("select attempt_id as id,defective,reason from truth", c)
    assert len(data) == len(target) == manifest["counts"]["attempts"]
    df = data.merge(target, on="id", validate="1:1", sort=False)
    assert len(df) == len(data) and df[FEATURES].notna().all().all()
    return manifest, df


def hash_group(value, person):
    return int.from_bytes(hashlib.blake2b(str(int(value)).encode(), digest_size=4, person=person).digest(), "big")


def metrics(y, score, threshold, ties):
    pred = score >= threshold
    k = math.ceil(len(y)*.15)
    selected = np.lexsort((ties, -score))[:k]
    cm = confusion_matrix(y, pred, labels=[0, 1])
    return dict(n=len(y), positive=int(y.sum()), ap=float(average_precision_score(y,score)),
        auc=float(roc_auc_score(y,score)), f1=float(f1_score(y,pred,zero_division=0)), threshold=float(threshold),
        precision=float(cm[1,1]/max(cm[:,1].sum(),1)), recall=float(cm[1,1]/max(cm[1].sum(),1)),
        confusion=cm.tolist(), slots=k, detected=int(y[selected].sum()), precision_at_capacity=float(y[selected].mean()))


def threshold(y, score):
    candidates = np.unique(np.quantile(score, np.linspace(0,1,31)))
    return float(max(candidates, key=lambda t: (f1_score(y,score>=t,zero_division=0),t)))


def summary(series):
    return {"mean":float(np.mean(series)), "sd":float(np.std(series,ddof=1)), "min":float(min(series)), "max":float(max(series))}


def fit_split(df, split, seed, features=FEATURES, details=False, benchmark=False):
    train, valid, test = split
    x=df[features].to_numpy(dtype=float)
    y=df.defective.to_numpy()
    rng=np.random.default_rng(seed)
    tie=np.random.default_rng(657).random(test.sum())
    models = {"isolation_forest":IsolationForest(n_estimators=100,random_state=seed,n_jobs=1),
              "logistic":make_pipeline(StandardScaler(),LogisticRegression(max_iter=1000,random_state=seed))}
    results={}
    fitted={}
    for name, model in models.items():
        if name=="logistic":
            model.fit(x[train],y[train])
            score=lambda mat: model.predict_proba(mat)[:,1]
        else:
            model.fit(x[train])
            if benchmark:
                ranks=np.sort(-model.score_samples(x[train]))
                score=lambda mat: np.searchsorted(ranks,-model.score_samples(mat),side="right")/len(ranks)
            else:
                score=lambda mat: -model.score_samples(mat)
        sv,st=score(x[valid]),score(x[test])
        cutoff=threshold(y[valid],sv)
        results[name]=metrics(y[test],st,cutoff,tie)
        fitted[name]=(model,st)
    if features == FEATURES:
        full=lambda m:np.minimum(1,.05+.8*x[m,5]+.75*x[m,6]+.88*x[m,7])
        results["rules"]=metrics(y[test],full(test),threshold(y[valid],full(valid)),tie)
        # Consume the whole sampled frame for exact parity with the historical review lottery.
        random_scores=rng.random(len(df))
        results["random"]=metrics(y[test],random_scores[test],.85,tie)
    if not details:
        return results
    # Independent conditional performance and task-cluster uncertainty for IF AP at a fixed model and cohort.
    forest,st=fitted["isolation_forest"]
    held=df.loc[test].reset_index(drop=True)
    slices={}
    for key,mask in {"complete_evidence":held.missing_evidence==0,"missing_evidence":held.missing_evidence==1,
                     "hard_slow":(held.difficulty==3)&(held.minutes>=df.loc[train,"minutes"].quantile(.9)),
                     **{f"cohort_{k}":held.cohort==k for k in sorted(held.cohort.unique())}}.items():
        if mask.sum() and held.loc[mask,"defective"].nunique()==2:
            slices[key]=metrics(y[test][mask],st[mask],results["isolation_forest"]["threshold"],tie[mask])
    perm={}
    for i,f in enumerate(features):
        altered=x[test].copy()
        altered[:,i]=rng.permutation(altered[:,i])
        perm[f]=float(average_precision_score(y[test],-forest.score_samples(altered)))
    codes,names=pd.factorize(held.task_id)
    boot=[]
    for _ in range(100):
        weights=np.bincount(rng.integers(0,len(names),len(names)),minlength=len(names))[codes]
        boot.append(float(average_precision_score(y[test],st,sample_weight=weights)))
    null=average_precision_score(rng.permutation(y[test]),st)
    return results,dict(slices=slices,permuted_feature_ap=perm,shuffle_test_labels_ap=float(null),
                        task_cluster_bootstrap_if_ap_ci95=np.quantile(boot,[.025,.975]).tolist(),bootstrap_draws=100)


def compare(path,output,card_path=None):
    manifest,d=read_frame(path)
    card=json.loads((card_path or (ROOT/"reports/research/chronological-full/model-card.json")).read_text())
    assert manifest["content_sha256"]==card["source_population"]["signed_content_sha256"]
    frac=d.groupby("missing_evidence").defective.agg(["size","sum","mean"])
    group=lambda series,person:series.map({v:hash_group(v,person) for v in series.unique()}).to_numpy()
    stride=math.ceil(len(d)/40000)
    sampled=(group(d.task_id,b"atl-samp")%stride)==0
    s=d.loc[sampled].reset_index(drop=True)
    ids=group(s.task_id,b"atl-splt")%10
    ch=(group(s.template_id,b"atl-splt")%10==9)|(group(s.contributor_id,b"atl-splt")%10==9)
    regular=~s.task_id.isin(s.loc[ch,"task_id"]).to_numpy()
    split=[regular&(ids<6),regular&(ids>=6)&(ids<8),regular&(ids>=8)]
    reproduced={str(seed):fit_split(s,split,seed,benchmark=True) for seed in SEEDS}
    assert all(reproduced["42"][name]["detected"]==v["detected"] for name,v in card["equal_review_capacity"].items())
    print("Exact signed-card capacity parity",flush=True)
    day1,day2=d.day.iloc[int(len(d)*.60)],d.day.iloc[int(len(d)*.8)]
    first=d.groupby("task_id").day.transform("min")
    last=d.groupby("task_id").day.transform("max")
    temporal=[(last<day1).to_numpy(),((first>=day1)&(last<day2)).to_numpy(),(first>=day2).to_numpy()]
    assert not any(set(d.loc[a,"task_id"])&set(d.loc[b,"task_id"]) for a,b in [(temporal[0],temporal[1]),(temporal[0],temporal[2]),(temporal[1],temporal[2])])
    temporal_runs={}
    details={}
    for seed in SEEDS:
        r=fit_split(d,temporal,seed,details=seed==42)
        if seed==42:r,details=r
        temporal_runs[str(seed)]=r
        print("Temporal seed",seed,flush=True)
    ablated=fit_split(d,temporal,42,["difficulty","minutes","latency","answer_length","missing_tool","identifier"])
    nuisance=fit_split(d,temporal,42,["minutes","latency","domain_id","guideline_version"])
    out=dict(source_population=card["source_population"],attempts=len(d),distinct_tasks=d.task_id.nunique(),
             features=FEATURES,sklearn=sklearn.__version__,seeds=SEEDS,constant_features=[f for f in FEATURES if d[f].nunique()==1],
             label_counts=d.reason.value_counts().to_dict(),evidence_by_label=frac.to_dict("index"),label_prevalence=d.defective.mean(),
             original_sample=dict(n=len(s),stride=stride,sizes=[int(a.sum()) for a in split],date_ranges=[[s.loc[a,"day"].min(),s.loc[a,"day"].max()] for a in split],
               task_overlap=0,challenge_task_count=int(s.loc[~regular,"task_id"].nunique()),
               registered_capacity=card["equal_review_capacity"],five_runs=reproduced),
             forward=dict(cut_dates=[day1,day2],sizes=[int(a.sum()) for a in temporal],boundary_task_attempts_excluded=int(len(d)-sum(a.sum() for a in temporal)),
                 date_ranges=[[d.loc[a,"day"].min(),d.loc[a,"day"].max()] for a in temporal],task_overlap=0,
                 prevalence=[float(d.loc[a,"defective"].mean()) for a in temporal],five_runs=temporal_runs,**details),
             forward_ablations={"exclude_evidence_and_length":ablated,"timing_domain_guideline_only":nuisance})
    for k,runs in [("original_sample",reproduced),("forward",temporal_runs)]:
        out[k]["variation"]={m:{v:summary([r[m][v] for r in runs.values()]) for v in ["ap","auc","f1","detected","precision_at_capacity"]} for m in runs["42"]}
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(out,indent=2,default=int,allow_nan=False)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--db",type=Path,default=ROOT/"data/world-v3-full/atlas.sqlite")
    p.add_argument("--output",type=Path,default=ROOT/"evidence/independent/research/model.json")
    p.add_argument("--card",type=Path,default=None,help="Application model card pinned to the selected signed population")
    args=p.parse_args()
    compare(args.db,args.output,args.card)
