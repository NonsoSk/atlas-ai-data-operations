"""Synthetic English prototypes for testing intent routing without source recordings."""
import json
from pathlib import Path
from .common import LABEL,emit

UTTERANCES={
 "payment_status":["check the invoice balance","is my bill paid","show outstanding invoices","find the payment status","lookup unsettled charges","which bills remain due"],
 "reschedule":["change the meeting time","move this appointment","reschedule the planned call","delay our calendar entry","request a different booking","switch appointment slots"],
 "order_tracking":["track my package","find my shipment","where is the order","show the delivery location","look up my parcel","has the package arrived"],
 "withdraw_consent":["withdraw my recording","remove my consent","revoke permission to share","stop using my sample","opt out of the collection","erase my recording approval"]
}


# Authored separately per partition. No normalized utterance or unprefixed phrase crosses partitions.
HELDOUT_PHRASES = {
    "validation":{
        "payment_status":["confirm the amount outstanding","has the invoice been settled","check which payment remains","tell me my balance owed","read back my current bill","confirm whether charges cleared"],
        "reschedule":["book a later time please","can we shift the meeting","amend my appointment date","plan our call for later","change the booking day","move the visit to Monday"],
        "order_tracking":["what is the shipping update","did the parcel reach the depot","locate a delivery for me","trace this shipment please","show my package journey","find the order in transit"],
        "withdraw_consent":["please cancel my consent","remove the recorded audio","stop sharing my contribution","withdraw the permission I gave","exclude my uploaded clip","please discard the sample"]},
    "test":{
        "payment_status":["how much of this invoice remains","has my payment gone through","what is still payable today","which charges are overdue","did the bill clear yesterday","give me the open balance"],
        "reschedule":["can we rearrange the meeting","book the appointment for Thursday","move our call back a week","change my reservation date","switch to an earlier session","delay the planned consultation"],
        "order_tracking":["tell me the shipment location","has the parcel cleared dispatch","is my order already nearby","follow the delivery van","check the latest courier update","see where my package went"],
        "withdraw_consent":["exclude my voice from research","withdraw approval for that clip","stop processing my contribution","revoke access to my recording","remove the captured utterance","erase the sample I submitted"]}}


def prototypes():
    prefixes=["Please","Could you","I want to","Can we","Help me","I need to"]
    result=[]
    # Each prototype represents an invented speaker. Hold out whole speaker IDs.
    for speaker in range(42):
        split="train" if speaker<30 else ("validation" if speaker<36 else "test")
        for idx,(intent,phrases) in enumerate(UTTERANCES.items()):
            bank=phrases if split=="train" else HELDOUT_PHRASES[split][intent]
            phrase=bank[(speaker+idx)%len(bank)]
            text=f"{prefixes[(speaker//6+idx)%len(prefixes)]} {phrase}"
            result.append(dict(speaker=f"sim-en-{speaker:03}",language="English",intent=intent,
                               transcript=text,split=split,consent="synthetic_fixture",verification="unverified"))
    return result


def compare_transcripts(reference,candidate):
    a,b=reference.casefold().split(),candidate.casefold().split()
    distances=list(range(len(b)+1))
    for i,t in enumerate(a,1):
        nxt=[i]
        for j,w in enumerate(b,1):
            nxt.append(min(nxt[-1]+1,distances[j]+1,distances[j-1]+(w!=t)))
        distances=nxt
    return dict(word_errors=distances[-1],reference_words=len(a),word_error_rate=distances[-1]/len(a) if a else None)


def train_intents(output_dir,model_dir):
    from sklearn.pipeline import make_pipeline
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import classification_report,confusion_matrix
    import joblib
    data=prototypes()
    splits={s:[r for r in data if r["split"]==s] for s in ("train","validation","test")}
    speakers={s:{r["speaker"] for r in v} for s,v in splits.items()}
    assert not (speakers["train"]&speakers["test"] or speakers["train"]&speakers["validation"] or speakers["test"]&speakers["validation"])
    strings={k:{r["transcript"].casefold().strip() for r in v} for k,v in splits.items()}
    overlap={f"{a}_{b}":len(strings[a]&strings[b]) for a,b in (("train","validation"),("train","test"),("validation","test"))}
    if any(overlap.values()):
        raise ValueError("Normalized utterances overlap across intent assessment partitions.")
    def xy(s):
        return [r["transcript"] for r in splits[s]],[r["intent"] for r in splits[s]]
    x,y=xy("train")
    xv,yv=xy("validation")
    candidates=[]
    for strength in (.3,1,3):
        model=make_pipeline(TfidfVectorizer(analyzer="char_wb",ngram_range=(3,5)),LogisticRegression(C=strength,random_state=42))
        model.fit(x,y)
        candidates.append((model.score(xv,yv),strength,model))
    _,c,model=max(candidates,key=lambda entry:(entry[0],-entry[1]))
    xt,yt=xy("test")
    prediction=model.predict(xt)
    target=Path(model_dir)
    target.mkdir(parents=True,exist_ok=True)
    joblib.dump(model,target/"intent-model.joblib")
    out=dict(label=LABEL,language="synthetic English only",speakers={k:len(v) for k,v in speakers.items()},
             samples={k:len(v) for k,v in splits.items()},normalized_transcript_overlap=overlap,regularization=c,classes=list(model.classes_),test_accuracy=model.score(xt,yt),
             report=classification_report(yt,prediction,output_dict=True,zero_division=0),confusion=confusion_matrix(yt,prediction,labels=model.classes_).tolist(),
             errors=[dict(transcript=t,expected=a,predicted=b) for t,a,b in zip(xt,yt,prediction) if a!=b],
             limits="Invented English paraphrases and speaker IDs are partition-disjoint. Shared vocabulary, one authoring process and a small scripted test set limit generalization. No authentic Ehugbo material, speech recognition or native verification.",
             speech_adapter="disabled unless a local transcriber is injected")
    emit(Path(output_dir)/"intent-card.json",out)
    return out


def transcribe(audio,adapter=None):
    if adapter is None:
        raise ValueError("Install and explicitly configure a local speech-recognition adapter")
    if not isinstance(audio,bytes) or len(audio)>2_000_000:
        raise ValueError("Expected a bounded audio fixture")
    return str(adapter(audio))[:10000]
