"""Effective-dated membership, contract and rubric relations linked to operational IDs."""
from .runtime import ROOT

def init_governance(c):
    c.executescript((ROOT/'migrations/060_governance.sql').read_text())
    c.execute("INSERT OR IGNORE INTO organizations(id,name,kind) VALUES(1,'Atlas Operations Studio','operator')")
    c.execute("INSERT OR IGNORE INTO organizations(id,name,kind,client_id) SELECT id+1,name,'client',id FROM clients")
    c.execute("""INSERT OR IGNORE INTO organization_memberships(user_id,organization_id,role,valid_from,valid_until)
        SELECT u.id,coalesce(u.client_id+1,1),u.role,coalesce(w.start_at,(SELECT min(day) FROM world_calendar)),w.end_at FROM users u LEFT JOIN world_workers w ON w.user_id=u.id""")
    c.execute("INSERT OR IGNORE INTO teams(organization_id,name) SELECT DISTINCT m.organization_id,u.cohort FROM users u JOIN organization_memberships m ON m.user_id=u.id")
    c.execute("""INSERT OR IGNORE INTO team_memberships(team_id,membership_id,valid_from,valid_until)
        SELECT t.id,m.id,m.valid_from,m.valid_until FROM organization_memberships m JOIN users u ON u.id=m.user_id JOIN teams t ON t.organization_id=m.organization_id AND t.name=u.cohort""")
    c.execute("""INSERT OR IGNORE INTO contracts(project_id,client_org_id,operator_org_id,budget_cents,start_at,due_at)
        SELECT id,client_id+1,1,contract_cents,start_at,due_at FROM projects""")
    c.execute("INSERT OR IGNORE INTO contract_statements SELECT b.id,c.id FROM op_briefs b JOIN contracts c ON c.project_id=b.project_id")
    for dimension,weight in [('Source evidence',40),('Task correctness',40),('Instruction adherence',20)]:
        c.execute('INSERT OR IGNORE INTO rubric_dimensions(project_id,revision,dimension,weight) SELECT project_id,revision,?,? FROM op_versions',(dimension,weight))
    c.execute("""INSERT OR IGNORE INTO event_organizations(event_id,organization_id) SELECT e.id,coalesce(u.client_id+1,1) FROM op_events e JOIN users u ON u.id=e.actor_id""")
    c.commit()
