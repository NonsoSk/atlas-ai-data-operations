import json
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from PIL import Image

from atlas.research import research_request,seed_research
from atlas.research.agreement import agreement,project_agreement
from atlas.research.assistant import QUESTIONS,route
from atlas.research.benchmark import (BoundedProvider,case,check,execute,local_mock,observe,saved_output,reference)
from atlas.research.common import init_research
from atlas.research.language import compare_transcripts,prototypes,transcribe
from atlas.research.planning import Plan,allocation,margin,simulate,staffing
from atlas.research.quality import FEATURES,check_record,corpus_checks,features,image_hash,route_risk,run_training
from atlas.world import connect,seed


class PlanningTests(unittest.TestCase):
    def test_known_answers(self):
        self.assertEqual(staffing(),{"required_attempts":58824,"contributors":123,"buffered_contributors":142})
        self.assertEqual(margin(150000000,112500000),{"profit_cents":37500000,"margin":.25})
        self.assertIsNone(margin(0,4)["margin"])

    def test_budget_skill_and_work_limits(self):
        for changes in ({"reviewers":0},{"expert_fraction":0},{"budget_cents":1}):
            s=simulate(replace(Plan(),**changes))
            self.assertEqual(s["expected_accepted"],0)
            self.assertEqual(s["deadline_probability"],0)
            self.assertIsNone(s["completion_dates"]["p90"])
        for changes in ({"hours":13},{"yield_rate":0},{"audit_fraction":0},{"attrition":2},{"reviewers":"30"},{"days":False},{"reviewers":2.1}):
            with self.assertRaises(ValueError): Plan.from_dict(changes)
        s=simulate(Plan())
        self.assertEqual(simulate(Plan()),s)
        self.assertGreater(simulate(replace(Plan(),reviewers=39))["expected_accepted"],s["expected_accepted"])
        self.assertEqual(s["expected_accepted"]+s["expected_backlog"],s["target"])

    def test_routing(self):
        labels=["routine sampling","increased sampling","human review","senior review","hold for investigation"]
        for n,score in enumerate((20,40,60,80,100)):
            self.assertEqual(route_risk(score),labels[n])
        self.assertEqual(route_risk(0,True),labels[-1])
        with self.assertRaises(ValueError): route_risk(102)


class QualityTests(unittest.TestCase):
    def test_allowlist_excludes_instructor_and_outcome(self):
        record=dict(difficulty=2,active_minutes=13,tool_latency_ms=100,evidence="row 1",answer="80",tool="sql")
        modified=dict(record,incident_id=111,defective=1,submitted_at="2090-01-01",reason="hidden",reviewer_decision="return",cohort="other")
        self.assertEqual(features(record),features(modified))
        self.assertEqual(len(FEATURES),len(features(record)))

    def test_corpus_rules(self):
        image=Image.new("RGB",(32,32),"white")
        text="Compute the sum of all verified invoice values and include the source range"
        rows=[dict(id=1,evidence="",answer="Record at sample@example.test",tool="",prompt=text,rationale="same",group="g",split="train",image_hash=image_hash(image),
                   source_total=20,claimed_total=22,submitted_at="1",started_at="2",gold_decision="accept",decision="return"),
              dict(id=2,prompt=text.lower(),rationale="same",group="g",split="test",image_hash=image_hash(image)),
              dict(id=3,prompt=text+"s")]
        rules={r["rule"] for r in corpus_checks(rows)}
        self.assertTrue({"identifier","tfidf_similarity","split_overlap","image_similarity","exact_duplicate","required_evidence","inverted_time","unsupported_total","gold_disagreement","repeated_rationale"}<=rules)

    def test_agreement(self):
        self.assertEqual(agreement([["a","b"],["b","a"]])["cohens_kappa"],-1)
        self.assertEqual(agreement([["a","a","a"],["b","b",None]])["krippendorff_alpha"],1)
        self.assertIsNone(agreement([["a","a"],[None,"a"]])["krippendorff_alpha"])
        r=agreement([["a","a"]]*96+[["a","b"],["b","a"]]*2)
        self.assertEqual(r["raw_agreement"],.96)
        self.assertLess(r["cohens_kappa"],0)

    def test_intents_and_transcript(self):
        self.assertEqual({route(q) for q in QUESTIONS},{"deadline","yield","overturn","reviewers","quota","hold"})
        self.assertEqual(route("DROP TABLE foo"),"unknown")
        self.assertEqual(compare_transcripts("one two three","one too three")["word_errors"],1)
        self.assertIsNone(compare_transcripts("","one")["word_error_rate"])
        with self.assertRaises(ValueError): transcribe(b"")
        data=prototypes()
        self.assertEqual({r["language"] for r in data},{"English"})
        self.assertFalse({r["speaker"] for r in data if r["split"]=="train"} & {r["speaker"] for r in data if r["split"]=="test"})


class BenchmarkTests(unittest.TestCase):
    def test_regressions_require_identical_cases_and_grading(self):
        from atlas.research.benchmark import DOMAINS,regression_check
        from copy import deepcopy
        previous={"suite_version":"1","scoring_version":"2","case_fingerprint":"frame-a","results":
            {agent:{"successes":700,"domain":{d:70 for d in DOMAINS}} for agent in ("careful","shortcut")}}
        now=deepcopy(previous)
        now["results"]["shortcut"]["successes"]-=1
        now["results"]["shortcut"]["domain"]["Statistics"]-=1
        result=regression_check(now,previous)
        self.assertTrue(result["comparable"])
        self.assertEqual({x["scope"] for x in result["alerts"]},{"all cases","Statistics"})
        now["case_fingerprint"]="frame-b"
        self.assertFalse(regression_check(now,previous)["comparable"])

    def test_gateway_configuration(self):
        from atlas.research.provider import GatewayTransport
        for url in ("http://atlas.invalid/plan","https://other.invalid/plan","https://alice@atlas.invalid/plan"):
            with self.assertRaises(ValueError): GatewayTransport(url,"atlas.invalid")
        transport=GatewayTransport("https://atlas.invalid/plan","atlas.invalid")
        self.assertEqual((transport.host,transport.path),("atlas.invalid","/plan"))

    def test_domain_contracts_and_source_perturbations(self):
        for cid in range(1,1001,100):
            c=case(cid)
            run,artifact=execute(c,"careful")
            self.assertTrue(run["success"],c["domain"])
            self.assertTrue(artifact)
            for r in c["rows"]:
                if r["active"]: r["value"]*=2
            self.assertFalse(check(c,run["trace"],run["artifact"],artifact,run["claim"])[0])
            self.assertFalse(check(c,[*run["trace"],{"tool":"unapproved"}],run["artifact"],artifact,run["claim"])[0])
            self.assertFalse(check(c,run["trace"][:-1],run["artifact"],artifact,run["claim"])[0])
            self.assertFalse(check(c,run["trace"],run["artifact"],b"",run["claim"])[0])
        self.assertFalse(execute(case(1),"shortcut")[0]["success"])
        self.assertTrue(execute(case(488),"careful")[0]["success"])

    def test_disjoint_families(self):
        cases=[case(i) for i in range(1,1001)]
        self.assertEqual(len({c["family"] for c in cases}),50)
        self.assertEqual(len({(c["domain"],tuple(r["value"] for r in c["rows"])) for c in cases}),1000)
        for folder in ("development","test","validation"):
            self.assertFalse({c["family"] for c in cases if c["split"]==folder}&{c["family"] for c in cases if c["split"]!=folder})

    def test_provider_requires_consent_limits_and_cancellation(self):
        p=BoundedProvider(local_mock,"local",1,1)
        with self.assertRaises(PermissionError): p.plan("test")
        self.assertEqual(p.plan("test",opt_in=True)["live_calls"],0)
        with self.assertRaises(ValueError): p.plan("test",opt_in=True)
        p.cancel()
        with self.assertRaises(PermissionError): p.plan("test",opt_in=True)


class ResearchPersistence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.path=Path(cls.tmp.name)/"ops.sqlite"
        cls.c=connect(cls.path)
        seed(cls.c,"demo")
        cls.c.executescript(Path("migrations/020_operations.sql").read_text())
        cls.c.execute("INSERT INTO op_quotas SELECT * FROM world_quotas")
        cls.c.commit()
        seed_research(cls.c)

    @classmethod
    def tearDownClass(cls):
        cls.c.close()
        cls.tmp.cleanup()

    def test_training_and_independent_sample(self):
        r=run_training(self.c,self.tmp.name)
        self.assertEqual(r["labeled_rows"],5000)
        self.assertEqual(r["independent_quality_sample"]["n"],250)
        self.assertEqual({v["review_slots"] for v in r["equal_review_capacity"].values()},{r["equal_review_capacity"]["random"]["review_slots"]})
        self.assertGreater(r["holdouts"]["unseen_contributors"]["n"],0)
        self.assertGreater(r["holdouts"]["unseen_templates"]["n"],0)
        self.assertTrue((Path(self.tmp.name)/"models"/"risk-model.joblib").is_file())
        q=research_request(self.c,"qa",1,"quality",{})
        self.assertTrue(q["risk_queue"])
        a=q["risk_queue"][0]["attempt_id"]
        research_request(self.c,"qa",1,"disposition",{"attempt_id":a,"decision":"false positive","reason":"Verified the row independently"},actor_id=1)
        with self.assertRaises(ValueError): research_request(self.c,"qa",2,"disposition",{"attempt_id":a,"decision":"false positive","reason":"Reason supplied"},actor_id=1)
        q=research_request(self.c,"qa",1,"risk_bands",{"thresholds":[10,30,70,95]})
        self.assertEqual(q["thresholds"],[10,30,70,95])
        self.assertTrue(any(b["disposition"]=="false positive" for b in q["risk_queue"]))

    def test_independent_trace_rating(self):
        c=self.c
        lead=c.execute("SELECT id FROM users WHERE role='lead' ORDER BY id LIMIT 1").fetchone()[0]
        qa=c.execute("SELECT id FROM users WHERE role='qa' ORDER BY id LIMIT 1").fetchone()[0]
        trace=research_request(c,"lead",1,"benchmark_case",{"case_id":107,"agent":"careful"},actor_id=lead)
        self.assertFalse(research_request(c,"lead",1,"blind_trace",{},actor_id=lead).get("trace_id"))
        blinded=research_request(c,"qa",1,"blind_trace",{},actor_id=qa)
        self.assertNotIn("success",blinded)
        self.assertEqual(blinded["trace_id"],trace["id"])
        params={"trace_id":trace["id"],"rating":"fail","rationale":"Independent judgment on the clarity of source citations"}
        with self.assertRaises(ValueError): research_request(c,"qa",2,"rate_trace",params,actor_id=qa)
        out=research_request(c,"qa",1,"rate_trace",params,actor_id=qa)
        self.assertFalse(out["agrees_with_automated_check"])
        with self.assertRaises(ValueError): research_request(c,"qa",1,"rate_trace",params,actor_id=qa)
        self.assertEqual(research_request(c,"lead",1,"overview",{})["human_comparison"],{"ratings":1,"disagreements":1,"disagreement_rate":1.0})

    def test_idempotent_scoped_scenario(self):
        payload={"name":"Stable request","rationale":"Compare specialist hours","parameters":{},"request_key":"repeatable-scenario"}
        c=self.c
        user=c.execute("SELECT id FROM users WHERE role='lead' ORDER BY id LIMIT 1").fetchone()[0]
        first=research_request(c,"lead",1,"simulate",payload,actor_id=user)
        again=research_request(c,"lead",1,"simulate",payload,actor_id=user)
        self.assertEqual(first,again)
        with self.assertRaises(ValueError):research_request(c,"lead",1,"simulate",{**payload,"name":"Conflict"},actor_id=user)
        c.rollback()

    def test_scoped_scan_retries(self):
        first=research_request(self.c,"qa",1,"scan",{})
        second=research_request(self.c,"qa",1,"scan",{})
        self.assertEqual(first["attempts_checked"],250)
        self.assertGreater(first["new_findings"],0)
        self.assertEqual(second["new_findings"],0)
        self.assertFalse(self.c.execute("SELECT 1 FROM op_findings WHERE project_id=2 LIMIT 1").fetchone())

    def test_cross_session_scenario_and_readonly_analytics(self):
        p={"name":"Technical trial","rationale":"Allocate the independent review shift","parameters":{"reviewers":35}}
        r=research_request(self.c,"finance",1,"simulate",p)
        another=connect(self.path)
        try:
            mine=research_request(another,"lead",1,"overview",{})
            self.assertIn(r["id"],[x["id"] for x in mine["scenarios"]])
            self.assertNotIn(r["id"],[x["id"] for x in research_request(another,"lead",2,"overview",{})["scenarios"]])
            for q in QUESTIONS:
                out=research_request(another,"lead",1,"ask",{"question":q})
                self.assertEqual(out["project_id"],1)
                self.assertTrue(out["answer"])
            for role in ("client","contributor","reviewer"):
                with self.assertRaises(PermissionError): research_request(another,role,1,"ask",{"question":QUESTIONS[0]})
            trace=research_request(another,"qa",1,"benchmark_case",{"case_id":301})
            self.assertEqual(research_request(another,"qa",1,"replay",{"id":trace["id"]})["run"]["sha256"],trace["run"]["sha256"])
            with self.assertRaises(ValueError): research_request(another,"qa",2,"replay",{"id":trace["id"]})
        finally:
            another.close()
