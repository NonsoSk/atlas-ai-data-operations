"""Paginate the source population behind each dashboard KPI using its canonical scope."""
from .metrics import decided_tasks, scope
from .op_common import integer, need

FILTER_KEYS = ("client", "domain", "cohort", "language", "version", "risk", "start", "end")
METRICS = {
    "throughput": ("tasks", "Accepted tasks"),
    "first_pass_yield": ("tasks", "Tasks with a substantive review decision"),
    "recognized_revenue": ("finance", "Recognized revenue postings"),
    "backlog_age": ("tasks", "Outstanding tasks, oldest first"),
}


def evidence(conn, project_id, params, permitted):
    key = params.get("metric")
    need(key in METRICS, "Choose a dashboard measure.", 422)
    module, label = METRICS[key]
    need(module in permitted, "Your role can view this measure in aggregate. Source records require access to its workspace.", 403)
    filters = {k: params[k] for k in FILTER_KEYS if params.get(k)}
    page = integer({"page": params.get("page", 1)}, "page", 1, 1000000)
    base, values = scope(filters)
    cte = "WITH scoped AS (" + base + ")"
    args = [project_id, *values]
    fields = "w.id,w.title,w.status,w.cohort,w.domain_id,w.guideline_version,w.created_at"
    if key == "recognized_revenue":
        has_net = conn.execute("SELECT 1 FROM sqlite_master WHERE name='finance_net_ledger'").fetchone()
        ledger = "finance_net_ledger" if has_net else "ledger"
        join = "JOIN" if filters else "LEFT JOIN"
        query = f"""SELECT l.id,l.source_key title,l.amount_cents,l.event_at,w.id task_id,w.cohort,w.domain_id,w.guideline_version
            FROM {ledger} l {join} scoped w ON w.id=l.task_id WHERE l.project_id=? AND l.kind='revenue' AND l.event_at<=(SELECT value FROM world_meta WHERE key='demo_clock')"""
        args.append(project_id)
        order = "event_at DESC,id"
    elif key == "first_pass_yield":
        cte += ", decided AS (" + decided_tasks(conn) + ")"
        query = f"SELECT {fields},d.first_pass FROM decided d JOIN scoped w ON w.id=d.task_id"
        order = "created_at DESC,id"
    else:
        condition = "w.status='accepted'" if key == "throughput" else "w.status IN ('open','submitted','rework','claimed','held','disputed')"
        query = f"SELECT {fields} FROM scoped w WHERE {condition}"
        order = "created_at,id" if key == "backlog_age" else "created_at DESC,id"
    total = conn.execute(cte + " SELECT count(*) FROM (" + query + ")", args).fetchone()[0]
    size = 25
    rows = [dict(r) for r in conn.execute(cte + " SELECT * FROM (" + query + ") ORDER BY " + order + " LIMIT ? OFFSET ?", [*args, size, (page-1)*size])]
    for row in rows:
        row["source_id"] = abs(row["id"])
    return {"metric": key, "label": label, "module": module, "project_id": project_id,
            "filters": filters, "total": total, "page": page, "page_size": size, "rows": rows}
