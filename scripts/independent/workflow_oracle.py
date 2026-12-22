"""Alternate finite-state and relational checks for domain workflow results. No application import."""
from decimal import Decimal, ROUND_HALF_UP
from statistics import median_low, median_high


def matches(w,given):
    kind,d=w["kind"],w["data"]
    if kind=="reconcile_payment":
        valid=isinstance(given,list) and len(set(given))==len(given) and set(given)<=set(d["receipts"])
        return valid and sum(d["receipts"][k] for k in given)==d["deposit_cents"]
    if kind=="resolve_revisions":
        keys={r[0] for r in d["revisions"]}
        return isinstance(given,dict) and set(given)==keys and all(
            given[k]==list(max((r[1],r[2]) for r in d["revisions"] if r[0]==k)) for k in keys)
    if kind=="recalculate_invoice":
        subtotal=tax=0
        for line in d["lines"]:
            n=line["count"]*line["unit_cents"]-line["count"]*line["discount_cents"]
            tax+=int((Decimal(n)*d["tax_basis_points"]/10000).quantize(Decimal(1),rounding=ROUND_HALF_UP))
            subtotal+=n
        return given=={"net_cents":subtotal,"tax_cents":tax,"total_cents":subtotal+tax}
    if kind=="orders_without_delivery":
        return given==[k for k in d["eligible_orders"] if all(x!=k for x in d["delivery_order_ids"])]
    if kind=="operative_clause":
        active=[(r["effective"],r["id"]) for r in d["clauses"] if r["effective"]<=d["as_of"] and r["signed"]]
        return given==sorted(active)[-1][1]
    if kind=="source_supplier":
        quotes=sorted((r["cents"],r["id"]) for r in d["bids"] if r["verified"] and r["available"]>=d["units"] and r["days"]<=d["max_days"])
        return given==quotes[0][1]
    if kind=="find_route":
        def paths(here,path):
            if here==d["target"]:yield path
            else:
                for v in d["links"][here]:
                    if v not in path:yield from paths(v,path+[v])
        choices=list(paths(d["start"],[d["start"]]))
        return given in choices and len(given)==min(map(len,choices))
    if kind=="policy_transitions":
        old=d["initial"];errors=[]
        for n,event in enumerate(d["events"]):
            transitions=[next_state for k,next_state in d["transitions"][old].items() if event==k]
            if transitions:old=transitions[0]
            else:errors.append(n)
        return given=={"state":old,"ignored_indexes":errors}
    if kind=="paired_change":
        obs=[r["after"]-r["before"] for r in d["pairs"] if None not in (r["before"],r["after"])]
        return given=={"complete_pairs":len(obs),"median_change":(median_low(obs)+median_high(obs))/2}
    if kind=="critical_path":
        tasks={r["id"]:r for r in d["tasks"]}
        def walk(k):
            if not tasks[k]["predecessors"]:yield [k]
            for parent in tasks[k]["predecessors"]:
                for chain in walk(parent):yield chain+[k]
        choices=[chain for k in tasks for chain in walk(k)]
        costs=[sum(tasks[k]["days"] for k in path) for path in choices]
        return isinstance(given,dict) and given.get("duration_days")==max(costs) and given.get("chain") in [p for p,c in zip(choices,costs) if c==max(costs)]
    raise ValueError(kind)
