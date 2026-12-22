"""One ledger-backed factual source for leadership, client updates and the executive PDF."""
from datetime import datetime,timezone
import hashlib
import html
import json
from pathlib import Path
from .runtime import BANNER
from .metrics import dashboard

def generate(c,out,project_id=1):
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen.canvas import Canvas
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    data=dashboard(c,project_id);project=dict(c.execute('SELECT * FROM projects WHERE id=?',(project_id,)).fetchone())
    milestones=[dict(r) for r in c.execute('SELECT m.title,m.status,m.due_at,u.name owner FROM op_milestones m LEFT JOIN users u ON u.id=m.owner_id WHERE m.project_id=? ORDER BY m.due_at',(project_id,))]
    releases=[dict(r) for r in c.execute('SELECT name,version,status,sample_size,sha256 FROM op_releases WHERE project_id=? ORDER BY id',(project_id,))]
    people=dict(c.execute('SELECT id,name FROM users'));metrics={m['key']:m for m in data['metrics']};alerts=data['alerts']
    manifest=json.loads(c.execute('SELECT payload FROM world_manifest WHERE id=1').fetchone()[0])
    source={'profile':manifest['config']['profile'],'generator_version':manifest['config']['generator_version'],
            'seed':manifest['config']['seed'],'baseline_attempts':manifest['config']['volume'],'baseline_content_sha256':manifest['content_sha256']}
    scope=f"{source['profile']} v{source['generator_version']} / seed {source['seed']} / {source['baseline_attempts']:,} baseline attempts"
    evidence={'source_population':source,'label':BANNER,'project':project,'cutoff':data['cutoff'],'metrics':data['metrics'],'incidents':alerts,'milestones':milestones,'releases':releases}
    from .extended_metrics import extended_metrics
    evidence['extended_metrics']=extended_metrics(c,project_id,{})
    from .audit_statistics import release_domain_report
    evidence['release_domain_audits']={str(r[0]):release_domain_report(c,r[0]) for r in
        c.execute('SELECT id FROM op_releases WHERE project_id=? ORDER BY id',(project_id,))}
    content=json.dumps(evidence,ensure_ascii=False,sort_keys=True,indent=2);run_id=hashlib.sha256(content.encode()).hexdigest()[:16]
    (out/'report-data.json').write_text(content)
    def pretty(k):
        m=metrics[k];v=m['value']
        if v is None:return 'Insufficient data'
        return f'${v:,.2f}' if m['unit']=='USD' else (f'{v:,.2f}%' if m['unit']=='%' else f'{v:,}')
    project_name=project['name'];header=f'{BANNER}\n\nEngagement: {project_name} · Economic cutoff {data["cutoff"]} · Evidence {run_id}\n'
    header+=f'\nSource population {scope}. Project metrics include scoped operational activity.\n'
    client=['# Client status update','',header,f'{pretty("throughput")} distinct tasks are currently accepted against a target of {project["target"]:,}. First-pass yield is {pretty("first_pass_yield")}.','', '## Milestones','']
    for r in milestones:client.append(f'- {r["title"]} · {r["status"]} · due {r["due_at"][:10]}')
    client+=['','## Release status','']+[f'- {r["name"]} v{r["version"]} · {r["status"]}' for r in releases]
    for r in alerts:client.append(f'\n{r["title"]}. Status {r["status"]}. Next update {r["next_update"]}.')
    (out/'client-update.md').write_text('\n'.join(client)+'\n')
    incident=['# Incident review','',header,'The following items reflect the current investigation. A causal finding requires a matched comparison and independent verification.','']
    for r in alerts:
        incident.extend([f'## {r["title"]}','',f'{r["reason"]} Owner {people.get(r["owner_id"],"unassigned")}. Next update {r["next_update"]}.',''])
        for a in c.execute('SELECT a.title,a.status,u.name FROM op_actions a LEFT JOIN users u ON u.id=a.owner_id WHERE a.incident_id=?',(r['id'],)):incident.append(f'- {a[0]} · {a[1]} · {a[2]}')
    (out/'incident-review.md').write_text('\n'.join(incident)+'\n')
    pdf=Canvas(str(out/'executive-report.pdf'),pagesize=A4,invariant=1);width,height=A4
    def txt(x,y,s,size=11,color='#233e44',bold=False):pdf.setFont('Helvetica-Bold' if bold else 'Helvetica',size);pdf.setFillColor(HexColor(color));pdf.drawString(x,y,str(s))
    def wrapped(s,x,y,w=483,size=10):
        from reportlab.lib.utils import simpleSplit
        for line in simpleSplit(str(s),'Helvetica',size,w):
            txt(x,y,line,size);y-=15
        return y
    pdf.setTitle(project_name+' | Executive operating report')
    pdf.setFillColor(HexColor('#163941'));pdf.rect(0,height-104,width,104,fill=1,stroke=0)
    txt(42,height-31,'ATLAS   /   EXECUTIVE OPERATIONS',9,'#9ed8bd',True);txt(42,height-65,project_name,24,'#ffffff',True);txt(42,height-86,BANNER,9,'#d5e7e3')
    txt(42,height-130,'Operating position',16,bold=True);txt(42,height-148,'Demo clock '+data['cutoff']+'  |  USD simulated ledger',9,'#587277')
    y=height-181
    for k in ['throughput','first_pass_yield','rework_rate','recognized_revenue','cost','margin','audit_accuracy','client_acceptance']:
        m=metrics[k];txt(42,y,m['label'],11,bold=True);txt(265,y,pretty(k),12,'#176f60',True)
        y=wrapped(m['numerator_label']+(' / '+m['denominator_label'] if m['denominator_label'] else ''),42,y-15,size=8)-6
        pdf.setStrokeColor(HexColor('#d9e4e1'));pdf.line(42,y+2,width-42,y+2);y-=18
    txt(42,y-4,'Management attention',15,bold=True);y-=25
    for r in alerts[:2]:
        y=wrapped(r['title']+'  |  '+r['status'].upper(),42,y,size=10)
        y=wrapped('Owner '+people.get(r['owner_id'],'unassigned')+'  /  next update '+r['next_update'],42,y,size=9)-5
    txt(42,54,'Source population '+scope,8,'#587277')
    txt(42,38,'Evidence '+run_id+'  /  report-data.json',8,'#587277');txt(width-55,38,'01',8,'#587277')
    pdf.showPage();pdf.save()
    return {'run_id':run_id,'output':str(out),'metrics':len(metrics),'releases':len(releases),'incidents':len(alerts)}
