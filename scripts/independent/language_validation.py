"""Independent synthetic collection checks. No speech, human participants or external services."""
import argparse
import base64
import io
import json
import sys
import tempfile
import zipfile
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.pipeline import make_pipeline

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from atlas.operations import ApiError,dispatch,init_ops,provision_demo,seed_ops
from atlas.research.language import prototypes
from atlas.world import connect,init_db,seed

CHALLENGE={
    "payment_status":["Do I still owe you money?", "Has the transfer cleared?", "How much is left to pay?", "Confirm whether my fee was received."],
    "order_tracking":["When will my items reach me?", "Tell me where the courier is.", "Where did you send my box?", "Can you locate my goods in transit?"],
    "reschedule":["Tomorrow is inconvenient. Is Friday available instead?", "Bring our visit forward a day.", "I need another time for the consultation.", "Postpone the session by one week."],
    "withdraw_consent":["Delete the voice clip I contributed.", "I no longer agree to inclusion.", "Do not retain my participation data.", "Cancel permission for my interview."]}


def intent_audit():
    records=prototypes()
    partitions={s:[r for r in records if r["split"]==s] for s in ["train","validation","test"]}
    train=partitions["train"]
    train_text={r["transcript"].casefold().strip() for r in train}
    out={}
    for name,rows in partitions.items():
        out[name]=dict(n=len(rows),speakers=len({r["speaker"] for r in rows}),in_train_text=sum(r["transcript"].casefold().strip() in train_text for r in rows),
            speakers_in_train=len({r["speaker"] for r in rows}&{r["speaker"] for r in train}))
    models=[]
    valid=partitions["validation"]
    for strength in [.3,1,3]:
        m=make_pipeline(TfidfVectorizer(analyzer="char_wb",ngram_range=(3,5)),LogisticRegression(C=strength,random_state=42))
        m.fit([r["transcript"] for r in train],[r["intent"] for r in train])
        models.append((m.score([r["transcript"] for r in valid],[r["intent"] for r in valid]),-strength,m))
    model=max(models,key=lambda r:r[:2])[2]
    for name,rows in {"published_test":[(r["intent"],r["transcript"]) for r in partitions["test"]],
                      "audit_paraphrases":[(k,v) for k,vs in CHALLENGE.items() for v in vs]}.items():
        labels,texts=zip(*rows)
        pred=list(model.predict(texts))
        out[name]=dict(correct=sum(q==p for q,p in zip(labels,pred)),n=len(rows),report=classification_report(labels,pred,zero_division=0,output_dict=True),
                       errors=[dict(text=t,expected=q,predicted=p) for t,q,p in zip(texts,labels,pred) if q!=p])
    return out


def collection():
    with tempfile.TemporaryDirectory(prefix="atlas-language-audit-") as folder:
        db=connect(Path(folder)/"atlas.sqlite")
        try:
            init_db(db)
            seed(db,profile="tiny")
            init_ops(db)
            seed_ops(db)
            provision_demo(db,"independent-local-fixture")
            sessions={}
            def req(user,method,path,body=None):
                if user not in sessions:sessions[user]=dispatch(db,"POST","/login",{},{"login":user,"password":"independent-local-fixture"})["token"]
                return dispatch(db,method,path,{},body or {},sessions[user])
            def post(u,m,k,**kw):return req(u,"POST",f"/modules/{m}/actions/{k}",kw)["id"]
            def status(fn):
                try:fn()
                except ApiError as e:return e.status
                return 200
            wav=(ROOT/"fixtures/media/signal.wav").read_bytes()
            result={}
            ids={}
            for key,allowed in [("internal",False),("explicit_export",True)]:
                entered=post("lead","tasks","create",title="Independent synthetic language release fixture",domain_id=db.execute("select domain_id from projects where id=1").fetchone()[0],due_at="2026-12-12")
                post("contributor","tasks","claim",record_id=entered,version=1)
                attempt=req("contributor","POST","/modules/tasks/actions/submit",dict(record_id=entered,version=2,answer="19550",evidence="B2:B4",tool="spreadsheet",active_minutes=5))["attempt_id"]
                post("reviewer","review","vote",record_id=attempt,decision="accept",evidence="B2:B4",reason="Independently checked fixture addition.")
                purpose="Internal calibration only. Exclude client redistribution." if not allowed else "Include the synthetic tone in this project's client release."
                sid=post("contributor","datasets","speaker",alias="Fictional tone "+key,language="English",dialect="No speech, synthetic calibration tone",
                    purpose=purpose,consent_version=2,client_release_consent=allowed)
                aid=post("contributor","datasets","sample",speaker_id=sid,transcript="[tone]",translation="[tone]",intent="calibration",source="locally generated tone",
                         audio_base64=base64.b64encode(wav).decode(),required_reviews=2)
                post("contributor","datasets","segment",sample_id=aid,start_ms=125,end_ms=400,transcript="[tone]",translation="[tone]")
                ids[key]=(sid,aid)
                r={"audio_returns_identical_bytes":req("contributor","GET",f"/audio/{aid}").data==wav,
                   "unrelated_contributor_audio":status(lambda:req("contributor2","GET",f"/audio/{aid}"))}
                post("qa","datasets","verify-sample",sample_id=aid,decision="verify",reason="Confirmed timing of artificial tone.")
                r["status_after_one"]=db.execute("select status from op_samples where id=?",(aid,)).fetchone()[0]
                post("expert","datasets","verify-sample",sample_id=aid,decision="return",reason="Review the end marker.")
                r["conflict"]=db.execute("select status from op_samples where id=?",(aid,)).fetchone()[0]
                r["previous_reviewer_adjudication"]=status(lambda:post("expert","datasets","adjudicate-sample",sample_id=aid,decision="verify",evidence="Recheck tone."))
                post("expert2","datasets","adjudicate-sample",sample_id=aid,decision="verify",evidence="Compared the endpoint with the audio.")
                try:
                    rid=post("lead","datasets","freeze",name="Synthetic release "+key,task_ids=[entered],sample_ids=[aid])
                except ApiError as e:r["freeze_status"]=e.status
                else:
                    r["freeze_status"]=200
                    post("qa","datasets","audit",record_id=rid,task_id=entered,outcome="correct",reason="Synthetic audit complete.")
                    post("lead","datasets","publish",record_id=rid,reason="Fixture census complete.")
                    with zipfile.ZipFile(io.BytesIO(req("client","GET",f"/package/{rid}").data)) as archive:
                        sample=json.loads(archive.read("language.jsonl"))
                        r["client_received_audio"]=archive.read(sample["audio"]["path"])==wav
                        r["exported_consent_purpose"]=sample.get("purpose")
                        r["exported_consent_version"]=sample["consent_version"]
                        r["exported_sample"]={field:sample[field] for field in
                            ("id","language","split","transcript","translation","intent","segments")}
                    r["package_id"]=rid
                    if db.execute("SELECT 1 FROM sqlite_master WHERE name='op_language_export_consents'").fetchone():
                        db.execute("UPDATE op_speakers SET consent_version=consent_version+1 WHERE id=?",(sid,))
                        r["changed_consent_version_download"]=status(lambda:req("client","GET",f"/package/{rid}"))
                        db.execute("UPDATE op_speakers SET consent_version=consent_version-1 WHERE id=?",(sid,))
                        db.execute("UPDATE op_speakers SET purpose=purpose||' changed' WHERE id=?",(sid,))
                        r["changed_consent_purpose_download"]=status(lambda:req("client","GET",f"/package/{rid}"))
                        db.execute("UPDATE op_speakers SET purpose=? WHERE id=?",(purpose,sid))
                        db.commit()
                post("contributor","datasets","withdraw",speaker_id=sid,reason="Synthetic exercise is complete.")
                r["withdrawn_audio"]=status(lambda:req("contributor","GET",f"/audio/{aid}"))
                if "package_id" in r:
                    r["withdrawn_package"]=status(lambda:req("client","GET",f"/package/{rid}"))
                    r["withdrawal_remediation"]=db.execute("select count(*) from op_withdrawals where speaker_id=? and release_id=?",(sid,rid)).fetchone()[0]
                result[key]=r
            result["empty_ehugbo_coverage"]=next(x for x in req("lead","GET","/language")["coverage"] if x["language"]=="Ehugbo")["speakers"]
            if db.execute("SELECT count(*) FROM sqlite_master WHERE name='op_linguistic_qualifications'").fetchone()[0]:
                # Simulate future qualification mechanics using an invented language and text only.
                sid=post("contributor","datasets","speaker",alias="Invented future contributor",language="Audit fixture language",dialect="invented variety",
                         purpose="Internal calibration only",consent_version=1,collection_kind="participant collection")
                aid=post("contributor","datasets","sample",speaker_id=sid,transcript="[placeholder]",translation="[placeholder]",intent="calibration",source="scripted future-path fixture")
                uid=db.execute("SELECT user_id FROM op_accounts WHERE login='expert'").fetchone()[0]
                vote=lambda:post("expert","datasets","verify-sample",sample_id=aid,decision="verify",reason="Synthetic rubric test only.")
                flow={"unqualified":status(vote)}
                for dialect in ["other invented variety","invented variety"]:
                    post("lead","datasets","linguistic-qualification",verifier_id=uid,language="Audit fixture language",dialect=dialect,
                         decision="recognize",evidence="Simulated appointment for this invented language.")
                    flow[dialect]=status(vote)
                result["future_qualification_fixture"]=flow
            return result
        finally:db.close()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--output",type=Path,default=ROOT/"evidence/independent/research/language.json")
    args=p.parse_args()
    out={"intent":intent_audit(),"collection":collection(),"all_inputs":"Invented English strings and one non-speech tone."}
    args.output.write_text(json.dumps(out,indent=2)+"\n")
    print(out["collection"])
