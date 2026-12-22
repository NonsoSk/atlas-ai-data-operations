"""Scoped, immutable dashboard snapshots with frozen economic time and source totals."""
from hashlib import sha256
import json
from .metrics import dashboard
from .extended_metrics import extended_metrics
from .op_common import clock,utc,event,role,txt,need

def init_snapshots(c):
    c.executescript("""CREATE TABLE IF NOT EXISTS dashboard_snapshots(id INTEGER PRIMARY KEY,project_id INTEGER NOT NULL REFERENCES projects,user_id INTEGER NOT NULL REFERENCES users,name TEXT NOT NULL,economic_at TEXT NOT NULL,system_at TEXT NOT NULL,filters TEXT NOT NULL,payload TEXT NOT NULL,checksum TEXT NOT NULL,UNIQUE(project_id,name));
    CREATE TRIGGER IF NOT EXISTS snapshots_immutable BEFORE UPDATE ON dashboard_snapshots BEGIN SELECT RAISE(ABORT,'Historical snapshots are immutable'); END;""")
def snapshot(c,u,p,method,b):
    role(u,'lead','qa','operations','admin','executive','finance')
    if method=='GET':
        if b.get('id'):
            r=c.execute('SELECT * FROM dashboard_snapshots WHERE project_id=? AND id=?',(p,int(b['id']))).fetchone();need(r,'Snapshot outside the current scope.',404)
            content=r['payload'];need(sha256(content.encode()).hexdigest()==r['checksum'],'Snapshot checksum failed.',409);return {**dict(r),'payload':json.loads(content),'filters':json.loads(r['filters'])}
        return {'rows':[dict(r) for r in c.execute('SELECT id,name,economic_at,system_at,checksum FROM dashboard_snapshots WHERE project_id=? ORDER BY id DESC LIMIT 100',(p,))]}
    name=txt(b,'name',1,80);filters=b.get('filters') or {}
    need(isinstance(filters,dict) and set(filters)<={'domain','cohort','language','version','risk','start','end','client'} and all(isinstance(v,str) and len(v)<101 for v in filters.values()),'Unknown scope filter.')
    c.execute('BEGIN IMMEDIATE')
    d=dashboard(c,p,filters);extension=extended_metrics(c,p,filters)
    data={'metrics':d['metrics']+extension['metrics'],'period_basis':d['period_basis'],'alerts':d['alerts'],'handling_by_difficulty':extension['handling_by_difficulty']}
    encoded=json.dumps(data,ensure_ascii=False,sort_keys=True);checksum=sha256(encoded.encode()).hexdigest()
    sid=c.execute('INSERT INTO dashboard_snapshots(project_id,user_id,name,economic_at,system_at,filters,payload,checksum) VALUES(?,?,?,?,?,?,?,?)',(p,u['id'],name,clock(c),utc(),json.dumps(filters,sort_keys=True),encoded,checksum)).lastrowid
    event(c,p,u,'freeze-snapshot','dashboard',sid,name,after={'checksum':checksum});c.commit();return {'id':sid,'checksum':checksum}
