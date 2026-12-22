"""Compare the complete released candidate and final pricing-policy histories by source ID."""
import argparse
from pathlib import Path
from data_integrity import read_only,rows,save_fresh


def compare(before,after):
    c=read_only(before)
    c.execute('ATTACH DATABASE ? AS final',(after.resolve().as_uri()+'?mode=ro',))
    changes=rows(c,"""SELECT p.id project_id,p.name project_name,
        sum(l.kind='cost') service_lines,sum(l.kind='revenue') recognition_lines,
        sum(l.kind='cost' AND l.amount_cents!=n.amount_cents) repriced_lines,
        sum(CASE WHEN l.kind='cost' THEN l.amount_cents ELSE 0 END) earlier_cost_cents,
        sum(CASE WHEN l.kind='cost' THEN n.amount_cents ELSE 0 END) exact_cost_cents,
        sum(CASE WHEN l.kind='revenue' THEN n.amount_cents ELSE 0 END) revenue_cents,
        sum(CASE WHEN l.kind='revenue' THEN n.amount_cents ELSE -n.amount_cents END) realized_margin_cents,
        sum(n.amount_cents-l.amount_cents) ledger_delta_cents FROM ledger l
        JOIN final.ledger n ON n.id=l.id JOIN projects p ON p.id=l.project_id GROUP BY p.id""")
    identity={}
    for name,predicate in [('ledger','n.project_id!=l.project_id OR n.task_id!=l.task_id OR n.attempt_id!=l.attempt_id OR n.user_id IS NOT l.user_id OR n.kind!=l.kind OR n.event_at!=l.event_at OR n.source_key!=l.source_key'),
                           ('payments','n.user_id!=l.user_id OR n.event_at!=l.event_at')]:
        identity[name]=dict(c.execute(f"""SELECT (SELECT count(*) FROM {name}) earlier_rows,
            (SELECT count(*) FROM final.{name}) exact_rows,count(*) shared_ids,
            sum({predicate}) changed_nonprice_fields,sum(l.amount_cents!=n.amount_cents) changed_amounts,
            sum(n.amount_cents-l.amount_cents) net_delta_cents FROM {name} l JOIN final.{name} n ON n.id=l.id""").fetchone())
    per=rows(c,"""SELECT u.role,sum(l.amount_cents) total_earned_cents,
        sum(CASE WHEN s.ledger_id IS NULL THEN l.amount_cents ELSE 0 END) accrued_unpaid_cents
        FROM final.ledger l JOIN final.users u ON u.id=l.user_id LEFT JOIN final.world_settlements s ON s.ledger_id=l.id
        WHERE l.kind='cost' GROUP BY u.role""")
    c.close()
    return {'v4_source':str(before),'v5_source':str(after),'grain':'Whole population; one price per source ledger event. Cash allocated separately.',
            'source_streams':identity,'projects':changes,'outstanding_by_role':per}

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('v4',type=Path);ap.add_argument('v5',type=Path);ap.add_argument('report',type=Path)
    a=ap.parse_args();save_fresh(a.report,compare(a.v4,a.v5))
