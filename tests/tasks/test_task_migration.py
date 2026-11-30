import json
import os
import sqlite3
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

def test_F_003_AC_02_migration_roundtrip(tmp_path):
    db=tmp_path/'migration.db'
    env={**os.environ,'DATABASE_URL':f'sqlite:///{db}'}
    def alembic(*args):
        subprocess.run(['uv','run','alembic',*args],cwd=ROOT,env=env,check=True,capture_output=True,text=True)
    alembic('upgrade','0003')
    with sqlite3.connect(db) as c:
        c.execute("INSERT INTO handoff_event (id,tenant_id,payload_hash,payload) VALUES ('e','t','h','{}')")
        c.execute('INSERT INTO onboarding_case (id,tenant_id,candidate_id,employee_id,event_id,tasks) VALUES (?,?,?,?,?,?)',('c','t','candidate','employee','e',json.dumps([{'id':'ON-01','status':'PENDING','due_on':'2026-08-12'}, {'id':'ON-02','status':'NEEDS_REVIEW','due_on':None}])))
        c.execute("INSERT INTO handoff_event (id,tenant_id,payload_hash,payload) VALUES ('e2','t','h','{}')")
        c.execute('INSERT INTO onboarding_case (id,tenant_id,candidate_id,employee_id,event_id,tasks) VALUES (?,?,?,?,?,?)',('empty','t','candidate2','employee2','e2','[]'))
    alembic('upgrade','head')
    with sqlite3.connect(db) as c:
        assert c.execute('SELECT template_id,status,due_on,policy_version FROM task_instance ORDER BY template_id').fetchall() == [('ON-01','PENDING','2026-08-12','g1-provisional'), ('ON-02','NEEDS_REVIEW',None,'g1-provisional')]
        assert c.execute("SELECT count(*) FROM task_instance WHERE case_id='empty'").fetchone() == (0,)
    alembic('check')
    alembic('downgrade','0003')
    with sqlite3.connect(db) as c:
        assert json.loads(c.execute("SELECT tasks FROM onboarding_case WHERE id='c'").fetchone()[0]) == [{'id':'ON-01','status':'PENDING','due_on':'2026-08-12'}, {'id':'ON-02','status':'NEEDS_REVIEW','due_on':None}]
        assert json.loads(c.execute("SELECT tasks FROM onboarding_case WHERE id='empty'").fetchone()[0]) == []
    alembic('upgrade','head')
    with sqlite3.connect(db) as c:
        assert c.execute('SELECT template_id,status,due_on FROM task_instance ORDER BY template_id').fetchall() == [('ON-01','PENDING','2026-08-12'), ('ON-02','NEEDS_REVIEW',None)]
        assert c.execute("SELECT count(*) FROM task_instance WHERE case_id='empty'").fetchone() == (0,)
