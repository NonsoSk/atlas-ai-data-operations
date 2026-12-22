"""A source drill must reproduce its KPI's grain and honor project/workspace access."""
import pytest
from atlas.metrics import dashboard
from atlas.dashboard_evidence import evidence
from atlas.op_common import ApiError
from atlas.op_seed import init_ops, seed_ops
from atlas.world import connect, init_db, seed


def test_filtered_evidence_reproduces_metrics_and_source_scope(tmp_path):
    conn = connect(tmp_path / "scope.sqlite")
    init_db(conn)
    seed(conn, "demo")
    init_ops(conn)
    seed_ops(conn)
    try:
        scope = {"cohort": "Juniper", "domain": "6", "version": "1", "language": "en"}
        metrics = {m["key"]: m for m in dashboard(conn, 1, scope)["metrics"]}
        def read(key, page=1):
            return evidence(conn, 1, {**scope, "metric":key, "page":page}, {"tasks","finance"})
        tasks = read("throughput")
        assert tasks["total"] == metrics["throughput"]["numerator"] > 0
        assert tasks["rows"] and all(r["domain_id"] == 6 and r["cohort"] == "Juniper" and r["guideline_version"] == 1 for r in tasks["rows"])
        independent = set(r[0] for r in conn.execute("""SELECT w.id FROM work_items w JOIN users u ON u.id=w.owner_id
            WHERE w.project_id=1 AND w.status='accepted' AND w.domain_id=6 AND w.cohort='Juniper'
            AND w.guideline_version=1 AND u.language='en'"""))
        assert independent == {r["source_id"] for r in tasks["rows"]}
        yields = read("first_pass_yield")
        assert yields["total"] == metrics["first_pass_yield"]["denominator"]
        assert sum(r["first_pass"] for r in yields["rows"]) == metrics["first_pass_yield"]["numerator"]
        revenue = read("recognized_revenue")
        assert sum(r["amount_cents"] for r in revenue["rows"]) == metrics["recognized_revenue"]["numerator"]
        backlog = read("backlog_age")
        assert [r["created_at"] for r in backlog["rows"]] == sorted(r["created_at"] for r in backlog["rows"])
        assert not read("throughput", 10)["rows"]
        with pytest.raises(ApiError) as denied:
            evidence(conn, 1, {**scope,"metric":"throughput"}, {"dashboard"})
        assert denied.value.status == 403
        other = evidence(conn, 2, {"metric":"throughput"}, {"tasks"})
        assert all(conn.execute("SELECT project_id FROM work_items WHERE id=?", (r["source_id"],)).fetchone()[0] == 2 for r in other["rows"])
        a=evidence(conn,1,{"metric":"throughput"}, {"tasks"})
        b=evidence(conn,1,{"metric":"throughput","page":2},{"tasks"})
        assert len(a["rows"]) == 25 and set(r["id"] for r in a["rows"]).isdisjoint(r["id"] for r in b["rows"])
    finally:
        conn.close()
