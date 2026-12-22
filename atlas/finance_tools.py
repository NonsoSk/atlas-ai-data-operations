"""Dual authorization of expenses and immutable, locally simulated invoices."""
import json
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from .op_common import ApiError,Binary,clock,event,integer,role,txt,need,digest,js
from .runtime import BANNER,ROOT

CATEGORIES=('training','onboarding','software','infrastructure','overhead','overtime','contingency','late penalty','rework')
def init_finance(c):
    c.executescript((ROOT/'migrations/030_finance.sql').read_text())
def invoice_pdf(name,issued,lines):
    from reportlab.pdfgen.canvas import Canvas
    buf=BytesIO();can=Canvas(buf,pagesize=(595,842),invariant=True);can.setTitle('Simulated invoice · '+name)
    def head():
        can.setFont('Helvetica-Bold',18);can.drawString(42,794,'Atlas | Simulated invoice');can.setFont('Helvetica',10);can.drawString(42,773,BANNER);can.drawString(42,750,name+'  |  '+issued);can.drawString(42,724,'Ledger entry                    Accepted task                                Amount (USD)')
    head();y=700
    for line in lines:
        if y<70:can.showPage();head();y=700
        can.drawString(42,y,str(line[0]));can.drawString(182,y,str(line[1]));can.drawRightString(455,y,f'{line[2]/100:,.2f}');y-=15
    if y<65:can.showPage();head();y=700
    can.setFont('Helvetica-Bold',11);can.drawRightString(455,y-8,f'Total USD {sum(r[2] for r in lines)/100:,.2f}');can.save();return buf.getvalue()
def finance(c,u,p,action,b,method):
    role(u,'admin','lead','finance','executive')
    now=clock(c)
    if action=='overview' and method=='GET':
        sums=dict(c.execute('SELECT kind,sum(amount_cents) FROM finance_net_ledger WHERE project_id=? AND event_at<=? GROUP BY kind',(p,now)))
        invoices=[dict(r) for r in c.execute('SELECT i.id,i.amount_cents,i.effective_at,CASE WHEN r.invoice_id IS NULL THEN \'outstanding\' ELSE \'paid\' END status FROM finance_invoices i LEFT JOIN finance_receipts r ON r.invoice_id=i.id AND r.event_at<=? WHERE i.project_id=? AND i.effective_at<=? ORDER BY i.id DESC',(now,p,now))]
        return {'earned_cents':sums.get('revenue',0),'cost_cents':sums.get('cost',0)-sums.get('cost_credit',0),'invoiced_cents':sum(i['amount_cents'] for i in invoices),'paid_cents':sum(i['amount_cents'] for i in invoices if i['status']=='paid'),'invoices':invoices,'requests':[dict(r) for r in c.execute('SELECT id,task_id,category,amount_cents,requested_by,status,reason FROM finance_requests WHERE project_id=? AND event_at<=? ORDER BY id DESC LIMIT 100',(p,now))],'categories':list(CATEGORIES)}
    if action=='invoice-pdf' and method=='GET':
        r=c.execute('SELECT id,content FROM finance_invoices WHERE id=? AND project_id=? AND effective_at<=?',(integer(b,'id'),p,now)).fetchone();need(r,'Invoice outside this scope.',404)
        return Binary(r[1],'application/pdf',f'atlas-simulated-invoice-{r[0]}.pdf')
    need(method=='POST','Use POST for a financial decision.',405)
    role(u,'finance','admin','lead');now=clock(c);reason=txt(b,'reason',3,1000);c.execute('BEGIN IMMEDIATE')
    req=b.get('request_id')
    if req is not None:
        need(isinstance(req,str) and 1<=len(req)<=160,'Invalid finance request key.')
        signature=digest(js([p,'finance-tools',action,b]))
        prior=c.execute('SELECT signature,response FROM op_requests WHERE user_id=? AND request_key=?',(u['id'],req)).fetchone()
        if prior:
            need(prior[0]==signature,'This request key was used with different input.',409)
            c.commit()
            return json.loads(prior[1])
    if action=='request':
        tid=integer(b,'task_id');need(c.execute('SELECT 1 FROM work_items WHERE project_id=? AND id=?',(p,tid)).fetchone(),'Choose a task in this project.');cat=txt(b,'category');need(cat in CATEGORIES,'Unknown expense category.')
        cents=integer(b,'amount_cents',1,100000000);rid=c.execute("INSERT INTO finance_requests(project_id,task_id,requested_by,category,amount_cents,reason,status,event_at) VALUES(?,?,?,?,?,?,'pending',?)",(p,tid,u['id'],cat,cents,reason,now)).lastrowid
    elif action in ('approve','reverse'):
        role(u,'admin','finance');rid=integer(b,'id');r=c.execute('SELECT * FROM finance_requests WHERE project_id=? AND id=?',(p,rid)).fetchone();need(r,'Unknown request.',404)
        need(r['requested_by']!=u['id'],'Independent approver required.',403)
        target='approved' if action=='approve' else 'reversed';need(r['status']==('pending' if action=='approve' else 'approved'),'Expense has already moved to another state.',409)
        if action=='reverse':
            lid=r['ledger_id'];c.execute('INSERT INTO finance_reversals VALUES(?,?,?,?)',(lid,u['id'],reason,now))
        else:
            lid=c.execute('INSERT INTO ledger(project_id,task_id,user_id,kind,amount_cents,event_at,source_key) VALUES(?,?,?,?,?,?,?)',(p,r['task_id'],u['id'],'cost',r['amount_cents'],now,f'expense-{rid}-{action}')).lastrowid
        c.execute('UPDATE finance_requests SET status=?,approved_by=?,ledger_id=? WHERE id=?',(target,u['id'],lid,rid))
    elif action=='invoice':
        role(u,'admin','finance');rows=c.execute("SELECT l.id,l.task_id,l.amount_cents FROM ledger l WHERE l.project_id=? AND l.kind='revenue' AND l.event_at<=? AND NOT EXISTS(SELECT 1 FROM finance_invoice_lines x WHERE x.ledger_id=l.id) ORDER BY l.id LIMIT 1000",(p,now)).fetchall()
        need(rows,'No unbilled earned items remain.',409);name=c.execute('SELECT name FROM projects WHERE id=?',(p,)).fetchone()[0];doc=invoice_pdf(name,now,rows)
        rid=c.execute('INSERT INTO finance_invoices(project_id,issuer,amount_cents,effective_at,content,sha256) VALUES(?,?,?,?,?,?)',(p,u['id'],sum(r[2] for r in rows),now,doc,sha256(doc).hexdigest())).lastrowid
        c.executemany('INSERT INTO finance_invoice_lines VALUES(?,?,?)',[(rid,r[0],r[2]) for r in rows])
    elif action=='settle':
        role(u,'admin','finance');rid=integer(b,'id');r=c.execute('SELECT amount_cents FROM finance_invoices WHERE id=? AND project_id=? AND effective_at<=?',(rid,p,now)).fetchone();need(r,'Invoice unavailable.',404)
        need(not c.execute('SELECT 1 FROM finance_receipts WHERE invoice_id=?',(rid,)).fetchone(),'Invoice already settled.',409)
        c.execute('INSERT INTO finance_receipts VALUES(?,?,?,?,?)',(rid,u['id'],r[0],now,reason))
    else:raise ApiError(404,'Unknown finance action.')
    result={'id':rid,'message':'Recorded simulated '+action+'.'}
    event(c,p,u,action,'finance',rid,reason)
    if req:
        c.execute('INSERT INTO op_requests VALUES(?,?,?,?)',(u['id'],req,signature,js(result)))
    c.commit()
    return result
