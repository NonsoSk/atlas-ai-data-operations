from atlas.research.assistant import ask
import sqlite3

def test_staffing_counterfactual_uses_the_requested_headcount():
    with sqlite3.connect(':memory:') as db:
        db.execute('CREATE TABLE world_meta(key,value)')
        db.execute("INSERT INTO world_meta VALUES('demo_clock','2026-12-01T00:00:00Z')")
        zero=ask(db,1,'What changes if we add 0 reviewers?')['rows']
        assert zero[0]['expected_accepted']==zero[1]['expected_accepted']
        many=ask(db,1,'What changes if we add 24 reviewers?')['rows']
        assert many[1]['reviewers']-many[0]['reviewers']==24
        assert ask(db,1,'What changes if we add more reviewers?')['rows']==[]
