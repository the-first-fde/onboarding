import os
import sqlite3
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_F_002_AC_03_migration_roundtrip(tmp_path):
    db = tmp_path / 'migration.db'
    env = {**os.environ, 'DATABASE_URL': f'sqlite:///{db}'}
    def alembic(*args):
        subprocess.run(['uv', 'run', 'alembic', *args], cwd=ROOT, env=env,
                       check=True, capture_output=True, text=True)
    def tables():
        with sqlite3.connect(db) as connection:
            return {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    alembic('upgrade', '0004')
    assert 'datapack_import' not in tables()
    alembic('upgrade', 'head')
    assert {'datapack_import', 'datapack_record'} <= tables()
    alembic('check')
    alembic('downgrade', '0004')
    assert not {'datapack_import', 'datapack_record'} & tables()
    alembic('upgrade', 'head')
    alembic('check')
    assert {'datapack_import', 'datapack_record'} <= tables()


def test_F_002_AC_03_migration_accepted_index(tmp_path):
    db = tmp_path / 'accepted-index.db'
    env = {**os.environ, 'DATABASE_URL': f'sqlite:///{db}'}
    def alembic(*args):
        subprocess.run(['uv', 'run', 'alembic', *args], cwd=ROOT, env=env,
                       check=True, capture_output=True, text=True)
    def assert_index():
        with sqlite3.connect(db) as connection:
            indexes = connection.execute("PRAGMA index_list('datapack_import')").fetchall()
            index = next((row for row in indexes if row[1] == 'uq_datapack_import_accepted'), None)
            assert index is not None
            assert index[2] == 1 and index[4] == 1  # unique and partial
            columns = connection.execute("PRAGMA index_info('uq_datapack_import_accepted')").fetchall()
            assert [row[2] for row in columns] == ['tenant_id', 'source_ref', 'version']
            ddl = connection.execute("SELECT sql FROM sqlite_master WHERE name='uq_datapack_import_accepted'").fetchone()[0]
            assert "WHERE status = 'ACCEPTED'" in ddl
    alembic('upgrade', '0004')
    alembic('upgrade', 'head')
    assert_index()
    alembic('check')
    alembic('downgrade', '0004')
    with sqlite3.connect(db) as connection:
        assert connection.execute("SELECT name FROM sqlite_master WHERE name='uq_datapack_import_accepted'").fetchall() == []
    alembic('upgrade', 'head')
    assert_index()
    alembic('check')
