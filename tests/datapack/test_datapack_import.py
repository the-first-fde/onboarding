import json
from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session

from hr_ops.datapack import (FileEntry, ManifestInvalid, VersionConflict, import_pack,
                             load_manifest, load_source_registry, validate_file)
from hr_ops.persistence import Base, DatapackImport, DatapackRecord

HEAD = '항목ID,단계,기준일,항목,담당,함께,조건,완료 기준,안내 문서,비고,완료,완료일\n'
ROW = 'ON-01,시작,,업무,HR,,,기준,,, ,\n'

@pytest.fixture
def setup_pack(tmp_path, monkeypatch):
    monkeypatch.setenv('DATAPACK_ROOT', str(tmp_path))
    csv = tmp_path / 'a.csv'
    csv.write_text(HEAD + ROW, encoding='utf-8-sig')
    manifest = tmp_path / 'manifest.json'
    manifest.write_text(json.dumps({'pack_id': 'pack', 'pack_version': '1', 'as_of': '2026-01-01', 'files': [{'path': 'a.csv', 'source_ref': 'DP-03', 'kind': 'onboarding_checklist_template', 'version': '1'}]}))
    engine = create_engine('sqlite://')
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield tmp_path, csv, manifest, session


def run(session, manifest):
    return import_pack(session, 'tenant', 'operator', manifest, datetime.now(timezone.utc))


def test_F_002_AC_01_accept_and_F_002_AC_03_duplicate_conflict(setup_pack):
    _, csv, manifest, session = setup_pack
    report = run(session, manifest)[0]
    assert report.status == 'ACCEPTED' and report.accepted_count == 1
    record = session.scalars(select(DatapackRecord)).one()
    assert 'completed' not in record.payload and 'completed_on' not in record.payload
    assert run(session, manifest)[0].duplicate
    csv.write_text(HEAD + ROW.replace('업무', '변경'))
    with pytest.raises(VersionConflict):
        run(session, manifest)
    assert session.scalar(select(func.count()).select_from(DatapackImport)) == 1


def test_F_002_AC_01_row_errors_and_F_002_AC_02_sensitive_privacy(setup_pack):
    _, csv, manifest, session = setup_pack
    csv.write_text(HEAD + ROW.replace('업무', 'SYNTHETIC-MARKER-7f3a test@example.com'))
    report = run(session, manifest)[0]
    assert report.status == 'QUARANTINED'
    assert report.error_counts['SENSITIVE_VALUE'] == 1
    assert 'SYNTHETIC-MARKER-7f3a' not in report.model_dump_json()
    assert session.scalars(select(DatapackRecord)).all() == []


def test_F_002_AC_02_unregistered_before_path(setup_pack):
    root, _, _, _ = setup_pack
    entry = FileEntry(path='../missing', source_ref='DP-99', kind='other', version='1')
    result = validate_file(load_source_registry(), frozenset(), entry, root)
    assert result.status == 'QUARANTINED' and result.content_hash is None
    assert result.errors[0].code == 'SOURCE_UNREGISTERED'


def test_F_002_AC_01_invalid_manifest(setup_pack):
    _, _, manifest, _ = setup_pack
    manifest.write_text('{')
    with pytest.raises(ManifestInvalid):
        load_manifest(manifest)


# F-002-AC-01/02/03: remaining approved-plan boundaries, synthetic inputs only.
import csv as csv_module
import io
import unicodedata
from pathlib import Path
from hr_ops.datapack import RegistryError, main

ROOT = Path(__file__).resolve().parents[2]
MARKER = 'SYNTHETIC-MARKER-7f3a'


def write_csv(path, headers=None, rows=None):
    stream = io.StringIO(newline='')
    writer = csv_module.writer(stream)
    writer.writerow(headers if headers is not None else HEAD.strip().split(','))
    writer.writerows(rows if rows is not None else [next(csv_module.reader([ROW]))])
    path.write_text(stream.getvalue(), encoding='utf-8-sig')


def counts(session):
    return tuple(session.scalar(select(func.count()).select_from(model))
                 for model in (DatapackImport, DatapackRecord))


def test_F_002_AC_01_three_records_bom_nfd(setup_pack):
    _, path, manifest, session = setup_pack
    rows = [next(csv_module.reader([ROW.replace('ON-01', f'ON-{i:02}')])) for i in range(1, 4)]
    write_csv(path, [unicodedata.normalize('NFD', h) for h in HEAD.strip().split(',')], rows)
    report = run(session, manifest)[0]
    assert report.row_count == report.accepted_count == 3
    assert counts(session) == (1, 3)
    for record in session.scalars(select(DatapackRecord)):
        assert set(record.payload) == {'id', 'stage', 'due_rule', 'title', 'owner_role', 'collaborators', 'condition', 'completion_criterion', 'guide_doc', 'notes'}
        assert record.payload['due_rule'] == ''


def test_F_002_AC_01_row_error_counts_and_numbers(setup_pack):
    root, path, _, _ = setup_pack
    rows = [next(csv_module.reader([ROW])) for _ in range(4)]
    rows[0][3] = ''
    rows[1][0] = 'ON-1'
    rows[3][0], rows[3][10] = 'ON-04', 'yes'
    write_csv(path, rows=rows)
    result = validate_file(load_source_registry(), frozenset(), FileEntry(path='a.csv', source_ref='DP-03', kind='onboarding_checklist_template', version='1'), root)
    assert result.status == 'REJECTED' and not result.records
    assert [(e.row, e.code, e.column_key) for e in result.errors] == [
        (2, 'REQUIRED_MISSING', 'title'), (3, 'ID_INVALID', 'id'),
        (4, 'ID_DUPLICATE', 'id'), (5, 'EXECUTION_STATE_PRESENT', 'completed')]


@pytest.mark.parametrize('mode,code,number,column', [
    ('missing', 'HEADER_MISSING', 1, 'completion_criterion'),
    ('unknown', 'HEADER_UNKNOWN', 2, None),
    ('duplicate', 'HEADER_DUPLICATE', 1, None),
])
def test_F_002_AC_01_header_errors(setup_pack, mode, code, number, column):
    _, path, manifest, session = setup_pack
    headers = HEAD.strip().split(',')
    if mode == 'missing':
        headers.remove('완료 기준')
    elif mode == 'unknown':
        headers += [MARKER + '-1', MARKER + '-2']
    else:
        headers += ['항목ID']
    write_csv(path, headers, [[MARKER] * len(headers)])
    report = run(session, manifest)[0]
    assert report.status == 'REJECTED' and report.error_counts == {code: number}
    assert all(e.row is None for e in report.errors)
    if column:
        assert report.errors[0].column_key == column
    assert MARKER not in report.model_dump_json()
    assert counts(session) == (1, 0)


@pytest.mark.parametrize('mode', ['extra', 'empty', 'duplicate', 'bad-id', 'json'])
def test_F_002_AC_01_manifest_boundaries(setup_pack, mode):
    _, _, manifest, session = setup_pack
    data = json.loads(manifest.read_text())
    if mode == 'extra':
        data[MARKER] = MARKER
    elif mode == 'empty':
        data['files'] = []
    elif mode == 'duplicate':
        data['files'] *= 2
    elif mode == 'bad-id':
        data['pack_id'] = MARKER + '/'
    manifest.write_text('{' + MARKER if mode == 'json' else json.dumps(data))
    with pytest.raises(ManifestInvalid) as exc:
        run(session, manifest)
    assert str(exc.value) == 'MANIFEST_INVALID' and counts(session) == (0, 0)


@pytest.mark.parametrize('mode', ['required', 'execution', 'id', 'regex', 'pattern', 'missing', 'type'])
def test_F_002_AC_01_registry_fail_closed(tmp_path, mode):
    data = json.loads((ROOT / 'policies/datapack-sources.json').read_text())
    kind = data['kinds']['onboarding_checklist_template']
    if mode == 'required':
        kind['required'].append('missing')
    elif mode == 'execution':
        kind['execution_state'].append('missing')
    elif mode == 'id':
        kind['id_key'] = 'missing'
    elif mode == 'regex':
        kind['id_pattern'] = '['
    elif mode == 'pattern':
        data['sensitive_value_patterns']['email'] = '['
    elif mode == 'missing':
        del data['limits']
    else:
        data['limits']['max_rows'] = '100'
    policy = tmp_path / 'policy.json'
    policy.write_text(json.dumps(data))
    with pytest.raises(RegistryError):
        load_source_registry(policy)


@pytest.mark.parametrize('header', ['salary', ' SALARY ', '연봉'])
def test_F_002_AC_02_forbidden_headers_privacy(setup_pack, caplog, capsys, header):
    _, path, manifest, session = setup_pack
    write_csv(path, HEAD.strip().split(',') + [header], [next(csv_module.reader([ROW])) + [MARKER]])
    with caplog.at_level('INFO'):
        report = run(session, manifest)[0]
    assert report.status == 'QUARANTINED' and report.error_counts == {'HEADER_FORBIDDEN': 1}
    stored = session.scalars(select(DatapackImport)).one()
    assert MARKER not in repr({c.name: getattr(stored, c.name) for c in stored.__table__.columns})
    assert MARKER not in report.model_dump_json() + caplog.text + repr(capsys.readouterr())
    assert counts(session) == (1, 0)


@pytest.mark.parametrize('sensitive', ['test@example.com', '010-0000-0000', '900101-1000000'])
def test_F_002_AC_02_sensitive_values_privacy(setup_pack, caplog, capsys, sensitive):
    _, path, manifest, session = setup_pack
    path.write_text(HEAD + ROW.replace('업무', MARKER + ' ' + sensitive))
    with caplog.at_level('INFO'):
        report = run(session, manifest)[0]
    assert report.status == 'QUARANTINED'
    assert [(e.row, e.code, e.column_key) for e in report.errors] == [(2, 'SENSITIVE_VALUE', 'title')]
    stored = session.scalars(select(DatapackImport)).one()
    assert MARKER not in repr({c.name: getattr(stored, c.name) for c in stored.__table__.columns})
    assert MARKER not in report.model_dump_json() + caplog.text + repr(capsys.readouterr())
    assert counts(session) == (1, 0)


@pytest.mark.parametrize('source,kind,code', [('DP-99', 'other', 'SOURCE_UNREGISTERED'), ('DP-03', 'other', 'KIND_MISMATCH')])
def test_F_002_AC_02_does_not_open_unregistered(setup_pack, source, kind, code):
    root, _, _, _ = setup_pack
    result = validate_file(load_source_registry(), frozenset(), FileEntry(path='missing.csv', source_ref=source, kind=kind, version='1'), root)
    assert result.status == 'QUARANTINED' and result.content_hash is None
    assert result.errors[0].code == code


@pytest.mark.parametrize('mode', ['parent', 'absolute', 'symlink', 'missing', 'bytes', 'rows', 'encoding', 'csv'])
def test_F_002_AC_02_file_boundaries(setup_pack, mode):
    root, path, _, _ = setup_pack
    policy = json.loads((ROOT / 'policies/datapack-sources.json').read_text())
    entry_path = 'a.csv'
    expected = 'PATH_OUTSIDE_PACK'
    if mode == 'parent':
        entry_path = '../outside.csv'
    elif mode == 'absolute':
        entry_path = str(path)
    elif mode == 'symlink':
        (root / 'link').symlink_to(root.parent / 'outside.csv')
        entry_path = 'link'
    elif mode == 'missing':
        entry_path, expected = 'missing', 'FILE_MISSING'
    elif mode == 'bytes':
        policy['limits']['max_bytes'], expected = 1, 'FILE_TOO_LARGE'
    elif mode == 'rows':
        path.write_text(HEAD + ROW + ROW)
        policy['limits']['max_rows'], expected = 1, 'FILE_TOO_LARGE'
    elif mode == 'encoding':
        path.write_bytes(b'\xff\xfe')
        expected = 'ENCODING_INVALID'
    else:
        path.write_text(HEAD + '"unterminated')
        expected = 'ENCODING_INVALID'
    policy_path = root / 'policy.json'
    policy_path.write_text(json.dumps(policy))
    result = validate_file(load_source_registry(policy_path), frozenset(), FileEntry(path=entry_path, source_ref='DP-03', kind='onboarding_checklist_template', version='1'), root)
    assert result.status == 'REJECTED' and not result.records
    assert result.errors[0].code == expected


def test_F_002_AC_03_retry_and_tenant_isolation(setup_pack):
    _, path, manifest, session = setup_pack
    path.write_text(HEAD + ROW.replace('ON-01', 'ON-1'))
    assert run(session, manifest)[0].status == 'REJECTED'
    assert run(session, manifest)[0].duplicate
    path.write_text(HEAD + ROW)
    assert run(session, manifest)[0].status == 'ACCEPTED'
    assert counts(session) == (2, 1)
    assert not import_pack(session, 'other', 'operator', manifest, datetime.now(timezone.utc))[0].duplicate
    assert counts(session) == (3, 2)


def test_F_002_AC_03_null_hash_attempts(setup_pack):
    _, _, manifest, session = setup_pack
    data = json.loads(manifest.read_text())
    data['files'][0]['source_ref'] = 'DP-99'
    manifest.write_text(json.dumps(data))
    assert not run(session, manifest)[0].duplicate
    assert not run(session, manifest)[0].duplicate
    assert counts(session) == (2, 0)


def test_F_002_AC_03_flush_failure_rolls_back_and_recovers(setup_pack, monkeypatch):
    _, _, manifest, session = setup_pack
    original = session.flush
    def fail_records(*args, **kwargs):
        if any(isinstance(obj, DatapackRecord) for obj in session.new):
            raise RuntimeError('synthetic failure')
        return original(*args, **kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(session, 'flush', fail_records)
        with pytest.raises(RuntimeError):
            run(session, manifest)
    assert counts(session) == (0, 0)
    assert run(session, manifest)[0].status == 'ACCEPTED'


def test_F_002_AC_03_conflict_rolls_back_entire_manifest(setup_pack):
    root, path, manifest, session = setup_pack
    run(session, manifest)
    other = root / 'other.csv'
    other.write_text(HEAD + ROW)
    data = json.loads(manifest.read_text())
    data['files'].insert(0, {**data['files'][0], 'path': 'other.csv', 'version': '2'})
    manifest.write_text(json.dumps(data))
    path.write_text(HEAD + ROW.replace('업무', '변경'))
    with pytest.raises(VersionConflict):
        run(session, manifest)
    assert counts(session) == (1, 1)


@pytest.mark.parametrize('mode,expected', [('accept', 0), ('reject', 2), ('manifest', 1), ('conflict', 1)])
def test_F_002_AC_03_cli(setup_pack, monkeypatch, capsys, mode, expected):
    root, path, manifest, _ = setup_pack
    engine = create_engine(f'sqlite:///{root / "cli.db"}')
    Base.metadata.create_all(engine)
    monkeypatch.setenv('DATABASE_URL', str(engine.url))
    args = [str(manifest), '--tenant', 'tenant', '--actor', 'operator']
    if mode == 'reject':
        path.write_text(HEAD + ROW.replace('ON-01', MARKER))
    elif mode == 'manifest':
        manifest.write_text('{' + MARKER)
    elif mode == 'conflict':
        assert main(args) == 0
        capsys.readouterr()
        path.write_text(HEAD + ROW.replace('업무', '변경'))
    assert main(args) == expected
    captured = capsys.readouterr()
    assert MARKER not in captured.out + captured.err
    if expected != 1:
        assert json.loads(captured.out)[0]['status'] == ('ACCEPTED' if expected == 0 else 'REJECTED')
    else:
        assert captured.err.strip() == ('VERSION_CONFLICT' if mode == 'conflict' else 'MANIFEST_INVALID')


@pytest.mark.parametrize('tenant,actor', [('bad/id', 'operator'), ('tenant', 'bad/id')])
def test_F_002_AC_03_operator_ids(setup_pack, tenant, actor):
    _, _, manifest, session = setup_pack
    with pytest.raises(ManifestInvalid):
        import_pack(session, tenant, actor, manifest, datetime.now(timezone.utc))
    assert counts(session) == (0, 0)


def test_F_002_AC_03_restart_reuses_persisted_import(setup_pack):
    root, _, manifest, _ = setup_pack
    db_url = f'sqlite:///{root / "restart.db"}'
    first_engine = create_engine(db_url)
    Base.metadata.create_all(first_engine)
    with Session(first_engine) as session:
        original_id = run(session, manifest)[0].import_id
    first_engine.dispose()
    second_engine = create_engine(db_url)
    with Session(second_engine) as session:
        report = run(session, manifest)[0]
        assert report.duplicate and report.import_id == original_id
        assert counts(session) == (1, 1)
    second_engine.dispose()


def test_F_002_AC_01_row_error_report_counts(setup_pack):
    _, path, manifest, session = setup_pack
    rows = [next(csv_module.reader([ROW])) for _ in range(4)]
    rows[0][3] = ''
    rows[1][0] = 'ON-1'
    rows[3][0], rows[3][10] = 'ON-04', 'yes'
    write_csv(path, rows=rows)
    report = run(session, manifest)[0]
    assert report.error_counts == {'REQUIRED_MISSING': 1, 'ID_INVALID': 1,
                                   'ID_DUPLICATE': 1, 'EXECUTION_STATE_PRESENT': 1}
    assert report.row_count == 4 and report.accepted_count == 0
    assert counts(session) == (1, 0)


def test_F_002_AC_03_accepted_index_conflict_rolls_back_manifest(setup_pack, monkeypatch):
    root, path, manifest, session = setup_pack
    original = run(session, manifest)[0]
    data = json.loads(manifest.read_text())
    (root / 'other.csv').write_text(HEAD + ROW)
    data['files'].insert(0, {**data['files'][0], 'path': 'other.csv', 'version': '2'})
    manifest.write_text(json.dumps(data))
    path.write_text(HEAD + ROW.replace('업무', '변경'))
    original_scalars = session.scalars
    with monkeypatch.context() as patch:
        # Simulate a stale pre-insert lookup; the real DB must enforce uniqueness.
        patch.setattr(session, 'scalars', lambda query: original_scalars(
            query.where(DatapackImport.id == 'no-visible-import')))
        with pytest.raises(VersionConflict, match='^VERSION_CONFLICT$'):
            run(session, manifest)
    assert counts(session) == (1, 1)
    assert session.scalars(select(DatapackImport.id)).all() == [original.import_id]
    assert session.scalars(select(DatapackRecord.import_id)).all() == [original.import_id]


def test_F_002_AC_03_accepted_index_dialects():
    from sqlalchemy.dialects import postgresql, sqlite
    from sqlalchemy.schema import CreateIndex

    index = next(index for index in DatapackImport.__table__.indexes
                 if index.name == 'uq_datapack_import_accepted')
    for dialect in (sqlite.dialect(), postgresql.dialect()):
        ddl = str(CreateIndex(index).compile(dialect=dialect))
        assert 'CREATE UNIQUE INDEX uq_datapack_import_accepted' in ddl
        assert '(tenant_id, source_ref, version)' in ddl
        assert "WHERE status = 'ACCEPTED'" in ddl


@pytest.mark.parametrize('mode', ['parent', 'absolute', 'symlink', 'prefix'])
@pytest.mark.parametrize('entrypoint', ['loader', 'service', 'cli'])
def test_F_002_AC_02_manifest_location_rejected_before_open(
        setup_pack, monkeypatch, capsys, mode, entrypoint):
    from unittest.mock import patch

    root, csv_path, manifest, session = setup_pack
    allowed = root / 'allowed'
    allowed.mkdir()
    outside = root / ('allowed-sibling' if mode == 'prefix' else 'outside')
    outside.mkdir()
    target = outside / 'manifest.json'
    target.write_bytes(manifest.read_bytes())
    (outside / 'a.csv').write_bytes(csv_path.read_bytes())
    monkeypatch.setenv('DATAPACK_ROOT', str(allowed))
    candidate = target
    if mode == 'parent':
        monkeypatch.chdir(allowed)
        candidate = Path('../outside/manifest.json')
    elif mode == 'symlink':
        candidate = allowed / 'manifest.json'
        candidate.symlink_to(target)
    engine = create_engine(f'sqlite:///{root / "location.db"}')
    Base.metadata.create_all(engine)
    monkeypatch.setenv('DATABASE_URL', str(engine.url))
    try:
        with patch('builtins.open', side_effect=AssertionError('manifest must not be opened')) as builtin_open, \
                patch.object(Path, 'open', side_effect=AssertionError('manifest must not be opened')) as path_open:
            if entrypoint == 'cli':
                assert main([str(candidate), '--tenant', 'tenant']) == 1
                captured = capsys.readouterr()
                assert captured.out == '' and captured.err.strip() == 'MANIFEST_INVALID'
            else:
                with pytest.raises(ManifestInvalid, match='^MANIFEST_INVALID$'):
                    load_manifest(candidate) if entrypoint == 'loader' else run(session, candidate)
            builtin_open.assert_not_called()
            path_open.assert_not_called()
        assert counts(session) == (0, 0)
        with Session(engine) as cli_session:
            assert counts(cli_session) == (0, 0)
    finally:
        engine.dispose()


@pytest.mark.parametrize('mode', ['cwd-relative', 'cwd-absolute', 'resolved-root', 'manifest-symlink'])
def test_F_002_AC_02_manifest_location_allowed(setup_pack, monkeypatch, mode):
    root, _, manifest, session = setup_pack
    candidate = manifest
    if mode.startswith('cwd-'):
        monkeypatch.delenv('DATAPACK_ROOT')
        monkeypatch.chdir(root)
        if mode == 'cwd-relative':
            candidate = Path('manifest.json')
    elif mode == 'resolved-root':
        alias = root / 'root-link'
        alias.symlink_to(root, target_is_directory=True)
        monkeypatch.setenv('DATAPACK_ROOT', str(alias))
    else:
        links = root / 'links'
        links.mkdir()
        candidate = links / 'manifest.json'
        candidate.symlink_to(manifest)
    report = run(session, candidate)[0]
    assert report.status == 'ACCEPTED' and counts(session) == (1, 1)


def test_F_002_AC_02_manifest_location_default_cwd_rejects_outside(setup_pack, monkeypatch):
    root, _, manifest, session = setup_pack
    allowed = root / 'cwd'
    allowed.mkdir()
    monkeypatch.chdir(allowed)
    monkeypatch.delenv('DATAPACK_ROOT')
    with pytest.raises(ManifestInvalid, match='^MANIFEST_INVALID$'):
        run(session, manifest)
    assert counts(session) == (0, 0)
