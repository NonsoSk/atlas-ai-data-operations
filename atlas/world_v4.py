"""Deterministic specialist scheduling and batched settlements in generator revision four."""
from datetime import timedelta
from collections import defaultdict


def pools_by_domain(staff):
    result=defaultdict(list)
    for worker in staff:result[worker['skill_domain']].append(worker)
    return result


def pay_accruals(c,total,cutoff):
    """Allocate a fixed transaction budget across earned wages, then settle actual ledger rows by beneficiary and earned time."""
    target=total//5
    payable=(cutoff-timedelta(days=5)).strftime('%Y-%m-%dT%H:%M:%SZ')
    earned_by_worker=list(c.execute("""SELECT user_id,count(*) lines,min(event_at) first_earned
       FROM ledger WHERE kind='cost' AND event_at<=? GROUP BY user_id ORDER BY first_earned,user_id""",(payable,)))
    if sum(r['lines'] for r in earned_by_worker)<target:
        # The smallest custom namespaces may contain almost no closed pay cycle.
        payable=cutoff.strftime('%Y-%m-%dT%H:%M:%SZ')
        earned_by_worker=list(c.execute("""SELECT user_id,count(*) lines,min(event_at) first_earned
         FROM ledger WHERE kind='cost' AND event_at<=? GROUP BY user_id ORDER BY first_earned,user_id""",(payable,)))
    eligible=earned_by_worker[:target]
    budgets={r['user_id']:1 for r in eligible}
    capacity=sum(r['lines']-1 for r in eligible)
    remainder=target-len(eligible)
    ranked=[]
    if remainder:
        for row in eligible:
            n,fraction=divmod(remainder*(row['lines']-1),capacity)
            budgets[row['user_id']]+=n
            ranked.append((-fraction,row['user_id']))
        for _,uid in sorted(ranked)[:target-sum(budgets.values())]:budgets[uid]+=1
    c.execute("CREATE TEMP TABLE pay_budgets(user_id INTEGER PRIMARY KEY,buckets INTEGER NOT NULL)")
    c.executemany("INSERT INTO pay_budgets VALUES(?,?)",sorted(budgets.items()))
    c.execute("""CREATE TEMP TABLE pay_assignments AS WITH ordered AS (
        SELECT l.id ledger_id,l.user_id,l.event_at,l.amount_cents,
          ntile(b.buckets) OVER(PARTITION BY l.user_id ORDER BY l.event_at,l.id) tranche
        FROM ledger l JOIN pay_budgets b ON b.user_id=l.user_id WHERE l.kind='cost' AND l.event_at<=?)
        SELECT *,dense_rank() OVER(ORDER BY user_id,tranche) payment_id FROM ordered""",(payable,))
    c.execute("""INSERT INTO payments(id,user_id,amount_cents,event_at) SELECT payment_id,user_id,sum(amount_cents),
      strftime('%Y-%m-%dT%H:%M:%SZ',min(unixepoch(max(event_at))+2*86400,unixepoch(?)-1),'unixepoch')
      FROM pay_assignments GROUP BY payment_id,user_id ORDER BY payment_id""",(cutoff.isoformat(),))
    c.execute("INSERT INTO world_settlements SELECT payment_id,ledger_id FROM pay_assignments")
    c.execute("DROP TABLE pay_assignments");c.execute("DROP TABLE pay_budgets")
    if c.execute('SELECT count(*) FROM payments').fetchone()[0]!=target:raise ValueError('Settlement census failed before signing.')
