from pathlib import Path
import statistics
import tempfile
import unittest
from atlas.extended_metrics import extended_metrics,EXTRA_REGISTRY
from atlas.world import connect,seed
from atlas.op_seed import init_ops,seed_ops


class ExtendedMetricTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.c=connect(Path(cls.tmp.name)/"world.sqlite")
        seed(cls.c,"demo")
        init_ops(cls.c);seed_ops(cls.c)
        cls.p=1
        cls.worker=cls.c.execute("SELECT id FROM users WHERE role='contributor' ORDER BY id LIMIT 1").fetchone()[0]
        dom=cls.c.execute("SELECT domain_id FROM world_quotas WHERE project_id=1 LIMIT 1").fetchone()[0]
        cls.dom=dom
        for r,k in [(1,1),(2,0),(3,1)]:
            cls.c.execute("""INSERT INTO op_assessments(project_id,worker_id,domain_id,source_json,round,correct,status,created_at,scored_at)
            VALUES (1,?,?,'{}',?,?,'scored','2026-11-02T00:00:00Z','2026-11-29T00:00:00Z')""",(cls.worker,dom,r,k))
        cls.c.execute("INSERT INTO op_qualifications VALUES (1,?,?,'qualified','Independent review completed',?,'2026-11-12T00:00:00Z',1)",(cls.worker,dom,1))
        cls.c.commit()

    @classmethod
    def tearDownClass(cls):
        cls.c.close();cls.tmp.cleanup()

    def test_gold_qualified_and_denominators(self):
        res=extended_metrics(self.c,1)
        m={r["key"]:r for r in res["metrics"]}
        self.assertEqual(set(m),set(EXTRA_REGISTRY))
        self.assertEqual((m["gold_accuracy"]["numerator"],m["gold_accuracy"]["denominator"],m["gold_accuracy"]["value"]),(2,3,66.67))
        self.assertEqual(m["time_to_proficiency"]["value"],10)
        self.assertEqual(m["coverage"]["denominator"],50000)
        self.assertGreater(m["utilization"]["denominator"],0)
        self.assertFalse(any(x["denominator"]==0 and x["value"] is not None for x in m.values()))
        other={r["key"]:r for r in extended_metrics(self.c,2)["metrics"]}
        self.assertEqual(other["gold_accuracy"]["denominator"],0)
        sliced={r["key"]:r for r in extended_metrics(self.c,1,{"version":2})["metrics"]}
        self.assertIsNone(sliced["gold_accuracy"]["value"])
        empty={r["key"]:r for r in extended_metrics(self.c,1,{"domain":999})["metrics"]}
        self.assertFalse(any(x["denominator"] for x in empty.values()))

    def test_independent_query_across_three_slices(self):
        def calc(filters):
            refs=extended_metrics(self.c,1,filters)
            actual={r["key"]:r for r in refs["metrics"]}
            where=["w.project_id=1"];v=[]
            for field,col in (("domain","domain_id"),("cohort","cohort"),("version","guideline_version")):
                if field in filters:where.append("w."+col+"=?");v.append(filters[field])
            predicate=" AND ".join(where)
            attempts=self.c.execute("SELECT w.difficulty,a.active_minutes FROM attempts a,work_items w WHERE a.task_id=w.id AND "+predicate,v).fetchall()
            for r in refs["handling_by_difficulty"]:
                mins=[x[1] for x in attempts if x[0]==r["difficulty"]]
                self.assertEqual(r["completed_attempts"],len(mins))
                self.assertEqual(r["median_minutes"],round(statistics.median(mins),2))
                self.assertEqual(r["p90_minutes"],round(statistics.quantiles(mins,n=10,method="inclusive")[-1],2))
            signatures=self.c.execute("""SELECT lower(trim(w.title)),lower(trim(a.tool)),lower(trim(a.answer)),lower(trim(a.evidence))
                FROM attempts a,work_items w WHERE a.task_id=w.id AND trim(a.evidence)<>'' AND trim(a.answer)<>'' AND """+predicate,v).fetchall()
            self.assertEqual(actual["duplicate_rate"]["numerator"],len(signatures)-len(set(map(tuple,signatures))))
            self.assertEqual(actual["duplicate_rate"]["denominator"],len(signatures))
            count=self.c.execute("SELECT count(*) FROM work_items w WHERE w.status<>'cancelled' AND w.due_at<='2026-12-01T00:00:00Z' AND "+predicate,v).fetchone()[0]
            self.assertEqual(actual["sla_compliance"]["denominator"],count)
        for params in ({},{"domain":self.dom},{"cohort":"Harbor"},{"version":1}):
            with self.subTest(params=params):calc(params)
