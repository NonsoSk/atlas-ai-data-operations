"""Render a self-contained descriptive report from an independent baseline validation receipt."""
import argparse
import html
import json
from pathlib import Path
def render(receipt):
    d=receipt["distributions"]
    rows=d["active_minutes_histogram"]
    peak=max(r["n"] for r in rows)
    bars="".join(f'<tr><th>{html.escape(r["bin"][3:])}</th><td><meter min="0" max="{peak}" value="{r["n"]}"></meter></td><td>{r["n"]:,}</td></tr>' for r in rows)
    cr="".join(f'<tr><td>{html.escape(r["cohort"])}</td><td>{r["guideline_version"]}</td><td>{r["decisions"]:,}</td><td>{r["returns"]:,}</td><td>{r["returns"]/r["decisions"]:.1%}</td></tr>' for r in d["cohort_version_reviewed"])
    volume=d["attempts_by_month"]
    geo=d["domain_coverage"]
    body="".join(f'<tr><td>{html.escape(r["name"])}</td><td>{r["tasks"]:,}</td><td>{r["accepted"]:,}</td></tr>' for r in geo)
    months="".join(f'<tr><td>{html.escape(r["month"])}</td><td>{r["n"]:,}</td></tr>' for r in volume)
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Atlas population distributions</title>
    <style>body{{max-width:850px;margin:auto;padding:2rem;font:16px/1.5 system-ui;color:#153436}}h1,h2{{line-height:1.15}}table{{border-collapse:collapse;width:100%;margin:1rem 0 2.5rem}}td,th{{text-align:left;border-bottom:1px solid #bdcdca;padding:.42rem}}meter{{width:100%;accent-color:#006961}}caption{{text-align:left;font-weight:650}}p{{max-width:74ch}}td{{font-variant-numeric:tabular-nums}}@media(max-width:600px){{body{{padding:.8rem}}}}</style>
    <main><p>Synthetic data • Portfolio simulation</p><h1>Population distributions</h1><p>Profile {html.escape(receipt["profile"])} includes {receipt["counts"]["attempts"]:,} generated attempts across {receipt["counts"]["months"]} calendar months. The tables use actual rows in the generated database.</p>
    <h2>Recorded handling time</h2><table><caption>Completed submission attempts by active minutes</caption><thead><tr><th>Minutes</th><th>Relative frequency</th><th>Attempts</th></tr></thead><tbody>{bars}</tbody></table>
    <h2>Review dispositions</h2><p>The pilot version applies to Juniper during a later interval. These are crude descriptive return rates. An inference about causation requires matched periods, comparable case mix and evidence review.</p><table><thead><tr><th>Cohort</th><th>Guideline</th><th>Decisions</th><th>Returns</th><th>Rate</th></tr></thead><tbody>{cr}</tbody></table>
    <h2>Domain coverage</h2><table><thead><tr><th>Domain</th><th>Distinct tasks</th><th>Currently accepted</th></tr></thead><tbody>{body}</tbody></table>
    <h2>Monthly demand</h2><table><thead><tr><th>UTC month</th><th>Attempts</th></tr></thead><tbody>{months}</tbody></table>
    <h2>Generator artifacts</h2><p>Batch allocation fixes six primary reviews and one additional vote per ten attempts, which creates regularity in ID order. Times are capped at 105 active minutes. Shared source media and repeated template families reduce storage and diversity. These properties limit transfer from simulated outcomes to production.</p></main></html>"""
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("receipt",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    a.output.parent.mkdir(parents=True,exist_ok=True)
    a.output.write_text(render(json.loads(a.receipt.read_text())),encoding="utf8")
