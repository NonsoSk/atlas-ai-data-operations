"""Standalone research commands, including saved replay and an explicit opt-in external planning adapter."""
import argparse
import json
import zipfile
from pathlib import Path
from .benchmark import VERSION,LEGACY_VERSION,case,check
from .common import LABEL
from .language import train_intents,compare_transcripts


def main():
    ap=argparse.ArgumentParser(prog="python -m atlas.research")
    sub=ap.add_subparsers(dest="action",required=True)
    train=sub.add_parser("train-intent")
    train.add_argument("--output",type=Path,default=Path("reports/research"))
    train.add_argument("--models",type=Path,default=Path("data/intent-models"))
    evaluate=sub.add_parser("evaluate-intent")
    evaluate.add_argument("--models",type=Path,default=Path("data/intent-models"))
    compare=sub.add_parser("compare-transcripts")
    compare.add_argument("reference");compare.add_argument("candidate")
    replay=sub.add_parser("replay")
    replay.add_argument("--archive",type=Path,default=Path("reports/research/benchmark-replays.zip"))
    replay.add_argument("--case",type=int,required=True);replay.add_argument("--agent",choices=["careful","shortcut"],default="careful")
    live=sub.add_parser("external-plan")
    live.add_argument("--opt-in",action="store_true");live.add_argument("--max-cents",type=int,required=True);live.add_argument("question")
    args=ap.parse_args()
    if args.action=="external-plan":
        from .provider import configured_provider
        result=configured_provider().plan(args.question,opt_in=args.opt_in,reserved_cents=args.max_cents)
    elif args.action=="compare-transcripts":
        result=compare_transcripts(args.reference,args.candidate)
    elif args.action=="train-intent":
        result=train_intents(args.output,args.models)
    elif args.action=="evaluate-intent":
        from .language import prototypes
        import joblib
        # Model files are local operator-owned artifacts.
        model=joblib.load(args.models/"intent-model.joblib")
        rows=[r for r in prototypes() if r["split"]=="test"]
        predicted=model.predict([r["transcript"] for r in rows])
        result=dict(label=LABEL,test_n=len(rows),correct=sum(int(r["intent"]==v) for r,v in zip(rows,predicted)))
    else:
        prefix=f'cases/{args.case:04}/{args.agent}'
        with zipfile.ZipFile(args.archive) as z:
            spec=json.loads(z.read(f"cases/{args.case:04}/contract.json"))
            version=VERSION if "workflow" in spec else LEGACY_VERSION
            c=case(args.case,version)
            if c!=spec:raise ValueError("Archive contract differs from its versioned case.")
            r=json.loads(z.read(prefix+"/trace.json"))
            out=z.read(prefix+"/"+r["artifact"]) if r["artifact"] else b""
            success,reason=check(c,r["trace"],r["artifact"],out,r["claim"])
        if (success,reason)!=(r["success"],r["failure"]): raise ValueError("Stored replay and scoring contract disagree")
        r.setdefault("suite_version",version)
        r.setdefault("scoring_version","legacy grader version unrecorded")
        result=dict(mode="stored replay",recomputed_success=success,reason=reason,**r)
    print(json.dumps(result,indent=2,default=str,allow_nan=False))


if __name__=="__main__":
    main()
