"""Nominal agreement with explicit missingness and pairable-unit weighting."""
from collections import Counter,defaultdict
from itertools import combinations


def agreement(units):
    units=list(units)
    pair_match=pair_total=0
    left,right=Counter(),Counter()
    coinc=Counter()
    n=0
    observed_disagree=0.
    complete=0
    for unit in units:
        vals=[v for v in unit if v is not None]
        m=len(vals)
        if m<2:
            continue
        n+=m
        counts=Counter(vals)
        coinc.update(vals)
        observed_disagree += (m*m-sum(k*k for k in counts.values()))/(m-1)
        pairs=list(combinations(vals,2))
        pair_total+=len(pairs)
        pair_match+=sum(a==b for a,b in pairs)
        if len(unit)==2:
            complete+=1
            left[unit[0]]+=1
            right[unit[1]]+=1
    raw=pair_match/pair_total if pair_total else None
    exp_disagree=(n*n-sum(k*k for k in coinc.values()))/(n-1) if n>1 else 0
    kappa=None
    if complete and all(len(u)<=2 for u in units):
        chance=sum((left[k]/complete)*(right[k]/complete) for k in set(left)|set(right))
        if chance<1: kappa=(raw-chance)/(1-chance)
    return dict(raw_agreement=raw,cohens_kappa=kappa,krippendorff_alpha=1-observed_disagree/exp_disagree if exp_disagree else None,
                comparable_pairs=pair_total,rated_values=n,method="Nominal ratings. Missing values excluded by unit. Kappa requires two fixed raters and nondegenerate marginals.")


def project_agreement(conn,p):
    # Kappa demands the same two named raters on each comparable unit.
    pairs=conn.execute("""SELECT r.reviewer_id,s.reviewer_id,count(*) n FROM reviews r JOIN reviews s ON s.attempt_id=r.attempt_id AND r.reviewer_id<s.reviewer_id
        JOIN attempts a ON a.id=r.attempt_id JOIN work_items w ON w.id=a.task_id WHERE w.project_id=? GROUP BY 1,2 ORDER BY n DESC,1,2 LIMIT 1""",(p,)).fetchone()
    if not pairs: return {"status":"insufficient data","comparable_pairs":0}
    ratings=conn.execute("""SELECT r.decision,s.decision FROM reviews r JOIN reviews s ON s.attempt_id=r.attempt_id AND s.reviewer_id=?
        JOIN attempts a ON a.id=r.attempt_id JOIN work_items w ON w.id=a.task_id WHERE w.project_id=? AND r.reviewer_id=?""",(pairs[1],p,pairs[0])).fetchall()
    # Paired calibration exercise uses the same cases and rater identities for both rounds.
    before=[["accept","accept"]]*96+[["accept","return"]]*2+[["return","accept"]]*2
    after=before[:96]+[["accept","return"]]+[["return","return"]]*3
    return dict(status="measured",reviewer_ids=list(pairs[:2]),observed=agreement(ratings),
        calibration_fixture={"kind":"scripted paired training exercise","cases":100,"before":agreement(before),"after":agreement(after)})
