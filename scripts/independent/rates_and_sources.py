"""Reprice scheduled service from actual effective agreements and read every nonempty citation."""
import argparse
from collections import Counter
import json
from pathlib import Path
from data_integrity import read_only, save_fresh


def inspect(path):
    db = read_only(path)
    config = json.loads(db.execute("SELECT value FROM world_meta WHERE key='generator_config'").fetchone()[0])
    parts = ("cells=B2:B3", "fields=receipt,approval", "rows=1-10", "series=prior,current",
             "image=full", "ms=0-600", "frames=0-2", "section=2")
    locators = {}
    for r in db.execute("""SELECT w.title, w.template_id, t.asset, a.evidence FROM attempts a
        JOIN work_items w ON w.id=a.task_id JOIN world_templates t ON t.id=w.template_id
        WHERE trim(a.evidence)!=''"""):
        asset = r['asset']
        bucket = locators.setdefault(asset, Counter())
        bucket['nonempty_citations'] += 1
        case = int(r['title'].rsplit(' / case ', 1)[1])
        logical = f"{asset}#case={case};{parts[(r['template_id']-1)%8]}"
        if logical == r['evidence'].strip():
            bucket['exact_case_and_modality_location'] += 1
    charges = {}
    examples = []
    sql = """SELECT s.event_kind,s.duration_seconds,l.id,l.amount_cents,w.agreement,r.cents rate,
        cast(julianday(date(?,'+1 day'))-julianday(date(s.finish_at)) AS INTEGER) age
        FROM world_schedule s JOIN world_workers w ON w.user_id=s.worker_id
        JOIN world_rates r ON r.user_id=s.worker_id AND r.effective_at=(SELECT max(x.effective_at)
          FROM world_rates x WHERE x.user_id=s.worker_id AND x.effective_at<=s.finish_at)
        JOIN ledger l ON l.id=CASE WHEN s.event_kind='attempt' THEN 8*s.attempt_id ELSE 8*s.attempt_id+1+(s.event_id%2) END
        WHERE l.kind='cost'"""
    for r in db.execute(sql, (config['end_date'],)):
        category = r['event_kind']
        bucket = charges.setdefault(category, Counter())
        premium = category == 'attempt' and 15 <= r['age'] <= 35
        per_task = category == 'attempt' and r['agreement'] == 'per_task'
        # Independently implement decimal ties-to-even directly on integer fractions.
        cents = r['rate'] * (1 if per_task else r['duration_seconds']) * (6 if premium else 1)
        denominator = (1 if per_task else 3600) * (5 if premium else 1)
        quotient, remainder = divmod(cents, denominator)
        expected = quotient + int(2*remainder > denominator or (2*remainder == denominator and quotient%2 == 1))
        delta = r['amount_cents'] - expected
        bucket['paid_service_lines'] += 1
        bucket['posted_cents'] += r['amount_cents']
        bucket['decimal_repriced_cents'] += expected
        bucket['different_lines'] += delta != 0
        bucket['absolute_difference_cents'] += abs(delta)
        bucket['delta_cents'] += delta
        bucket['ties_with_difference'] += bool(delta and 2*remainder==denominator)
        if delta and len(examples) < 6:
            examples.append(dict(ledger_id=r['id'],posted=r['amount_cents'],decimal=expected,
                                 exact_numerator=cents, exact_denominator=denominator))
    rate_rows=db.execute("""SELECT user_id,cents,lag(cents) OVER(PARTITION BY user_id ORDER BY effective_at) prior
        FROM world_rates""")
    raises=Counter()
    for row in rate_rows:
        if row['prior'] is None:continue
        quotient,remainder=divmod(row['prior']*105,100)
        expected=quotient+int(remainder>50 or (remainder==50 and quotient%2==1))
        raises['effective_dated_increases']+=1
        raises['different_cents']+=abs(expected-row['cents'])
    db.close()
    return {'source':str(path),'profile':config['profile'],'generator_version':config['generator_version'],
            'locator_definition':'Matches title source case, registered template asset and exact case-appropriate region.',
            'locators':locators,'charges':charges,'decimal_examples':examples,'rate_increases':raises,
            'rounding':'Compare exact integer-rational ties-to-even with historically recorded whole cents.'}

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('source',type=Path);p.add_argument('receipt',type=Path)
    args=p.parse_args()
    save_fresh(args.receipt,inspect(args.source))
