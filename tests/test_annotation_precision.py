import json
import unittest
from atlas.annotation_sources import source_for,validate_annotation


class AnnotationPrecision(unittest.TestCase):
    def test_unicode_offsets_and_quote(self):
        src={"text":"A📈 discrepancy"}
        def run(ref,quote):return validate_annotation(src,"evidence spans",ref,json.dumps({"kind":"evidence spans","quote":quote,"rationale":"A visible source span"}))
        run("1-2","📈")
        with self.assertRaises(ValueError):run("1-3","📈")
        with self.assertRaises(ValueError):run("0-200",src["text"])

    def test_source_boundaries_and_candidate_identity(self):
        for mode,good,bad in [("audio segments","150-430","400-700"),("screen actions","500-900","500-1500")]:
            val=json.dumps({"kind":mode,"rationale":"Observed transition."})
            validate_annotation(source_for(mode),mode,good,val)
            with self.assertRaises(ValueError):validate_annotation(source_for(mode),mode,bad,val)
        src=source_for("pairwise preference")
        ids=[r["id"] for r in src["candidates"]]
        val={"kind":"pairwise preference","rationale":"Cites line quantity","chosen":ids[0],"presentation":ids[::-1]}
        validate_annotation(src,"pairwise preference","",json.dumps(val))
        with self.assertRaises(ValueError):validate_annotation(src,"pairwise preference","",json.dumps({**val,"chosen":"missing"}))
        with self.assertRaises(ValueError):validate_annotation(src,"pairwise preference","",json.dumps({**val,"presentation":[ids[0],ids[0]]}))
