import json
from pathlib import Path
from datetime import date
from fastapi.testclient import TestClient
from sqlalchemy import event, select, func
from hr_ops.api import create_app
from hr_ops.persistence import AuditRecord, TaskInstance


def test_F_003_AC_01_and_AC_02_api(tmp_path, monkeypatch):
    principals = [dict(token=n, subject_id=n, role=r, tenant_id=t) for n,r,t in [('hr','HR','a'),('other','HR','b'),('leader','LEADER','a'),('buddy','BUDDY','a')]]
    monkeypatch.setenv('DEMO_PRINCIPALS', json.dumps(principals))
    payload = json.loads((Path(__file__).resolve().parents[2]/'data/fixtures/hire-confirmed.json').read_text())
    auth = lambda n: {'Authorization': 'Bearer '+n}
    with TestClient(create_app(f'sqlite:///{tmp_path / "api.db"}')) as client:
        case = client.post('/api/hire-confirmations', json=payload, headers=auth('hr')).json()
        assert client.post('/api/hire-confirmations', json=payload, headers=auth('hr')).json() == case
        task = case['tasks'][0]
        url = f"/api/cases/{case['id']}/tasks/{task['task_id']}/transitions"
        def assert_status(expected):
            with client.app.state.factory() as session:
                assert session.get(TaskInstance, task['task_id']).status == expected
        body = {'from_status':'NEEDS_REVIEW', 'to_status':'PENDING'}
        assert client.post(url, json=body, headers=auth('hr')).status_code == 409
        assert_status('NEEDS_REVIEW')
        for name in ('leader','buddy'):
            assert client.post(url, json=body, headers=auth(name)).status_code == 403
            assert_status('NEEDS_REVIEW')
        assert client.post(url, json=body, headers=auth('other')).status_code == 404
        assert_status('NEEDS_REVIEW')
        assert client.post(url, json={**body, 'actor':'hr'}, headers=auth('hr')).status_code == 422
        assert_status('NEEDS_REVIEW')
        with client.app.state.factory.begin() as session:
            item = session.get(TaskInstance, task['task_id']); item.status='PENDING'; item.due_on=date(2026,1,1)
        body = {'from_status':'PENDING','to_status':'IN_PROGRESS'}
        assert client.post(url, json=body, headers=auth('hr')).status_code == 200
        assert client.post(url, json=body, headers=auth('hr')).status_code == 200
        assert client.post(url, json={'from_status':'PENDING','to_status':'BLOCKED'}, headers=auth('hr')).status_code == 409
        assert_status('IN_PROGRESS')
        assert client.post(url, json={'from_status':'IN_PROGRESS','to_status':'EVIDENCE_FOUND'}, headers=auth('hr')).status_code == 409
        assert_status('IN_PROGRESS')
        assert client.post(url, json={'from_status':'IN_PROGRESS','to_status':'COMPLETED'}, headers=auth('hr')).status_code == 409
        assert_status('IN_PROGRESS')
        for frm,to in [('IN_PROGRESS','NEEDS_REVIEW'),('NEEDS_REVIEW','IN_PROGRESS')]:
            assert client.post(url, json={'from_status':frm,'to_status':to}, headers=auth('hr')).status_code == 200
        with client.app.state.factory() as session:
            records = session.scalars(select(AuditRecord).where(AuditRecord.target_id == task['task_id'])).all()
            assert len(records) == 3
            assert all((r.actor,r.actor_role,r.policy_version)==('hr','HR','g1-provisional') for r in records)
        engine=client.app.state.factory.kw['bind']
        def fail(conn,cursor,statement,parameters,context,executemany):
            if statement.startswith('INSERT INTO audit_record'): raise RuntimeError('failure')
        event.listen(engine,'before_cursor_execute',fail)
        try:
            assert client.post(url,json={'from_status':'IN_PROGRESS','to_status':'BLOCKED'},headers=auth('hr')).status_code == 500
        finally: event.remove(engine,'before_cursor_execute',fail)
        with client.app.state.factory() as session:
            assert session.get(TaskInstance,task['task_id']).status == 'IN_PROGRESS'
            assert session.scalar(select(func.count()).select_from(AuditRecord).where(AuditRecord.target_id == task['task_id'])) == 3
