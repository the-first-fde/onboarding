import os
import subprocess
import sys
import traceback
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from hr_ops.settings import ConfigError, require_database_url
from hr_ops.persistence import database
from hr_ops.api import create_app


def test_F_021_AC_02_health(monkeypatch):
    monkeypatch.setenv('DEMO_HR_TOKEN', 'synthetic')
    with TestClient(create_app('sqlite://')) as client:
        assert client.get('/health').status_code == 200


@pytest.mark.parametrize('value', [None, ''])
def test_F_021_AC_02_database_required(value):
    with pytest.raises(ConfigError, match='^missing required environment variable: DATABASE_URL$'):
        require_database_url({} if value is None else {'DATABASE_URL': value})


@pytest.mark.parametrize('value', [None, ''])
def test_F_021_AC_02_principal_required(monkeypatch, value):
    for key in ('DEMO_HR_TOKEN', 'DEMO_PRINCIPALS'):
        monkeypatch.delenv(key, raising=False)
        if value is not None:
            monkeypatch.setenv(key, value)
    with pytest.raises(ConfigError, match='^missing required environment variable: DEMO_HR_TOKEN or DEMO_PRINCIPALS$'):
        create_app('sqlite://')


def test_F_021_AC_02_invalid_url_hides_value():
    marker = 'marker-secret-invalid'
    with pytest.raises(ConfigError) as caught:
        database(marker)
    assert str(caught.value) == 'invalid DATABASE_URL'
    assert 'marker-secret-invalid' not in ''.join(traceback.format_exception(caught.value))
    assert caught.value.__cause__ is None


ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize('value', [None, ''])
@pytest.mark.parametrize('target', ['worker', 'alembic'])
def test_F_021_AC_02_missing_database_subprocess(target, value):
    env = os.environ.copy()
    env.pop('DATABASE_URL', None)
    if value is not None:
        env['DATABASE_URL'] = value
    env['PYTHONPATH'] = str(ROOT / 'apps/backend')
    command = [sys.executable, '-m', 'hr_ops.worker'] if target == 'worker' else [
        sys.executable, '-m', 'alembic', '-c', str(ROOT / 'alembic.ini'), 'upgrade', 'head'
    ]
    result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True)
    message = 'missing required environment variable: DATABASE_URL'
    if target == 'worker':
        assert result.returncode == 1
        assert result.stderr == message + '\n'
    else:
        assert result.returncode != 0
        assert message in result.stderr
    assert 'Traceback' not in result.stderr
