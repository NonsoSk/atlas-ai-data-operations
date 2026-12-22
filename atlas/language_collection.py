"""Consent-aware audio capture, replayable annotations and independent synthetic verification."""
import base64
import binascii
import io
import wave
from pathlib import Path
from .op_common import *

ROLES=("lead","operations","qa","expert","contributor","admin")
def parse_audio(encoded):
    need(isinstance(encoded,str) and 0<len(encoded)<=700000,"Provide a PCM WAV recording of up to 512 KB.")
    try:
        data=base64.b64decode(encoded,validate=True)
        need(44<len(data)<=512000 and data[:4]==b"RIFF" and data[8:12]==b"WAVE","Use a PCM WAV up to 512 KB.")
        with wave.open(io.BytesIO(data)) as w:
            channels=w.getnchannels();frames=w.getnframes();rate=w.getframerate();width=w.getsampwidth()
            need(w.getcomptype()=="NONE" and 1<=channels<=2 and width in (1,2,3,4) and 8000<=rate<=96000,"Use mono or stereo PCM WAV at 8–96 kHz.")
            ms=round(frames/rate*1000)
            need(100<=ms<=30000 and len(w.readframes(frames))==frames*channels*width,"Recording is truncated or outside the 0.1–30 second limit.")
        return data,ms
    except (wave.Error,EOFError,binascii.Error,OverflowError):
        raise ApiError(422,"Unreadable PCM WAV recording.")
def put_audio(c,sid,data,ms):
    ins(c,"op_audio",sample_id=sid,mime="audio/wav",sha256=hashlib.sha256(data).hexdigest(),duration_ms=ms,byte_count=len(data),data=data)
def ensure_owner(c,u,s):
    if u["role"]=="contributor":
        registered=c.execute("SELECT registrar_id FROM op_speaker_permissions WHERE speaker_id=?",(s["id"],)).fetchone()
        need(registered and registered[0]==u['id'],"Speaker is outside your collection assignments.",403)
def allowed_sample(c,p,u,sid):
    role(u,*ROLES)
    sample=record(c,"op_samples",sid,p)
    speaker=record(c,"op_speakers",sample["speaker_id"],p)
    ensure_owner(c,u,speaker)
    need(speaker["consent_status"]=="active","Consent withdrawn. The source is unavailable for review or download.",409)
    return sample,speaker
def audio(c,p,u,sid):
    allowed_sample(c,p,u,sid)
    row=c.execute("SELECT data FROM op_audio WHERE sample_id=?",(sid,)).fetchone()
    need(row,"This sample has no recorded audio.",404)
    return Binary(row[0],"audio/wav",f"synthetic-sample-{sid}.wav")

def require_linguistic_qualification(c,p,u,speaker):
    participant=c.execute("SELECT 1 FROM op_participant_collections WHERE speaker_id=?",(speaker["id"],)).fetchone()
    if participant or speaker["language"].strip().casefold()=="ehugbo":
        need(c.execute("""SELECT 1 FROM op_linguistic_qualifications
             WHERE project_id=? AND user_id=? AND language=? AND dialect=?""",
             (p,u["id"],speaker["language"].casefold(),speaker["dialect"].casefold())).fetchone(),
             "This collection requires documented independent language and dialect qualification.",409)


def collect(c,u,p,b,key):
    role(u,*ROLES)
    if key=="linguistic-qualification":
        role(u,"lead","admin")
        rid=integer(b,"verifier_id")
        assigned_user(c,p,rid,("qa","expert"))
        need(rid!=u["id"],"Record qualifications for a different verifier.")
        lang=txt(b,"language",2,80).casefold()
        dialect=txt(b,"dialect",1,120).casefold()
        evidence=txt(b,"evidence",8,1000)
        decision=choice(b,"decision",["recognize","revoke"])
        c.execute("DELETE FROM op_linguistic_qualifications WHERE project_id=? AND user_id=? AND language=? AND dialect=?",(p,rid,lang,dialect))
        if decision=="recognize":
            ins(c,"op_linguistic_qualifications",project_id=p,user_id=rid,language=lang,dialect=dialect,evidence=evidence,recorded_by=u["id"],recorded_at=clock(c))
        event(c,p,u,key,"language verifier",rid,evidence,after={"language":lang,"dialect":dialect,"decision":decision})
        return dict(message="Verifier qualification recorded.",id=rid)
    if key=="speaker":
        alias=txt(b,"alias",2,80)
        lang=txt(b,"language",2,80)
        bucket=int(hashlib.sha256(f"{p}:{alias}".encode()).hexdigest()[:8],16)%10
        split="train" if bucket<8 else "validation" if bucket==8 else "test"
        need(not c.execute("SELECT 1 FROM op_speakers WHERE project_id=? AND lower(alias)=lower(?)",(p,alias)).fetchone(),"Alias already registered.",409)
        rid=ins(c,"op_speakers",project_id=p,alias=alias,language=lang,dialect=txt(b,"dialect"),purpose=txt(b,"purpose"),consent_version=integer(b,"consent_version"),consent_status="active",split=split)
        origin=choice({"origin":b.get("collection_kind","synthetic fixture")},"origin",["synthetic fixture","participant collection"])
        if origin=="participant collection":
            ins(c,"op_participant_collections",speaker_id=rid,registered_at=clock(c))
        if b.get("client_release_consent") in (True,"yes"):
            ins(c,"op_language_export_consents",speaker_id=rid,consent_version=integer(b,"consent_version"),
                purpose=txt(b,"purpose"),recorder_id=u["id"],recorded_at=clock(c))
        opt=b.get("coverage_opt_in") in (True,"yes",1)
        group=choice(b,"coverage_group",["18–34","35–54","55+","undisclosed"]) if opt else None
        ins(c,"op_speaker_permissions",speaker_id=rid,registrar_id=u["id"],coverage_opt_in=int(opt),coverage_group=group,created_at=clock(c))
    elif key=="sample":
        sid=integer(b,"speaker_id")
        s=record(c,"op_speakers",sid,p)
        ensure_owner(c,u,s)
        need(s["consent_status"]=="active","Speaker consent is inactive.",409)
        recording=parse_audio(b["audio_base64"]) if b.get("audio_base64") else None
        parent=b.get("parent_id")
        if parent:
            previous=record(c,"op_samples",int(parent),p)
            need(previous["speaker_id"]==sid and previous["status"] in ("needs revision","disputed"),"Correction must reference a returned sample for the same speaker.")
        rid=ins(c,"op_samples",project_id=p,speaker_id=sid,transcript=txt(b,"transcript"),translation=txt(b,"translation"),intent=txt(b,"intent"),source=txt(b,"source"),status="unverified",created_by=u["id"])
        if recording:put_audio(c,rid,*recording)
        ins(c,"op_language_lineage",sample_id=rid,parent_id=parent or None,required_reviews=integer({"n":b.get("required_reviews",2 if recording else 1)},"n",1,2))
    elif key=="withdraw":
        role(u,"lead","operations","admin","contributor")
        rid=integer(b,"speaker_id")
        s=record(c,"op_speakers",rid,p)
        ensure_owner(c,u,s)
        need(s["consent_status"]=="active","Consent already withdrawn.",409)
        reason=txt(b,"reason",0) or "Consent withdrawn."
        c.execute("UPDATE op_speakers SET consent_status='withdrawn' WHERE id=?",(rid,))
        affected=list(c.execute("SELECT DISTINCT l.release_id FROM op_sample_releases l JOIN op_samples s ON s.id=l.sample_id WHERE s.speaker_id=?",(rid,)))
        for row in affected:
            c.execute("INSERT OR IGNORE INTO op_withdrawals(speaker_id,release_id,reason,created_at) VALUES(?,?,?,?)",(rid,row[0],reason,clock(c)))
            ins(c,"op_actions",project_id=p,title=f"Replace release {row[0]} after consent withdrawal",owner_id=u["id"],status="assigned",due_at=shift(clock(c),days=1),created_at=clock(c))
    else:
        sid=integer(b,"sample_id")
        s,sp=allowed_sample(c,p,u,sid)
        if key=="segment":
            need(s["status"]=="unverified","Segments are frozen once independent review begins.",409)
            media=c.execute("SELECT duration_ms FROM op_audio WHERE sample_id=?",(sid,)).fetchone()
            need(media,"Record or upload audio before annotating segments.",409)
            begin=integer(b,"start_ms",0,media[0])
            end=integer(b,"end_ms",begin+1,media[0])
            ins(c,"op_segments",sample_id=sid,worker_id=u["id"],start_ms=begin,end_ms=end,transcript=txt(b,"transcript"),translation=txt(b,"translation"),created_at=clock(c))
        elif key=="verify-sample":
            role(u,"expert","qa")
            need(s["created_by"]!=u["id"],"Independent verifier required.",403)
            need(s["status"] in ("unverified","in review"),"Sample already closed for independent verification.",409)
            require_linguistic_qualification(c,p,u,sp)
            outcome=choice({"decision":b.get("decision","verify")},"decision",["verify","return"])
            reason=txt(b,"reason")
            if c.execute("SELECT 1 FROM op_audio WHERE sample_id=?",(sid,)).fetchone():
                need(c.execute("SELECT 1 FROM op_segments WHERE sample_id=?",(sid,)).fetchone(),"Annotate a time interval before reviewing the recording.",409)
            ins(c,"op_language_reviews",sample_id=sid,user_id=u["id"],decision=outcome,reason=reason,created_at=clock(c))
            votes=[r[0] for r in c.execute("SELECT decision FROM op_language_reviews WHERE sample_id=?",(sid,))]
            rule=c.execute("SELECT required_reviews FROM op_language_lineage WHERE sample_id=?",(sid,)).fetchone()
            required=rule[0] if rule else 1
            state="disputed" if len(set(votes))>1 else "in review" if len(votes)<required else "verified" if outcome=="verify" else "needs revision"
            c.execute("UPDATE op_samples SET status=?,reviewer_id=? WHERE id=?",(state,u["id"],sid))
        elif key=="adjudicate-sample":
            role(u,"expert")
            require_linguistic_qualification(c,p,u,sp)
            need(s["status"]=="disputed","Only a disputed sample qualifies for adjudication.",409)
            need(s['created_by']!=u["id"] and not c.execute("SELECT 1 FROM op_language_reviews WHERE sample_id=? AND user_id=?",(sid,u['id'])).fetchone(),"Use an independent expert.",403)
            outcome=choice(b,"decision",["verify","return"])
            ins(c,"op_language_decisions",sample_id=sid,expert_id=u['id'],outcome=outcome,evidence=txt(b,"evidence"),created_at=clock(c))
            c.execute("UPDATE op_samples SET status=?,reviewer_id=? WHERE id=?",("verified" if outcome=="verify" else "needs revision",u["id"],sid))
        else:raise ApiError(404,"Unknown language operation.")
        rid=sid
    event(c,p,u,key,"language",rid,str(b.get("reason",key)))
    return dict(message="Language collection updated.",id=rid)

def overview(c,u,p):
    role(u,*ROLES)
    mine=" AND perm.registrar_id=?" if u["role"]=="contributor" else ""
    binds=(p,u['id']) if mine else (p,)
    speakers=[dict(r) for r in c.execute("""SELECT sp.id,sp.alias,sp.language,sp.dialect,sp.purpose,sp.consent_version,sp.consent_status,sp.split,
       (sp.consent_status='active' AND EXISTS(SELECT 1 FROM op_language_export_consents g WHERE g.speaker_id=sp.id
           AND g.consent_version=sp.consent_version AND g.purpose=sp.purpose)) AS client_release_consent,
       EXISTS(SELECT 1 FROM op_participant_collections pc WHERE pc.speaker_id=sp.id) AS participant_collection
       FROM op_speakers sp LEFT JOIN op_speaker_permissions perm ON perm.speaker_id=sp.id WHERE sp.project_id=?"""+mine+" ORDER BY sp.id DESC LIMIT 150",binds)]
    samples=[]
    for r in c.execute("""SELECT s.id,s.speaker_id,sp.alias,sp.language,sp.split,s.transcript,s.translation,s.intent,s.source,s.status,
        a.duration_ms,a.sha256,l.parent_id,l.required_reviews FROM op_samples s JOIN op_speakers sp ON sp.id=s.speaker_id
        LEFT JOIN op_speaker_permissions perm ON perm.speaker_id=sp.id LEFT JOIN op_audio a ON a.sample_id=s.id
        LEFT JOIN op_language_lineage l ON l.sample_id=s.id WHERE sp.project_id=? AND sp.consent_status='active'"""+mine+" ORDER BY s.id DESC LIMIT 100",binds):
        row=dict(r);sid=row['id']
        row["segments"]=[dict(x) for x in c.execute("SELECT start_ms,end_ms,transcript,translation FROM op_segments WHERE sample_id=? ORDER BY start_ms,id",(sid,))]
        if u['role']=="expert" and row['status']=="disputed":row["anonymous_reviews"]=[dict(x) for x in c.execute("SELECT decision,reason FROM op_language_reviews WHERE sample_id=? ORDER BY id",(sid,))]
        if row['duration_ms']:row["audio_url"]=f"/api/audio/{sid}?project_id={p}"
        samples.append(row)
    coverage=[dict(r) for r in c.execute("""SELECT sp.language,sp.split,count(*) speakers FROM op_speakers sp LEFT JOIN op_speaker_permissions perm ON perm.speaker_id=sp.id
        WHERE sp.project_id=? AND sp.consent_status='active'"""+mine+" GROUP BY sp.language,sp.split",binds)]
    if not any(x["language"].casefold()=="ehugbo" for x in coverage):coverage.append({"language":"Ehugbo","split":None,"speakers":0})
    demographic=[dict(r) for r in c.execute("""SELECT perm.coverage_group,count(*) speakers FROM op_speaker_permissions perm JOIN op_speakers sp ON sp.id=perm.speaker_id
        WHERE sp.project_id=? AND sp.consent_status='active' AND perm.coverage_opt_in=1"""+mine+" GROUP BY perm.coverage_group",binds)]
    return dict(speakers=speakers,samples=samples,coverage=coverage,opt_in_demographics=demographic,scope="Up to 150 registered speakers and 100 recent samples. Coverage counts use all eligible speakers.")
