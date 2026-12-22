"""Post incurred labor at the pay agreement effective when the work is recorded."""
from fractions import Fraction
from .op_common import clock, need, ins


def charge(c,project,task,attempt,user,source,minutes=None,multiplier=1):
    now=clock(c)
    if minutes is None:
        difficulty=c.execute('SELECT difficulty FROM work_items WHERE id=?',(task,)).fetchone()[0]
        minutes=(4+difficulty)*multiplier
    terms=c.execute("""SELECT w.agreement,r.cents FROM world_workers w JOIN world_rates r ON r.user_id=w.user_id
        WHERE w.user_id=? AND r.effective_at<=? ORDER BY r.effective_at DESC LIMIT 1""",(user['id'],now)).fetchone()
    if terms:
        cents=terms[1] if terms[0]=='per_task' else round(Fraction(terms[1]*minutes,60))
    else:
        # QA and seeded non-contract expert accounts use the scenario's reviewer rate.
        need(user['role'] in ('qa','expert','reviewer'),'No effective labor agreement for this contributor.',409)
        from .research.planning import Plan
        cents=round(Fraction(Plan().reviewer_cents*minutes,60))
    ins(c,'ledger',project_id=project,task_id=task,attempt_id=attempt,user_id=user['id'],kind='cost',
        amount_cents=cents,event_at=now,source_key=source)
