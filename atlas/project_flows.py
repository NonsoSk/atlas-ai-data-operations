"""Versioned requirements, project management, workforce and language consent."""
import hashlib
import json
from .op_common import *
from .workflows import outcome
from .releases import release_gates

def change(c,u,p,b,action):
    if action=="request":
        role(u,"client","lead","operations","admin")
        rid=ins(c,"op_changes",project_id=p,title=txt(b,"title",2,160),downstream=txt(b,"downstream"),status="requested")
    else:
        rid=integer(b,"record_id")
        r=record(c,"op_changes",rid,p)
        version(r,b)
        if action=="clarify":
            role(u,"lead","client","operations")
            note=txt(b,"clarification")
            need(r["status"] in ("requested","clarifying"),"Clarification is closed.",409)
            ins(c,"op_notes",project_id=p,resource="requirements",resource_id=rid,author_id=u["id"],body=note,created_at=clock(c))
            c.execute("UPDATE op_changes SET clarification=?,status='clarifying',version=version+1 WHERE id=?",(note,rid))
        elif action=="estimate":
            role(u,"lead","operations")
            need(r["status"]=="clarifying","Record clarification before estimating.",409)
            vals=[integer(b,"cost_cents",0),integer(b,"days",0,365),txt(b,"immediate"),txt(b,"phased"),txt(b,"decision"),rid]
            c.execute("UPDATE op_changes SET cost_cents=?,days=?,immediate=?,phased=?,decision=?,status='proposed',version=version+1 WHERE id=?",vals)
        elif action=="sign":
            role(u,"client")
            need(r["status"]=="proposed","Lead proposal required.",409)
            c.execute("UPDATE op_changes SET signed_by=?,status='approved',version=version+1 WHERE id=?",(u["id"],rid))
        elif action=="pilot":
            role(u,"lead")
            need(r["status"]=="approved" and r["signed_by"],"Client sign-off required.",409)
            cohort=txt(b,"cohort")
            rev=c.execute("SELECT coalesce(max(revision),1)+1 FROM op_versions WHERE project_id=?",(p,)).fetchone()[0]
            schema=txt(b,"schema_field",1,60)
            reserved={"id","role","session","password","project_id","record_id","version","request_id","tool","active_minutes","owner_id","answer","evidence"}
            need(schema.isidentifier() and not schema.startswith("_") and schema not in reserved,"Choose a unique evidence field distinct from built-in task fields.")
            preceding=c.execute("SELECT schema_json FROM op_versions WHERE project_id=? AND pilot_cohort IN (?, 'All') ORDER BY revision DESC LIMIT 1",(p,cohort)).fetchone()
            required=list(json.loads(preceding["schema_json"])["required"]) if preceding else ["answer","evidence"]
            need(schema not in required,"Field already exists in this cohort.")
            required.append(schema)
            ins(c,"op_versions",project_id=p,revision=rev,change_id=rid,schema_json=js({"required":required}),guideline=txt(b,"guideline"),rubric=txt(b,"rubric"),pilot_cohort=cohort,created_at=clock(c))
            trainees=c.execute("SELECT DISTINCT u.id FROM users u JOIN op_members m ON m.user_id=u.id WHERE u.role='contributor' AND u.cohort=? AND m.project_id=?",(cohort,p)).fetchall()
            need(trainees,"Select a cohort with project contributors.")
            c.executemany("INSERT INTO op_training(project_id,user_id,revision,status,reason) VALUES(?,?,?,'assigned',?)",[(p,t[0],rev,r['title']) for t in trainees])
            c.execute("UPDATE op_changes SET status='piloting',version=version+1 WHERE id=?",(rid,))
        else:
            raise ApiError(404,"Unknown requirements action.")
    event(c,p,u,action,"requirements",rid,str(b.get("reason",b.get("title",action))))
    return outcome("Requirement change saved.",rid)

def project_flow(c,u,p,b,action):
    if action=="read-alert":
        nid=integer(b,"notification_id")
        cursor=c.execute("UPDATE op_notifications SET read_at=? WHERE id=? AND project_id=? AND user_id=?",(clock(c),nid,p,u["id"]))
        need(cursor.rowcount,"Notification unavailable.",404)
        event(c,p,u,action,"notifications",nid,"User read the project notification.")
        return outcome("Alert marked read.",nid)
    if action=="share":
        role(u,"lead","admin")
        rid=integer(b,"record_id")
        milestone=record(c,"op_milestones",rid,p)
        version(milestone,b)
        c.execute("INSERT INTO op_milestone_sharing VALUES(?,?,?,?) ON CONFLICT(milestone_id) DO UPDATE SET authorized_by=excluded.authorized_by,authorized_at=excluded.authorized_at,shared_version=excluded.shared_version",(rid,u["id"],clock(c),milestone['version']))
        c.execute("""INSERT INTO op_notifications(project_id,user_id,resource,resource_id,message,created_at)
           SELECT s.project_id,s.user_id,'projects',?,'Approved milestone update',? FROM op_subscriptions s JOIN users v ON v.id=s.user_id
           WHERE s.project_id=? AND s.resource='milestones' AND v.role='client'""",(rid,clock(c),p))
        event(c,p,u,action,"projects",rid,txt(b,"reason"))
        return outcome("Current milestone approved for the client.",rid)
    if action=="subscribe":
        c.execute("INSERT OR IGNORE INTO op_subscriptions VALUES(?,?,'milestones')",(u["id"],p))
        event(c,p,u,action,"projects",None,"Subscribed to milestone alerts.")
        return dict(message="Subscribed to project milestone alerts.")
    role(u,"lead","operations","admin")
    if action=="create":
        owner=integer(b,"owner_id")
        assigned_user(c,p,owner)
        dep=b.get("dependency_id")
        if dep:
            record(c,"op_milestones",int(dep),p)
        rid=ins(c,"op_milestones",project_id=p,title=txt(b,"title"),status="planned",owner_id=owner,due_at=date_value(b,"due_at"),dependency_id=dep or None,criterion=txt(b,"criterion"),raci=str(b.get("raci","Project lead accountable")))
    else:
        rid=integer(b,"record_id")
        r=record(c,"op_milestones",rid,p)
        version(r,b)
        status=choice(b,"status",["planned","active","blocked","complete"])
        if r["dependency_id"] and status=="complete":
            dep=record(c,"op_milestones",r["dependency_id"],p)
            need(dep["status"]=="complete","Complete the critical dependency first.",409)
        owner=integer(b,"owner_id")
        assigned_user(c,p,owner)
        c.execute("UPDATE op_milestones SET status=?,owner_id=?,due_at=?,version=version+1 WHERE id=?",(status,owner,date_value(b,"due_at"),rid))
    c.execute("""INSERT INTO op_notifications(project_id,user_id,resource,resource_id,message,created_at)
        SELECT s.project_id,s.user_id,'projects',?,?,? FROM op_subscriptions s JOIN users v ON v.id=s.user_id
        WHERE s.project_id=? AND s.resource='milestones' AND v.role!='client'""",(rid,"Milestone "+str(rid)+" "+action,clock(c),p))
    event(c,p,u,action,"projects",rid,str(b.get("reason",action)))
    return outcome("Milestone saved.",rid)

def incident(c,u,p,b,action):
    role(u,"lead","operations","qa","admin")
    if action=="declare":
        owner=integer(b,"owner_id")
        assigned_user(c,p,owner)
        rid=ins(c,"op_incidents",project_id=p,title=txt(b,"title"),status="investigating",owner_id=owner,batch=txt(b,"batch"),reason=txt(b,"reason"),next_update=date_value(b,"next_update"),due_at=date_value(b,"due_at"))
    else:
        rid=integer(b,"record_id")
        r=record(c,"op_incidents",rid,p)
        version(r,b)
        why=txt(b,"reason")
        if action=="remediate":
            owner=integer(b,"owner_id")
            assigned_user(c,p,owner)
            ins(c,"op_actions",project_id=p,incident_id=rid,title=txt(b,"title"),owner_id=owner,status="assigned",due_at=date_value(b,"due_at"),created_at=clock(c))
            status="remediating"
        else:
            status={"hold":"held","verify":"verified","reopen":"investigating"}[action]
            allowed={"hold":("investigating","remediating"),"verify":("held","remediating","investigating"),"reopen":("verified","closed")}
            need(r["status"] in allowed[action],"Invalid incident transition.",409)
            if action=="verify":
                evidence=txt(b,"evidence",5)
                why+=" | Verification: "+evidence
                c.execute("UPDATE op_actions SET status='verified',version=version+1 WHERE incident_id=?",(rid,))
        c.execute("UPDATE op_incidents SET status=?,reason=?,version=version+1,next_update=? WHERE id=?",(status,why,date_value(b,"next_update"),rid))
    event(c,p,u,action,"incidents",rid,txt(b,"reason"),after={"batch":b.get("batch")})
    return outcome("Incident and communication timeline updated.",rid)

def workforce(c,u,p,b,action):
    if action=="complete-training":
        role(u,"contributor")
        rid=integer(b,"training_id")
        row=c.execute("SELECT * FROM op_training WHERE id=? AND project_id=? AND user_id=?",(rid,p,u["id"])).fetchone()
        need(row and row['status']=='assigned',"No assigned training found.",404)
        c.execute("UPDATE op_training SET status='complete' WHERE id=?",(rid,))
    elif action=="allocate":
        role(u,"lead","operations","admin")
        tid=integer(b,"task_id")
        w=record(c,"work_items",tid,p)
        version(w,b)
        need(w["status"]=="open","Allocate unclaimed work only.",409)
        now=clock(c)
        ceiling=integer({"n":b.get("max_cost_cents",10000000)},"n",1,10000000)
        minutes=15*(w["difficulty"]+1)
        from .shift_replay import instant,place,stamp
        from datetime import date
        from fractions import Fraction
        holidays={date.fromisoformat(r[0]) for r in c.execute("SELECT day FROM world_calendar WHERE holiday=1")}
        deadline=instant(w["due_at"])
        for year in range(instant(now).year,deadline.year+1):
            holidays.update(date(year,month,day) for month,day in ((1,1),(5,1),(12,25)))
        pool=c.execute("""SELECT s.user_id,coalesce((SELECT sh.hours FROM op_shifts sh WHERE sh.project_id=m.project_id AND sh.worker_id=u.id
             AND sh.start_at<=? AND sh.end_at>? ORDER BY sh.id DESC LIMIT 1),min(s.hours,v.hours_week)) capacity,min(s.hours,v.hours_week) regular,v.agreement,v.start_at,v.end_at,v.weekly_absence_day,v.shift_offset,
             (SELECT rr.cents FROM world_rates rr WHERE rr.user_id=u.id AND rr.effective_at<=? ORDER BY rr.effective_at DESC LIMIT 1) rate,
             (SELECT count(*) FROM work_items a WHERE a.owner_id=u.id AND a.status='claimed') queue
             FROM op_skills s JOIN users u ON u.id=s.user_id JOIN op_members m ON m.user_id=u.id AND m.project_id=?
             JOIN world_workers v ON v.user_id=u.id
             WHERE u.role='contributor' AND u.language=? AND s.qualified=1 AND s.domain_id=?
             AND v.start_at<=? AND (v.end_at IS NULL OR v.end_at>?)
             AND NOT EXISTS(SELECT 1 FROM op_qualifications q WHERE q.project_id=m.project_id AND q.worker_id=u.id AND q.domain_id=s.domain_id AND q.status!='qualified')""",
             (now,now,now,p,txt(b,"language"),w["domain_id"],now,now))
        choices=[]
        for candidate in pool:
            cost=candidate["rate"] if candidate["agreement"]=="per_task" else round(Fraction((candidate["rate"] or 0)*minutes,60))
            queued=[15*(row[0]+1) for row in c.execute("SELECT difficulty FROM work_items WHERE owner_id=? AND status='claimed' ORDER BY due_at,id",(candidate['user_id'],))]
            load=sum(queued)+minutes
            if not cost or cost>ceiling or load>candidate["capacity"]*60 or deadline<=instant(now):
                continue
            worker=dict(candidate,start=instant(candidate["start_at"]),exit=instant(candidate["end_at"]) if candidate["end_at"] else None)
            overrides=[(instant(a),instant(b),h) for a,b,h in c.execute("SELECT start_at,end_at,hours FROM op_shifts WHERE project_id=? AND worker_id=? AND end_at>? AND start_at<? ORDER BY start_at",(p,candidate["user_id"],now,w["due_at"]))]
            cursor=instant(now)
            boundaries=sorted({cursor,deadline,*[t for a,b,h in overrides for t in (a,b) if cursor<t<deadline]})
            for duration in [*queued,minutes]:
                placed=None
                for left,right in zip(boundaries,boundaries[1:]):
                    if right<=cursor:continue
                    worker["hours_week"]=next((h for a,b,h in overrides if a<=left<b),candidate["regular"])
                    placed=place(max(cursor,left),duration*60,worker,holidays,right)
                    if placed:
                        cursor=placed[1]
                        break
                if not placed:break
            if not placed:continue
            choices.append((load/(candidate["capacity"]*60),cost,candidate["user_id"],candidate["queue"],candidate["capacity"],stamp(cursor)))
        need(choices,"No qualified project worker fits the requested language, current shift, available hours, permitted cost and task deadline.",409)
        utilization,cost,uid,queue,hours,finishes=min(choices)
        from .workflows import task_action
        result=task_action(c,u,p,dict(record_id=tid,version=w["version"],owner_id=uid,reason=f"Skill and language match. {queue} prior assignments, {hours} available hours, projected utilization {utilization:.1%}, estimated cost {cost} cents; due date feasible."),"assign")
        return {**result,"allocation":{"worker_id":uid,"queued_tasks":queue,"hours":hours,"projected_utilization":utilization,"estimated_cost_cents":cost,"deadline":w["due_at"],"planned_finish":finishes}}
    else:
        role(u,"lead","operations","admin")
        if action=="intake":
            domain=integer(b,"domain_id")
            need(c.execute("SELECT 1 FROM domains WHERE id=?",(domain,)).fetchone(),"Unknown domain.")
            rid=ins(c,"op_enrollments",project_id=p,name=txt(b,"name",2,100),domain_id=domain,language=txt(b,"language",1,50),stage="candidate",owner_id=u["id"],reason=txt(b,"reason"))
        else:
            rid=integer(b,"record_id")
            r=record(c,"op_enrollments",rid,p)
            version(r,b)
            stage=choice(b,"stage",["trial","qualified","training","active","requalification","appeal","restricted"])
            allowed={"candidate":["trial"],"trial":["qualified","training"],"qualified":["training"],"training":["active","requalification"],"active":["requalification","restricted"],"restricted":["appeal"],"requalification":["training","appeal"],"appeal":["training","active"]}
            need(stage in allowed.get(r["stage"],[]),"Invalid qualification transition.",409)
            why=txt(b,"reason")
            linked=c.execute("SELECT worker_id FROM op_enrollment_workers WHERE enrollment_id=?",(rid,)).fetchone()
            if stage=="active" and not linked:
                # Successful onboarding creates one allocatable worker. The signed historical manifest remains a baseline.
                rate=integer(b,"hourly_rate_cents",1,1000000)
                hours=integer(b,"weekly_hours",1,60)
                uid=ins(c,"users",name=r["name"],role="contributor",client_id=None,cohort="Onboarding",language=r["language"])
                c.execute("INSERT INTO op_members VALUES(?,?)",(uid,p))
                c.execute("INSERT INTO world_workers VALUES(?,?,?,?,?,?,?,?,?)",(uid,r["domain_id"],0,hours,"hourly",clock(c),None,1,-1))
                c.execute("INSERT INTO world_rates VALUES(?,?,?)",(uid,clock(c),rate))
                c.execute("INSERT INTO op_skills VALUES(?,?,1,?)",(uid,r["domain_id"],hours))
                c.execute("INSERT INTO op_enrollment_workers VALUES(?,?)",(rid,uid))
            elif linked:
                uid=linked[0]
                if r["stage"]=="appeal":
                    previous=c.execute("SELECT decided_by FROM op_qualifications WHERE project_id=? AND worker_id=? AND domain_id=?",(p,uid,r["domain_id"])).fetchone()
                    need(not previous or previous[0]!=u["id"],"Use an independent supervisor to resolve the restriction appeal.",403)
                if stage in ("restricted","requalification","active"):
                    qstatus="qualified" if stage=="active" else "restricted" if stage=="restricted" else "training"
                    if qstatus=="restricted":why+=" | "+txt(b,"evidence",5)
                    c.execute("INSERT INTO op_qualifications VALUES(?,?,?,?,?,?,?,1) ON CONFLICT(project_id,worker_id,domain_id) DO UPDATE SET status=excluded.status,reason=excluded.reason,decided_by=excluded.decided_by,decision_at=excluded.decision_at,version=op_qualifications.version+1",(p,uid,r["domain_id"],qstatus,why,u["id"],clock(c)))
            c.execute("UPDATE op_enrollments SET stage=?,reason=?,owner_id=?,version=version+1 WHERE id=?",(stage,why,u["id"],rid))
    event(c,p,u,action,"workforce",rid,str(b.get("reason",action)))
    return outcome("Workforce record saved.",rid)
