"""Version-one synthetic source schema for newly authored annotation tasks."""
def source_for(kind):
    common={"file":"purchase-review.txt","text":"The receiving log records 19 cartons. The supplier invoiced 20 cartons. The purchasing policy requires a receipt for each billed carton.",
        "instruction":"Compare the evidence with the billed quantity. Cite the location supporting your decision.","schema_version":1}
    if kind=="pairwise preference":
        return {**common,"candidates":[{"id":"request-receipt","text":"Hold the unmatched carton and ask for its receipt."},
            {"id":"release-all","text":"Approve the full invoice using the supplier quantity."}]}
    if kind=="image regions":
        return {"file":"inspection.png","media":"/api/fixtures/inspection.png","instruction":"Mark the boundary of the inspection panel.","schema_version":1}
    if kind=="audio segments":
        return {"file":"signal.wav","media":"/api/fixtures/signal.wav","duration_ms":600,
                "instruction":"Mark the start and end of the audible synthetic tone.","schema_version":1}
    if kind=="screen actions":
        return {"file":"actions.json","frames":[{"ms":0,"action":"open","state":"Draft"},{"ms":500,"action":"edit","state":"Edited"},{"ms":900,"action":"save","state":"Confirmed"}],
                "instruction":"Identify when the document changes from edited to saved.","schema_version":1}
    if kind=="chart QA":
        return {"file":"weekly-counts.json","observations":[{"cutoff":"prior","count":13},{"cutoff":"current","count":18}],
                "instruction":"Compare the two dated values and cite the observation.","schema_version":1}
    return common


def validate_annotation(source,kind,reference,value):
    """Validate a versioned editor annotation against the source, including the exact selected quote."""
    import json
    try:
        payload=json.loads(value)
    except (TypeError,ValueError):
        return  # Legacy plain-text annotation. Existing coordinate checks remain in review_action.
    if not isinstance(payload,dict) or payload.get("kind")!=kind:
        return
    if not isinstance(payload.get("rationale"),str) or not payload["rationale"].strip():
        raise ValueError("A source-backed rationale is required")
    if kind in ("audio segments","screen actions","evidence spans"):
        try:
            bounds=[int(x) for x in reference.split("-")]
            if len(bounds)!=2 or not 0<=bounds[0]<bounds[1]: raise ValueError
        except (TypeError,ValueError):
            raise ValueError("Provide an increasing integer source interval")
        if kind=="audio segments":
            maximum=source.get("duration_ms",600 if source.get("media")=="/api/fixtures/signal.wav" else 0)
        elif kind=="screen actions":
            maximum=max((f["ms"] for f in source.get("frames",[])),default=0)
        else:
            text=source.get("text")
            if text is None:
                if "passages" in source:text="\n".join(source["passages"])
                elif "policy" in source:text="\n".join([source["policy"],"Receipt: "+source["receipt"],"Approval: "+source["approval"]])
                elif "rows" in source:text=json.dumps(source["rows"],ensure_ascii=False,indent=2)
                else:text="\n".join(str(source[k]) for k in ("instruction","source_reference") if source.get(k))
            maximum=len(text)
            if payload.get("quote")!=text[bounds[0]:bounds[1]]:
                raise ValueError("Selected quote must match the stored source span")
        if bounds[1]>maximum:raise ValueError("Interval falls outside the recorded source")
    if kind=="pairwise preference":
        ids=[item["id"] for item in source.get("candidates",[])]
        if len(ids)<2 or payload.get("chosen") not in ids or sorted(payload.get("presentation",[]))!=sorted(ids):
            raise ValueError("Preference must refer to the actual presented candidates")
    if kind=="text classification" and payload.get("classification") not in ("Supported","Contradicted","Insufficient evidence"):
        raise ValueError("Select a supported claim classification")
    if kind=="scoring rubric" and (type(payload.get("score")) is not int or payload["score"] not in (0,1,2)):
        raise ValueError("Use a supported evidence anchor")
    if kind=="chart QA" and not str(payload.get("answer","")).strip():
        raise ValueError("Record the answer derived from the chart")
