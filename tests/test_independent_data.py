from contextlib import closing
import json
from pathlib import Path
import sqlite3
import pytest
from atlas.world import connect,seed,truth_path
from atlas.world_validation import inspect_world,export_sample
from atlas.op_seed import init_ops,seed_ops
from atlas.releases import freeze,release_gates
from atlas.op_common import clock


def test_revised_schedule_payment_and_sampling_are_resumable(tmp_path):
    complete=connect(tmp_path/'full.sqlite')
    args=dict(profile='tiny',seed=91,volume=1500,generator_version=5)
    straight=seed(complete,**args,chunk_size=50)
    result=inspect_world(complete,baseline=True)
    assert result['passed'],result['violations']
    mixed=complete.execute("""SELECT count(*) FROM (SELECT a.id%10,count(*) n,sum(EXISTS(SELECT 1 FROM reviews r WHERE r.attempt_id=a.id)) k
       FROM attempts a GROUP BY 1 HAVING k>0 AND k<n)""").fetchone()[0]
    assert mixed==10
    assert set(r[0] for r in complete.execute('SELECT DISTINCT u.role FROM payments p JOIN users u ON u.id=p.user_id'))=={'contributor','reviewer'}
    assert not complete.execute("""SELECT l.id FROM ledger l WHERE kind='cost' AND event_at<'2026-09-01'
       AND NOT EXISTS(SELECT 1 FROM world_settlements s WHERE s.ledger_id=l.id) LIMIT 1""").fetchone()
    partial=connect(tmp_path/'retry.sqlite')
    marks=[]
    with pytest.raises(InterruptedError):seed(partial,**args,chunk_size=30,cancel=lambda:bool(marks),progress=lambda n,t:marks.append(n))
    partial.close()
    with closing(connect(tmp_path/'retry.sqlite')) as resumed:
        assert seed(resumed,**args,chunk_size=90)['content_sha256']==straight['content_sha256']
    payload=export_sample(complete,tmp_path/'records',10)
    assert payload['source']['baseline_content_sha256']==straight['content_sha256'] and payload['source']['generator_version']==5
    complete.close()


def test_exact_contract_pricing_rounds_once_at_the_final_cent():
    from atlas.chronological_world import exact_charge
    # 978.5 cents rounds down; 943.5 cents rounds up.
    assert exact_charge(1957,1800)==978
    assert exact_charge(1887,1800)==944
    assert exact_charge(1750,1260,overtime=True)==735
    assert exact_charge(941,120,'per_task',True)==1129


def test_generation_receipts_never_replace_an_earlier_run(tmp_path):
    from scripts.generate_world import write_receipt
    baseline={'preexisting_namespace':False,'elapsed_seconds':33}
    first=write_receipt(tmp_path,'sample',42,baseline)
    paths=[write_receipt(tmp_path,'sample',42,{'preexisting_namespace':old,'elapsed_seconds':1})
           for old in (True,False,True)]
    assert len(set([first,*paths]))==4
    assert json.loads(first.read_text())==baseline


def test_client_return_gate_rejects_exact_prior_attempt_only(tmp_path):
    with closing(connect(tmp_path/'demo.sqlite')) as c:
        seed(c,'demo');init_ops(c);seed_ops(c)
        lead=dict(c.execute("SELECT * FROM users WHERE role='lead' ORDER BY id LIMIT 1").fetchone())
        choice=c.execute("""SELECT w.id,a.id aid FROM work_items w JOIN attempts a ON a.task_id=w.id WHERE w.project_id=1 AND a.status='accepted' AND w.status='accepted'
           AND w.cohort!='Juniper' AND trim(a.evidence)!='' AND NOT EXISTS(SELECT 1 FROM world_deliveries d WHERE d.task_id=w.id)
           AND NOT EXISTS(SELECT 1 FROM op_items i WHERE i.task_id=w.id) ORDER BY w.id LIMIT 1""").fetchone()
        task,attempt=choice
        c.execute("INSERT INTO world_deliveries VALUES(?,?,?,'returned',?)",(task,attempt,clock(c),clock(c)))
        rid=freeze(c,lead,1,dict(task_ids=[task],name='Returned pilot',scope='pilot',reason='Check prior return.'))['id']
        def prior_gate(release):
            return next(x for x in release_gates(c,1,release)['checks'] if x['criterion']=='Corrected client returns')
        assert prior_gate(rid)['affected_ids']==[task]
        a=c.execute('SELECT * FROM attempts WHERE id=?',(attempt,)).fetchone()
        new=c.execute("""INSERT INTO attempts(task_id,contributor_id,attempt_no,status,submitted_at,evidence,answer,tool)
           VALUES(?,?,?,'accepted',?,?,?,?)""",(task,a['contributor_id'],a['attempt_no']+1,clock(c),a['evidence'],a['answer']+' corrected',a['tool'])).lastrowid
        reviewer=c.execute("SELECT id FROM users WHERE role='reviewer' ORDER BY id LIMIT 1").fetchone()[0]
        c.execute("INSERT INTO reviews(attempt_id,reviewer_id,decision,rationale,evidence,created_at) VALUES(?,?,'accept','Reviewed corrected record',?,?)",(new,reviewer,a['evidence'],clock(c)))
        updated=freeze(c,lead,1,dict(task_ids=[task],parent_id=rid,name='Returned pilot',scope='pilot',reason='Corrected attempt.'))['id']
        assert prior_gate(updated)['passed']
        frozen=json.loads(c.execute('SELECT record_json FROM op_items WHERE release_id=?',(updated,)).fetchone()[0])
        assert frozen['source_path']==f'sources/task-{task}.json' and 'file' in json.loads(frozen['source_payload_json'])
        # Build an older-format item directly, as found in a saved v2/v3 frozen release.
        older=c.execute("SELECT a.task_id,a.id,w.domain_id FROM attempts a JOIN work_items w ON w.id=a.task_id WHERE a.task_id!=? AND w.project_id=1 ORDER BY a.id LIMIT 1",(task,)).fetchone()
        c.execute("INSERT INTO op_items(release_id,task_id,attempt_id,domain_id,split,split_group,record_json,selected) VALUES(?,?,?,?,'train','legacy','{}',0)",(updated,*older))
        source_gate=next(g for g in release_gates(c,1,updated)['checks'] if g['criterion']=='Frozen task source inputs')
        assert source_gate['affected_ids']==[older[0]]
