"""Evidence checks and offline, label-isolated risk model evaluation."""
import hashlib
import json
import math
import re
import sqlite3
import time
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from .common import LABEL, current_utc, emit, init_research, save

VERSION="quality-1.2"
FEATURES=("difficulty","active_minutes","tool_latency_ms","evidence_chars","answer_chars","missing_evidence","missing_tool","possible_identifier")
PII=re.compile(r'\b[\w.+%-]+@[\w.-]+\.[a-z]{2,}\b|\b\d{3}-\d{2}-\d{4}\b',re.I)
BANDS=("routine sampling","increased sampling","human review","senior review","hold for investigation")


def route_risk(score,hard_failure=False,thresholds=(20,40,60,80)):
    if not isinstance(score,(int,float)) or not 0<=score<=100 or len(thresholds)!=4 or sorted(set(thresholds))!=list(thresholds) or not 0<=thresholds[0]<thresholds[-1]<100:
        raise ValueError("Invalid risk band or score")
    return BANDS[-1] if hard_failure else BANDS[sum(score>t for t in thresholds)]


def image_hash(image):
    """A perceptual horizontal difference hash, used only for similarity review."""
    from PIL import Image
    im=np.asarray(image.convert("L").resize((9,8),Image.Resampling.LANCZOS))
    return np.packbits(im[:,1:]>im[:,:-1]).tobytes().hex()


def check_record(row):
    findings=[]
    def flag(code,severity,evidence,fix):
        findings.append(dict(rule=code,rule_version=VERSION,severity=severity,evidence=evidence,remedy=fix))
    for key in ("answer","tool","evidence"):
        if not str(row.get(key) or "").strip():
            flag("required_"+key,"critical",key+" is blank","Supply the approved source and resubmit.")
    txt=" ".join(str(row.get(k,"")) for k in ("answer","evidence","rationale"))
    if PII.search(txt):
        flag("identifier","critical","Possible identifier in submitted text; value redacted.","Remove the identifier and resubmit.")
    if row.get("started_at") and row.get("submitted_at") and row["started_at"]>row["submitted_at"]:
        flag("inverted_time","high","Start follows submission.","Reconcile the source clock.")
    if "source_total" in row and "claimed_total" in row and row["source_total"]!=row["claimed_total"]:
        flag("unsupported_total","critical","Claimed amount differs from the source total.","Recompute the total and cite its inputs.")
    if row.get("gold_decision") and row.get("decision")!=row["gold_decision"]:
        flag("gold_disagreement","high","Decision differs from the authorized calibration key.","Route to calibration.")
    return findings


def corpus_checks(records):
    """Offline bounded review of duplicate text, image fingerprints, split/group contamination and repeated rationales."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.neighbors import NearestNeighbors
    rows=list(records)
    if len(rows)>3000:
        raise ValueError("Use a comparison window of at most 3000 records")
    findings=[]
    def add(rule,ids,why,severity="medium"):
        findings.append(dict(rule=rule,ids=ids,evidence=why,severity=severity,rule_version=VERSION,remedy="Inspect both source records and record a disposition."))
    by_text=defaultdict(list)
    groups=defaultdict(list)
    reasons=defaultdict(list)
    images=defaultdict(list)
    for i,r in enumerate(rows):
        for f in check_record(r):
            findings.append(dict(ids=[r["id"]],**f))
        norm=" ".join(str(r.get("prompt","")).casefold().split())
        if norm: by_text[norm].append(r["id"])
        if r.get("group") and r.get("split"): groups[r["group"]].append((r["id"],r["split"]))
        if r.get("rationale"): reasons[r["rationale"]].append(r["id"])
        if r.get("image_hash"): images[r["image_hash"]].append(r["id"])
    for text,ids in by_text.items():
        if len(ids)>1: add("exact_duplicate",ids,"Identical normalized prompt")
    for group,members in groups.items():
        if len(set(s for _,s in members))>1: add("split_overlap",[i for i,_ in members],"A source group occurs in multiple splits","critical")
    for groups_,rule in [(reasons,"repeated_rationale"),(images,"image_similarity")]:
        for k,ids in groups_.items():
            if len(ids)>1: add(rule,ids,"Matching evidence fingerprints" if rule=="image_similarity" else "Identical review explanations")
    texts=list(by_text)
    if len(texts)>1:
        features=TfidfVectorizer(analyzer="char_wb",ngram_range=(2,4)).fit_transform(texts)
        neighbors=NearestNeighbors(n_neighbors=2,metric="cosine").fit(features)
        dist,idx=neighbors.kneighbors(features)
        found=set()
        for i,(d,j) in enumerate(zip(dist[:,1],idx[:,1])):
            pair=tuple(sorted([i,int(j)]))
            if d<=.16 and pair not in found:
                add("tfidf_similarity",[by_text[texts[i]][0],by_text[texts[j]][0]],f"Offline character TF-IDF cosine similarity {1-d:.3f}")
                found.add(pair)
    return findings


def relational_signals(conn,project_id):
    """Queue flags with counts and no automated adverse worker decisions."""
    pairs=conn.execute("""WITH p AS (SELECT a.contributor_id,r.reviewer_id, COUNT(*) n FROM reviews r JOIN attempts a ON a.id=r.attempt_id
      JOIN work_items w ON w.id=a.task_id WHERE w.project_id=? GROUP BY 1,2), totals AS (
      SELECT *,SUM(n) OVER(PARTITION BY contributor_id) nc,SUM(n) OVER(PARTITION BY reviewer_id) nr,SUM(n) OVER() nt FROM p)
      SELECT contributor_id,reviewer_id,n,n*1.0*nt/(nc*nr) lift FROM totals WHERE n>=3 AND n*1.0*nt/(nc*nr)>=2
      ORDER BY lift DESC LIMIT 12""",(project_id,)).fetchall()
    inconsistent=conn.execute("""SELECT r.reviewer_id,count(*) comparisons,sum(r.decision<>s.decision) disagreements
        FROM reviews r JOIN reviews s ON s.attempt_id=r.attempt_id AND s.id<>r.id JOIN attempts a ON a.id=r.attempt_id
        JOIN work_items w ON w.id=a.task_id WHERE w.project_id=? GROUP BY r.reviewer_id HAVING count(*)>=3
        ORDER BY 1.0*sum(r.decision<>s.decision)/count(*) DESC LIMIT 12""",(project_id,)).fetchall()
    return {"pairing_flags":[dict(zip(("contributor","reviewer","decisions","lift"),r)) for r in pairs],
        "reviewer_comparisons":[dict(zip(("reviewer","comparisons","disagreements"),r)) for r in inconsistent],
        "rule_version":VERSION,"remedy":"Inspect expertise, schedules and case mix before any human disposition."}


def features(r):
    ev=str(r["evidence"] or "").strip()
    ans=str(r["answer"] or "").strip()
    return [r["difficulty"],r["active_minutes"],r["tool_latency_ms"],len(ev),len(ans),int(not ev),int(not str(r["tool"] or "").strip()),int(bool(PII.search(ans+" "+ev)))]


def score_stats(y,s,pred):
    from sklearn.metrics import (average_precision_score,brier_score_loss,confusion_matrix,f1_score,
        precision_score,recall_score,roc_auc_score)
    cm=confusion_matrix(y,pred,labels=[0,1]).tolist()
    return dict(n=len(y),positives=int(y.sum()),precision=float(precision_score(y,pred,zero_division=0)),
        recall=float(recall_score(y,pred,zero_division=0)),f1=float(f1_score(y,pred,zero_division=0)),
        pr_auc=float(average_precision_score(y,s)) if y.sum() else None,
        roc_auc=float(roc_auc_score(y,s)) if len(set(y))==2 else None,confusion_matrix=cm,
        false_positive_burden=cm[0][1],brier=float(brier_score_loss(y,s)),
        calibration=[dict(n=int(mask.sum()),mean_score=float(s[mask].mean()),observed_fraction=float(y[mask].mean()))
            for q in range(5) if (mask:=((s>=q/5)&((s<(q+1)/5) if q<4 else (s<=1)))).any()])


def group_bucket(x):
    return int.from_bytes(hashlib.blake2b(str(x).encode(),digest_size=4,person=b"atl-splt").digest(),"big")%10


def run_training(conn,output_dir,model_dir=None):
    from sklearn.ensemble import IsolationForest
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.impute import SimpleImputer
    from sklearn.preprocessing import StandardScaler
    from sklearn.metrics import f1_score
    from scipy.stats import ks_2samp
    import joblib
    from atlas.world import truth_path
    from .language import train_intents
    t0=time.monotonic()
    dest=Path(output_dir)
    dest.mkdir(parents=True,exist_ok=True)
    restricted=Path(truth_path(conn))
    if not restricted.is_file():
        raise ValueError("The local evaluation store is missing; seed this namespace before training.")
    db=sqlite3.connect(restricted.resolve().as_uri()+"?mode=ro",uri=True)
    try:
        # Bound memory on bulk profiles with a stable systematic sample, label-free.
        count=conn.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]
        stride=max(1,math.ceil(count/40000))
        conn.create_function("atlas_sample_bucket",1,lambda task_id:int.from_bytes(hashlib.blake2b(
            str(task_id).encode(),digest_size=4,person=b"atl-samp").digest(),"big"),deterministic=True)
        rows=[dict(r) for r in conn.execute("""SELECT a.id,a.task_id,a.contributor_id,a.submitted_at,a.evidence,a.answer,a.tool,
            a.tool_latency_ms,a.active_minutes,w.difficulty,w.template_id,w.cohort,w.project_id FROM attempts a
            JOIN work_items w ON w.id=a.task_id WHERE atlas_sample_bucket(a.task_id)%?=0 ORDER BY a.submitted_at,a.id""",(stride,))]
        labels={}
        ids=[r["id"] for r in rows]
        for start in range(0,len(ids),800):
            chunk=ids[start:start+800]
            labels.update(db.execute("SELECT attempt_id,defective FROM truth WHERE attempt_id IN ("+",".join("?" for _ in chunk)+")",chunk))
    finally:
        db.close()
    rows=[r for r in rows if r["id"] in labels]
    size=len(rows)
    if size<60:
        raise ValueError("Training requires at least 60 scored submissions")
    # Split by task, never use simulation labels to select records or groups.
    bucket=np.array([group_bucket(r["task_id"]) for r in rows])
    contributor=np.array([group_bucket(r["contributor_id"]) for r in rows])
    template=np.array([group_bucket(r["template_id"]) for r in rows])
    # Completely exclude the dedicated contributor and template challenge groups from development.
    challenge_tasks={r["task_id"] for r,ci,ti in zip(rows,contributor,template) if ci==9 or ti==9}
    regular=np.array([r["task_id"] not in challenge_tasks for r in rows])
    train=regular&(bucket<6)
    val=regular&(bucket>=6)&(bucket<8)
    test=regular&(bucket>=8)
    x=np.array([features(r) for r in rows],dtype=float)
    y=np.array([labels[r["id"]] for r in rows])
    if min(train.sum(),val.sum(),test.sum())<5 or len(set(y[train]))<2:
        raise ValueError("Insufficient training classes or split coverage; use the demo profile")
    model=make_pipeline(SimpleImputer(),StandardScaler(),LogisticRegression(max_iter=1000,random_state=42)).fit(x[train],y[train])
    iso=make_pipeline(SimpleImputer(),IsolationForest(n_estimators=100,random_state=42,n_jobs=1)).fit(x[train])
    raw=-iso.score_samples(x)
    ranks=np.sort(raw[train])
    scores={"rules":np.minimum(1,.05+.8*x[:,5]+.75*x[:,6]+.88*x[:,7]),
            "isolation_forest":np.searchsorted(ranks,raw,side="right")/len(ranks),"logistic":model.predict_proba(x)[:,1]}
    rng=np.random.default_rng(42)
    random_rank=rng.random(size)
    out=dict(label=LABEL,model_version=VERSION,seed=42,population_attempts=count,systematic_task_stride=stride,labeled_rows=size,
        feature_names=list(FEATURES),split={"train":int(train.sum()),"validation":int(val.sum()),"test":int(test.sum())},group_key="task_id",
        thresholds={},models={},holdouts={},equal_review_capacity={},slices={},drift={},uncertainty={},errors=[],
        limitations="Labels are generated by the same synthetic world as the predictors. Isolation Forest ranks and rule scores are priorities, not calibrated probabilities. Human review and independent release audits remain mandatory under contract.")
    manifest=json.loads(conn.execute("SELECT payload FROM world_manifest WHERE id=1").fetchone()[0])
    out["source_population"]={"profile":manifest["config"]["profile"],"generator_version":manifest["config"]["generator_version"],
                              "seed":manifest["config"]["seed"],"signed_content_sha256":manifest["content_sha256"]}
    test_idx=np.flatnonzero(test)
    budget=max(1,math.ceil(.15*len(test_idx)))
    tasksets=[{r["task_id"] for r,k in zip(rows,s) if k} for s in (train,val,test)]
    assert not (tasksets[0]&tasksets[1] or tasksets[0]&tasksets[2] or tasksets[1]&tasksets[2])
    out["split_dates"]={name:[min(rows[i]["submitted_at"] for i in np.flatnonzero(mask)),max(rows[i]["submitted_at"] for i in np.flatnonzero(mask))]
                        for name,mask in (("train",train),("validation",val),("test",test))}
    out["synthetic_feature_diagnostics"]={
        "constant_on_train":[feature for i,feature in enumerate(FEATURES) if np.ptp(x[train,i])==0],
        "evidence_defect_prevalence":[{"missing":bool(m),"n":int((test&(x[:,5]==m)).sum()),
            "fraction":float(y[test&(x[:,5]==m)].mean())} for m in (0,1) if (test&(x[:,5]==m)).any()],
        "interpretation":"The simulator generates target-related missing citations and text lengths. Grouped dates overlap. These results cannot estimate future performance on independent human work."}
    for name,score in scores.items():
        candidates=np.unique(np.quantile(score[val],np.linspace(0,1,31)))
        threshold=float(max(candidates,key=lambda th:(f1_score(y[val],score[val]>=th,zero_division=0),th)))
        out["thresholds"][name]=threshold
        stats=score_stats(y[test],score[test],score[test]>=threshold)
        stats["score_type"]="model-estimated synthetic defect probability" if name=="logistic" else "ordinal review priority"
        if name!="logistic":
            stats["brier"]=None
            stats["priority_bins"]=stats.pop("calibration")
        out["models"][name]=stats
    tie_breaker=np.random.default_rng(657).random(len(test_idx))
    for name,score in {**scores,"random":random_rank}.items():
        selected=test_idx[np.lexsort((tie_breaker,-score[test]))[:budget]]
        found=int(y[selected].sum())
        out["equal_review_capacity"][name]={"review_slots":budget,"detected":found,"false_positives":budget-found}
    logistic=scores["logistic"]
    threshold=out["thresholds"]["logistic"]
    for name,mask in [("unseen_contributors",contributor==9),("unseen_templates",template==9)]:
        eligible=np.flatnonzero(mask)
        out["holdouts"][name]=score_stats(y[eligible],logistic[eligible],logistic[eligible]>=threshold) if len(eligible) else {"n":0}
    for name,mask in (("unseen_contributors",contributor==9),("unseen_templates",template==9)):
        if mask.any():
            anomaly=scores["isolation_forest"]
            stats=score_stats(y[mask],anomaly[mask],anomaly[mask]>=out["thresholds"]["isolation_forest"])
            stats["brier"]=None
            stats["priority_bins"]=stats.pop("calibration")
            out["holdouts"][name]["isolation_forest"]=stats
    for name in sorted({r["cohort"] for r in rows}):
        mask=test & np.array([r["cohort"]==name for r in rows])
        if mask.any():
            out["slices"][name]=score_stats(y[mask],logistic[mask],logistic[mask]>=threshold)
    for i,feat in enumerate(FEATURES):
        out["drift"][feat]=float(ks_2samp(x[train,i],x[test,i],method="asymp").statistic)
    quarter=max(1,size//4)
    out["temporal_drift"]={"early_window":[rows[0]["submitted_at"],rows[quarter-1]["submitted_at"]],
        "late_window":[rows[-quarter]["submitted_at"],rows[-1]["submitted_at"]],"attempts_per_window":quarter,
        "feature_ks":{key:float(ks_2samp(x[:quarter,i],x[-quarter:,i],method="asymp").statistic) for i,key in enumerate(FEATURES)},
        "synthetic_defect_fractions":[float(y[:quarter].mean()),float(y[-quarter:].mean())]}
    # Bootstrap whole tasks to retain correlation from repeated submissions.
    task_groups=defaultdict(list)
    for ix in test_idx:
        task_groups[rows[ix]["task_id"]].append(ix)
    groups=list(task_groups.values())
    f1=[]
    for _ in range(300):
        sample=np.concatenate([groups[g] for g in rng.integers(0,len(groups),len(groups))])
        f1.append(f1_score(y[sample],logistic[sample]>=threshold,zero_division=0))
    out["uncertainty"]["logistic_f1_task_bootstrap_ci95"]=np.quantile(f1,[.025,.975]).tolist()
    out["errors"]=[{"attempt_id":rows[i]["id"],"predicted":int(logistic[i]>=threshold),"observed_synthetic_label":int(y[i])} for i in test_idx if bool(logistic[i]>=threshold)!=bool(y[i])][:20]
    out["modeled_reviews_to_find_one_defect"]={name:(s["review_slots"]/s["detected"] if s["detected"] else None) for name,s in out["equal_review_capacity"].items()}
    model_dir=Path(model_dir) if model_dir is not None else restricted.parent/"models"
    model_dir.mkdir(parents=True,exist_ok=True)
    joblib.dump({"version":VERSION,"features":FEATURES,"supervised":model,"anomaly":iso,"thresholds":out["thresholds"],"isolation_train_distribution":ranks},model_dir/"risk-model.joblib")
    # Rank within training-score distribution. Bands express review priority, not a failure probability.
    train_scores=np.sort(logistic[train])
    from bisect import bisect_left
    ranked=[round(100*bisect_left(train_scores,sc)/len(train_scores)) for sc in logistic]
    stamp=current_utc()
    sample_rng=np.random.default_rng(431)
    probability_sample=set(sample_rng.choice(size,size=max(1,math.ceil(.05*size)),replace=False).tolist())
    init_research(conn)
    conn.executemany("""INSERT INTO research_risk VALUES (?,?,?,?,?,?,?) ON CONFLICT(attempt_id) DO UPDATE SET
      score=excluded.score,model=excluded.model,hard_failure=excluded.hard_failure,independent_sample=excluded.independent_sample,
      predicted_at=excluded.predicted_at""",((r["id"],r["project_id"],ranked[i],VERSION,int(any(f["severity"]=="critical" for f in check_record(r))),
      int(i in probability_sample),stamp) for i,r in enumerate(rows)))
    out["independent_quality_sample"]={"n":len(probability_sample),"frame":size,"design":"simple random sample without replacement; separate contract release audit required","seed":431}
    out["runtime_seconds"]=round(time.monotonic()-t0,3)
    out["intent"]=train_intents(dest,model_dir)
    out["run_id"]=save(conn,None,"training",VERSION,{"seed":42},{k:v for k,v in out.items() if k not in ("errors","slices")})
    conn.commit()
    # Instructor-only error records are never returned by the research web endpoint.
    instructor=(model_dir.parent if model_dir!=restricted.parent/"models" else restricted.parent)/"instructor"
    instructor.mkdir(mode=0o700,exist_ok=True)
    instructor.chmod(0o700)
    error_path=instructor/"risk-error-examples.json"
    emit(error_path,{"label":LABEL,"examples":out.pop("errors")})
    error_path.chmod(0o600)
    emit(dest/"model-card.json",out)
    return out


def scan_project(conn,project_id,limit=250):
    """Run checks on an explicit latest-attempt window and persist findings for the QA workbench."""
    from io import BytesIO
    from PIL import Image
    rows=[dict(r) for r in conn.execute("""SELECT a.id,a.task_id,a.evidence,a.answer,a.tool,a.submitted_at,w.created_at started_at,
        w.title prompt,(SELECT r.rationale FROM reviews r WHERE r.attempt_id=a.id ORDER BY r.created_at DESC,r.id DESC LIMIT 1) rationale,
        (SELECT i.split_group FROM op_items i JOIN op_releases b ON b.id=i.release_id WHERE i.attempt_id=a.id AND b.project_id=w.project_id ORDER BY i.id DESC LIMIT 1) 'group',
        (SELECT i.split FROM op_items i JOIN op_releases b ON b.id=i.release_id WHERE i.attempt_id=a.id AND b.project_id=w.project_id ORDER BY i.id DESC LIMIT 1) split
        FROM attempts a JOIN work_items w ON w.id=a.task_id WHERE w.project_id=? ORDER BY a.id DESC LIMIT ?""",(project_id,limit))]
    images={}
    for a in conn.execute("""SELECT task_id,content FROM op_attachments WHERE project_id=? AND mime='image/png' ORDER BY id DESC LIMIT 50""",(project_id,)):
        if a[0] in images:continue
        try:
            with Image.open(BytesIO(a[1])) as im:
                if im.width*im.height<=1_000_000: images[a[0]]=image_hash(im)
        except (OSError,ValueError): continue
    for r in rows:
        if r["task_id"] in images:r["image_hash"]=images[r["task_id"]]
    findings=corpus_checks(rows)
    added=0
    for f in findings:
        aid=f["ids"][0]
        rule=f["rule"]+"-"+VERSION
        evidence=f["evidence"]+" | Related attempts: "+", ".join(map(str,f["ids"][:12]))+" | "+f["remedy"]
        added+=conn.execute("""INSERT INTO op_findings(project_id,attempt_id,rule,severity,evidence,status)
            SELECT ?,?,?,?,?,'open' WHERE NOT EXISTS (
            SELECT 1 FROM op_findings WHERE project_id=? AND attempt_id=? AND rule=? AND evidence=?)""",
            (project_id,aid,rule,f["severity"],evidence,project_id,aid,rule,evidence)).rowcount
    return {"attempts_checked":len(rows),"rules_version":VERSION,"findings":len(findings),"new_findings":added,
            "window":"Latest submitted attempts. Near-duplicate and repeated-explanation checks require human disposition."}
