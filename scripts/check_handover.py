"""Check the owner's local launch path and retain only nonsensitive readiness evidence."""
import argparse
from datetime import datetime, timezone
from http.cookiejar import CookieJar
import json
from pathlib import Path
from urllib.request import build_opener, HTTPCookieProcessor, Request

ROOT = Path(__file__).resolve().parents[1]


def check(port):
    origin = f"http://127.0.0.1:{port}"
    client = build_opener(HTTPCookieProcessor(CookieJar()))
    def request(path, body=None):
        req = Request(origin + path, data=None if body is None else json.dumps(body).encode(),
                      headers={"Content-Type": "application/json"})
        with client.open(req, timeout=10) as res:
            return json.load(res)
    with client.open(origin, timeout=10) as res:
        assert res.status == 200 and 'id="root"' in res.read().decode()
    health = request('/api/health')
    assert health['status'] == 'ready' and health['local_demo']
    contracts=request('/openapi.json')['paths']
    assert all(p in contracts for p in ('/api/dashboard-evidence','/api/dataset-workbench/handoff',
               '/api/modules/review/actions/reserve','/api/modules/review/actions/unreserve'))
    user = request('/api/demo-login', {'role': 'lead'})['user']
    try:
        projects = request('/api/projects')
        research = request('/api/research/overview?project_id=1')
        portfolio = request('/api/portfolio?project_id=1')
        dashboard = request('/api/dashboard?project_id=1')
        drill = request('/api/dashboard-evidence?project_id=1&metric=throughput&cohort=Juniper')
        assert user['role'] == 'lead' and projects and portfolio and dashboard['metrics']
        assert research['models'] and research['benchmarks']
        assert drill['rows']
    finally:
        request('/api/logout', {})
    evidence = {'label':health['label'], 'checked_at':datetime.now(timezone.utc).isoformat(),
                'url':origin+'/', 'passed':True, 'healthy':True, 'role':user['role'],
                'dashboard_metrics':len(dashboard['metrics']), 'economic_cutoff':dashboard['cutoff'],
                'openapi_paths':len(contracts), 'filtered_source_rows_returned':len(drill['rows']),
                'scoped_portfolio_loaded':bool(portfolio), 'benchmark_runs':len(research['benchmarks']),
                'training_runs':len(research['models'])}
    (ROOT/'evidence/local-readiness.json').write_text(json.dumps(evidence, indent=2)+'\n')
    print(f"Ready at {origin}/ with a lead session, scoped portfolio, QA model and benchmark.")


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8765)
    check(parser.parse_args().port)
