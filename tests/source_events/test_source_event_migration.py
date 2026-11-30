from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect


def test_F_023_AC_03_migration_roundtrip(tmp_path, monkeypatch):
    url = f'sqlite:///{tmp_path / "migration.db"}'
    monkeypatch.setenv('DATABASE_URL', url)
    config = Config('alembic.ini')
    engine = create_engine(url)
    tables = {'source_identity', 'canonical_event', 'source_event', 'source_event_alias'}
    command.upgrade(config, 'head')
    assert tables <= set(inspect(engine).get_table_names())
    assert inspect(engine).get_unique_constraints('source_identity')[0]['name'] == 'uq_source_identity_key'
    command.check(config)
    command.downgrade(config, '0005')
    assert not tables.intersection(inspect(engine).get_table_names())
    command.upgrade(config, 'head')
    command.check(config)
    engine.dispose()
