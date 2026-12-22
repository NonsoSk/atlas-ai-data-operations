import pytest
from atlas.briefs import briefs,init_briefs
from atlas.world import connect,init_db,seed
from atlas.op_seed import seed_ops,init_ops
from atlas.op_common import ApiError

def test_brief_change_approval_retains_original_and_tests(tmp_path):
    c=connect(tmp_path/'x.sqlite');init_db(c);seed(c,profile='tiny');init_ops(c);seed_ops(c);init_briefs(c)
    users={k:dict(c.execute('SELECT * FROM users WHERE role=? ORDER BY id LIMIT 1',(k,)).fetchone()) for k in ('lead','client')}
    first=briefs(c,users['lead'],1,'overview',{},'GET');base=first['revisions'][0];edits={**base['content'],'consumer':'Synthetic audit analysts','reason':'New replay consumer','base_revision':base['revision']}
    draft=briefs(c,users['lead'],1,'draft',edits,'POST')['id'];assert len(first['packages'])==len(first['fields'])
    with pytest.raises(ApiError):briefs(c,users['lead'],1,'approve',{'id':draft,'reason':'Owner only'},'POST')
    c.rollback();briefs(c,users['client'],1,'approve',{'id':draft,'reason':'Accept revised consumers'},'POST')
    observed=briefs(c,users['lead'],1,'overview',{},'GET');assert observed['revisions'][0]['content']['consumer']==edits['consumer'];assert observed['revisions'][1]['content']==base['content'];assert observed['revisions'][1]['status']=='superseded'

def test_governance_links_orgs_contracts_and_version_pinned_dimensions(tmp_path):
    from atlas.governance import init_governance
    from atlas.op_common import event
    c=connect(tmp_path/'g.sqlite');init_db(c);seed(c,profile='tiny');init_ops(c);seed_ops(c);init_governance(c);init_governance(c)
    assert c.execute('SELECT count(*) FROM organization_memberships').fetchone()[0]==c.execute('SELECT count(*) FROM users').fetchone()[0]
    assert c.execute('SELECT count(*) FROM contract_statements').fetchone()[0]==c.execute('SELECT count(*) FROM op_briefs').fetchone()[0]
    assert c.execute('SELECT count(*) FROM rubric_anchors').fetchone()[0]==9*c.execute('SELECT count(*) FROM op_versions').fetchone()[0]
    u=dict(c.execute("select id,role from users where role='client' and client_id=1 limit 1").fetchone())
    event(c,1,u,'sign','contract',1,'Synthetic acceptance check')
    assert c.execute('SELECT organization_id FROM event_organizations ORDER BY event_id DESC LIMIT 1').fetchone()[0]==2
    assert not list(c.execute('PRAGMA foreign_key_check'))
