"""Blinded practice, availability and human-reviewed qualification changes."""
from .op_common import *

def workforce_extra(c,u,p,b,key):
    now=clock(c)
    if key in ("schedule","assess","qualification"):
        role(u,"lead","operations","admin")
        uid=integer(b,"worker_id")
        assigned_user(c,p,uid,["contributor","reviewer","expert"])
    else:
        role(u,"contributor","reviewer")
        uid=u["id"]
    if key=="schedule":
        begins=date_value(b,"start_at")
        ends=date_value(b,"end_at")
        need(ends>begins,"Shift end must follow start.")
        hours=integer(b,"hours",0,60)
        need(not c.execute("SELECT 1 FROM op_shifts WHERE project_id=? AND worker_id=? AND start_at<? AND end_at>?",(p,uid,ends,begins)).fetchone(),"Overlapping availability already exists.",409)
        rid=ins(c,"op_shifts",project_id=p,worker_id=uid,start_at=begins,end_at=ends,hours=hours,reason=txt(b,"reason"))
    elif key=="answer-assessment":
        rid=integer(b,"assessment_id")
        assessment=record(c,"op_assessments",rid,p)
        need(assessment["worker_id"]==uid,"Assessment belongs to another worker.",403)
        need(assessment["status"]=="assigned","Assessment is closed.",409)
        value=integer(b,"value",-10000000,10000000)
        evidence=txt(b,"evidence")
        public=json.loads(assessment["source_json"])
        correct=int(sum(public['cells'].values())==value and "B2:B4" in evidence.upper())
        c.execute("UPDATE op_assessments SET status='scored',submitted_value=?,evidence=?,correct=?,scored_at=? WHERE id=?",(value,evidence,correct,now,rid))
    else:
        domain=integer(b,"domain_id")
        need(c.execute("SELECT 1 FROM domains WHERE id=?",(domain,)).fetchone(),"Unknown skill domain.")
        if key=="assess":
            n=c.execute("SELECT coalesce(max(round),0)+1 FROM op_assessments WHERE project_id=? AND worker_id=? AND domain_id=?",(p,uid,domain)).fetchone()[0]
            public=dict(file=f"assessment-{domain}-{n}.csv",units="integer cents",instruction="Sum signed values and cite the source cell range.",cells={"B2":10000+100*(uid%31),"B3":1000+90*n,"B4":-50*(1+n%5)})
            rid=ins(c,"op_assessments",project_id=p,worker_id=uid,domain_id=domain,source_json=js(public),round=n,status="assigned",created_at=now)
        else:
            q=c.execute("SELECT * FROM op_qualifications WHERE worker_id=? AND domain_id=? AND project_id=?",(uid,domain,p)).fetchone()
            version_no=q["version"] if q else 0
            if q:
                version(dict(q),b)
            if key=="appeal-restriction":
                need(q and q['status']=="restricted","No restriction available to appeal.",409)
                status="appealed"
            else:
                status=choice(b,"qualification",["qualified","training","restricted"])
                observed=c.execute("SELECT correct FROM op_assessments WHERE project_id=? AND worker_id=? AND domain_id=? AND status='scored' ORDER BY id DESC LIMIT 1",(p,uid,domain)).fetchone()
                need(observed,"Review a completed assessment and its evidence before a qualification decision.",409)
                if q and q["status"]=="appealed":
                    need(u["id"]!=q["decided_by"],"Appeal requires an independent human decision maker.",403)
            evidence=txt(b,"reason",5)
            if key=="qualification" and status=="restricted":
                need(len(txt(b,"evidence",5))>=5,"Document evidence beyond timing.")
                evidence+=" | "+b["evidence"]
            # Preserve the previous decision maker on appeal, so they cannot resolve their own restriction.
            who=q["decided_by"] if key=="appeal-restriction" else u["id"]
            c.execute("""INSERT INTO op_qualifications VALUES(?,?,?,?,?,?,?,?) ON CONFLICT(project_id,worker_id,domain_id)
                DO UPDATE SET status=excluded.status,reason=excluded.reason,decided_by=excluded.decided_by,decision_at=excluded.decision_at,version=excluded.version""",(p,uid,domain,status,evidence,who,now,version_no+1))
            if status=="qualified":
                c.execute("INSERT OR IGNORE INTO op_skills VALUES(?,?,1,30)",(uid,domain))
            rid=uid
    event(c,p,u,key,"workforce",rid,str(b.get("reason",key)),after={"worker_id":uid})
    return dict(message="Workforce decision saved.",id=rid)

def summary(c,u,p):
    myself=u["role"] in ("contributor","reviewer")
    scope=" AND worker_id=?" if myself else ""
    binds=[p,u["id"]] if myself else [p]
    def rows(sql):
        return [dict(r) for r in c.execute(sql,binds)]
    assessments=rows("SELECT id,worker_id,domain_id,round,source_json,status,correct FROM op_assessments WHERE project_id=?"+scope+" ORDER BY id DESC LIMIT 50")
    for x in assessments:
        x["source"]=json.loads(x.pop("source_json"))
    qualifications=rows("SELECT worker_id,domain_id,status,reason,version FROM op_qualifications WHERE project_id=?"+scope+" ORDER BY decision_at DESC LIMIT 50")
    shifts=rows("SELECT id,worker_id,start_at,end_at,hours,reason FROM op_shifts WHERE project_id=?"+scope+" ORDER BY start_at LIMIT 50")
    result=dict(assessments=assessments,qualifications=qualifications,availability=shifts)
    if not myself:
        cutoff=clock(c)
        pool=c.execute("""SELECT count(*),sum(v.end_at IS NULL OR v.end_at>?) FROM world_workers v JOIN op_members m ON m.user_id=v.user_id
          JOIN users u ON u.id=v.user_id WHERE m.project_id=? AND u.role='contributor' AND v.start_at<=?""",(cutoff,p,cutoff)).fetchone()
        result['retention']={"cohort":"All onboarded contributors assigned to this project by cutoff","enrolled":pool[0],"retained":pool[1] or 0,"cutoff":cutoff}
        result['available_skills']=[dict(r) for r in c.execute("SELECT k.user_id,u.name,k.domain_id,k.hours FROM op_skills k JOIN users u ON u.id=k.user_id JOIN op_members m ON m.user_id=u.id WHERE m.project_id=? AND u.role='contributor' ORDER BY k.user_id LIMIT 50",(p,))]
    return result
