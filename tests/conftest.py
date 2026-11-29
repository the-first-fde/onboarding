import os

import pytest


@pytest.fixture(autouse=True)
def synthetic_principal(monkeypatch):
    monkeypatch.setenv('DEMO_HR_TOKEN', os.environ.get('DEMO_HR_TOKEN', 'synthetic-test-token'))
