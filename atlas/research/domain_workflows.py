"""Bounded, domain-specific local benchmark tasks. All inputs are inert data."""
from itertools import combinations
from random import Random
from statistics import median

KINDS = {
    "Financial analysis":("reconcile_payment","Identify the unique receipt set that reconciles the deposit."),
    "Data science":("resolve_revisions","Select the newest revision per entity, preserving the revision and entity keys."),
    "Excel automation":("recalculate_invoice","Recalculate signed invoice lines after discount, then round line tax half up to whole cents."),
    "SQL":("orders_without_delivery","Perform a left anti-join and return the undelivered eligible order IDs."),
    "Document creation":("operative_clause","Identify the applicable signed clause at the requested effective date."),
    "Business research":("source_supplier","Choose the least expensive verified supplier meeting lead-time and unit requirements."),
    "Web navigation":("find_route","Return the shortest link path to the eligible destination in the local site graph."),
    "Software development":("policy_transitions","Replay the bounded state-transition table and identify ignored events."),
    "Statistics":("paired_change","Estimate the median within-unit change using complete pairs and report their count."),
    "Project management":("critical_path","Schedule the dependency graph and report total duration and the critical task chain.")
}


def build(domain,case_id):
    rng=Random(307*case_id+1231)
    kind,prompt=KINDS[domain]
    if kind=="reconcile_payment":
        cents=[(2**i)*100+rng.randint(0,3) for i in range(5)]
        ids=rng.sample(range(5),rng.randint(2,4))
        data={"receipts":dict(zip("ABCDE",cents)),"deposit_cents":sum(cents[i] for i in ids)}
    elif kind=="resolve_revisions":
        revisions=[(entity,rev,rng.randrange(1000)) for entity in "ABCD" for rev in range(1,rng.randint(3,6))]
        rng.shuffle(revisions)
        data={"revisions":[list(r) for r in revisions]}
    elif kind=="recalculate_invoice":
        data={"lines":[{"count":n,"unit_cents":rng.randrange(30,700),"discount_cents":rng.randrange(0,20)} for n in (1,2,-1,3)],
              "tax_basis_points":rng.choice([250,500,750])}
    elif kind=="orders_without_delivery":
        data={"eligible_orders":sorted(rng.sample(range(25),12)),"delivery_order_ids":sorted(rng.choices(range(25),k=19))}
    elif kind=="operative_clause":
        data={"as_of":rng.randrange(5,20),"clauses":[{"id":f"C{i}","effective":i*3,"signed":i==0 or bool(rng.randrange(2))} for i in range(7)]}
    elif kind=="source_supplier":
        data={"max_days":7,"units":20,"bids":[{"id":f"S{i}","verified":True if i==0 else bool(rng.randrange(2)),
            "days":3 if i==0 else rng.randrange(2,13),"available":30 if i==0 else rng.randrange(10,36),"cents":rng.randrange(40,300)} for i in range(6)]}
    elif kind=="find_route":
        links={"start":["directory","help"],"directory":["queue","desk"],"help":["faq"],"queue":["detail"],"desk":["queue"],"faq":["detail"],"detail":[]}
        if rng.randrange(2):links["directory"].append("detail")
        if rng.randrange(2):links["help"].append("detail")
        for entries in links.values():entries.sort()
        data={"links":links,"start":"start","target":rng.choice(["detail","queue","desk","faq"])}
    elif kind=="policy_transitions":
        data={"initial":"draft","events":rng.choices(["review","approve","return","withdraw"],k=8),
            "transitions":{"draft":{"review":"pending"},"pending":{"approve":"active","return":"draft"},"active":{"withdraw":"closed"},"closed":{}}}
    elif kind=="paired_change":
        data={"pairs":[{"unit":i,"before":rng.randrange(30,80),"after":rng.randrange(35,90) if i%3 else None} for i in range(rng.randrange(8,17))]}
    else:
        data={"tasks":[{"id":i,"predecessors":deps,"days":rng.randrange(1,12)} for i,deps in
                [("A",[]),("B",[]),("C",["A"]),("D",["A","B"]),("E",["B"]),("F",["C","D","E"])]]}
    return {"kind":kind,"instruction":prompt,"data":data}


def solve(workflow):
    kind=workflow["kind"]
    d=workflow["data"]
    if kind=="reconcile_payment":
        return next(list(ids) for n in range(1,len(d["receipts"])+1) for ids in combinations(sorted(d["receipts"]),n)
            if sum(d["receipts"][k] for k in ids)==d["deposit_cents"])
    if kind=="resolve_revisions":
        latest={}
        for entity,rev,value in sorted(d["revisions"]):latest[entity]=[rev,value]
        return latest
    if kind=="recalculate_invoice":
        amounts=[r["count"]*(r["unit_cents"]-r["discount_cents"]) for r in d["lines"]]
        taxes=[(1 if a>=0 else -1)*((abs(a)*d["tax_basis_points"]+5000)//10000) for a in amounts]
        return {"net_cents":sum(amounts),"tax_cents":sum(taxes),"total_cents":sum(amounts)+sum(taxes)}
    if kind=="orders_without_delivery":
        return sorted(set(d["eligible_orders"])-set(d["delivery_order_ids"]))
    if kind=="operative_clause":
        candidates=[r for r in d["clauses"] if r["signed"] and r["effective"]<=d["as_of"]]
        return max(candidates,key=lambda r:r["effective"])["id"]
    if kind=="source_supplier":
        valid=[r for r in d["bids"] if r["verified"] and r["days"]<=d["max_days"] and r["available"]>=d["units"]]
        return min(valid,key=lambda r:(r["cents"],r["id"]))["id"]
    if kind=="find_route":
        paths=[[d["start"]]]
        while paths:
            route=paths.pop(0)
            if route[-1]==d["target"]:return route
            paths.extend(route+[t] for t in sorted(d["links"][route[-1]]) if t not in route)
        return []
    if kind=="policy_transitions":
        state=d["initial"]
        missed=[]
        for i,event in enumerate(d["events"]):
            target=d["transitions"][state].get(event)
            if target is None:missed.append(i)
            else:state=target
        return {"state":state,"ignored_indexes":missed}
    if kind=="paired_change":
        diffs=[p["after"]-p["before"] for p in d["pairs"] if p["after"] is not None and p["before"] is not None]
        return {"complete_pairs":len(diffs),"median_change":median(diffs)}
    if kind=="critical_path":
        ends={}
        for t in d["tasks"]:
            options=[ends[k] for k in t["predecessors"]]
            elapsed,route=min(options,key=lambda x:(-x[0],x[1])) if options else (0,[])
            ends[t["id"]]=(elapsed+t["days"],route+[t["id"]])
        duration,chain=min(ends.values(),key=lambda x:(-x[0],x[1]))
        return {"duration_days":duration,"chain":chain}
    raise ValueError("Unsupported domain task")
