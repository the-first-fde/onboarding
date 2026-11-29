import json
import os
from pathlib import Path
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from hr_ops.api import create_app

ROOT = Path(__file__).resolve().parents[2]
ERROR = "worker failed: database unavailable or schema not initialized; run alembic upgrade head"


@pytest.fixture
def startup_env(tmp_path):
    env = os.environ.copy()
    env.update(DATABASE_URL=f"sqlite:///{tmp_path / 'x.db'}", PYTHONPATH=str(ROOT / 'apps/backend'), ADAPTER_MODE='mock', DEMO_HR_TOKEN='synthetic-test-only')
    return env


def worker(tmp_path, env):
    return subprocess.run([sys.executable, '-m', 'hr_ops.worker'], cwd=tmp_path, env=env, capture_output=True, text=True)


def migrate(env):
    result = subprocess.run([sys.executable, '-m', 'alembic', '-c', str(ROOT / 'alembic.ini'), 'upgrade', 'head'], cwd=ROOT, env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_F_001_AC_01_health_without_auth(tmp_path, monkeypatch):
    monkeypatch.setenv('ADAPTER_MODE', 'mock')
    with TestClient(create_app(f"sqlite:///{tmp_path / 'health.db'}")) as client:
        response = client.get('/health')
    assert response.status_code == 200
    assert response.json() == {'status': 'ok', 'mode': 'synthetic-mock', 'full_service': False}


def test_F_001_AC_01_real_adapter_rejected_at_startup(tmp_path, monkeypatch):
    monkeypatch.setenv('ADAPTER_MODE', 'real')
    with pytest.raises(RuntimeError):
        with TestClient(create_app(f"sqlite:///{tmp_path / 'real.db'}")):
            pass


def test_F_001_AC_01_missing_schema(tmp_path, startup_env):
    result = worker(tmp_path, startup_env)
    assert result.returncode == 1
    assert result.stderr.strip() == ERROR
    assert 'Traceback' not in result.stderr
    assert str(tmp_path) not in result.stderr


def test_F_001_AC_01_migration_and_restart(tmp_path, startup_env):
    migrate(startup_env)
    for _ in range(2):
        result = worker(tmp_path, startup_env)
        assert result.returncode == 0
        assert result.stdout.strip() == 'worker processed=0'


def test_F_001_AC_01_pending_work(tmp_path, startup_env, monkeypatch):
    migrate(startup_env)
    monkeypatch.setenv('ADAPTER_MODE', 'mock')
    monkeypatch.setenv('DEMO_HR_TOKEN', 'synthetic-test-only')
    payload = json.loads((ROOT / 'data/fixtures/hire-confirmed.json').read_text())
    with TestClient(create_app(startup_env['DATABASE_URL'])) as client:
        response = client.post('/api/hire-confirmations', json=payload, headers={'Authorization': 'Bearer synthetic-test-only'})
        assert response.status_code == 200
    for expected in (1, 0):
        result = worker(tmp_path, startup_env)
        assert result.returncode == 0
        assert result.stdout.strip() == f'worker processed={expected}'
