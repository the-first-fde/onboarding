"""Deterministic, file-atomic import of registered synthetic-safe datapacks."""
import argparse
from collections import Counter
import csv
from datetime import date, datetime
from enum import StrEnum
import hashlib
import io
import json
import logging
import os
from pathlib import Path
import re
import sys
import unicodedata
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .persistence import DatapackImport, DatapackRecord, database
from .settings import ConfigError

ROOT = Path(__file__).resolve().parents[3]
SOURCES_PATH = ROOT / 'policies/datapack-sources.json'
CLASSIFICATION_PATH = ROOT / 'policies/data-classification.json'
IDENTIFIER = r'^[A-Za-z0-9-]{1,80}$'
VERSION = r'^[A-Za-z0-9.-]{1,40}$'
logger = logging.getLogger(__name__)


class ManifestInvalid(Exception):
    def __init__(self):
        super().__init__('MANIFEST_INVALID')


class RegistryError(Exception):
    def __init__(self):
        super().__init__('REGISTRY_INVALID')


class VersionConflict(Exception):
    def __init__(self):
        super().__init__('VERSION_CONFLICT')


class FrozenModel(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)


class FileEntry(FrozenModel):
    path: str
    source_ref: str = Field(pattern=IDENTIFIER)
    kind: str
    version: str = Field(pattern=VERSION)


class Manifest(FrozenModel):
    pack_id: str = Field(pattern=IDENTIFIER)
    pack_version: str = Field(pattern=VERSION)
    as_of: date
    files: list[FileEntry] = Field(min_length=1)

    @model_validator(mode='after')
    def unique_files(self):
        keys = [(entry.source_ref, entry.version) for entry in self.files]
        if len(keys) != len(set(keys)):
            raise ValueError('duplicate source version')
        return self


class Limits(FrozenModel):
    max_bytes: int = Field(strict=True, gt=0)
    max_rows: int = Field(strict=True, gt=0)


class Source(FrozenModel):
    kind: str


class Kind(FrozenModel):
    format: str = Field(pattern='^csv$')
    id_key: str
    id_pattern: str
    columns: dict[str, str]
    required: list[str]
    execution_state: list[str]

    @model_validator(mode='after')
    def valid_keys(self):
        keys = set(self.columns.values())
        if not self.columns or not {self.id_key, *self.required, *self.execution_state} <= keys:
            raise ValueError('invalid column keys')
        re.compile(self.id_pattern)
        return self


class SourceRegistry(FrozenModel):
    version: int = Field(strict=True)
    status: str
    limits: Limits
    sources: dict[str, Source]
    kinds: dict[str, Kind]
    forbidden_header_aliases: list[str]
    sensitive_value_patterns: dict[str, str]

    @model_validator(mode='after')
    def valid_patterns(self):
        if any(source.kind not in self.kinds for source in self.sources.values()):
            raise ValueError('unknown kind')
        for pattern in self.sensitive_value_patterns.values():
            re.compile(pattern)
        return self


class ImportStatus(StrEnum):
    ACCEPTED = 'ACCEPTED'
    REJECTED = 'REJECTED'
    QUARANTINED = 'QUARANTINED'


class ErrorCode(StrEnum):
    SOURCE_UNREGISTERED = 'SOURCE_UNREGISTERED'
    KIND_MISMATCH = 'KIND_MISMATCH'
    PATH_OUTSIDE_PACK = 'PATH_OUTSIDE_PACK'
    FILE_MISSING = 'FILE_MISSING'
    FILE_TOO_LARGE = 'FILE_TOO_LARGE'
    ENCODING_INVALID = 'ENCODING_INVALID'
    HEADER_FORBIDDEN = 'HEADER_FORBIDDEN'
    HEADER_UNKNOWN = 'HEADER_UNKNOWN'
    HEADER_MISSING = 'HEADER_MISSING'
    HEADER_DUPLICATE = 'HEADER_DUPLICATE'
    REQUIRED_MISSING = 'REQUIRED_MISSING'
    ID_INVALID = 'ID_INVALID'
    ID_DUPLICATE = 'ID_DUPLICATE'
    EXECUTION_STATE_PRESENT = 'EXECUTION_STATE_PRESENT'
    SENSITIVE_VALUE = 'SENSITIVE_VALUE'


class RowError(FrozenModel):
    row: int | None = None
    code: ErrorCode
    column_key: str | None = None


class ValidationResult(FrozenModel):
    status: ImportStatus
    content_hash: str | None = None
    row_count: int = 0
    errors: list[RowError] = Field(default_factory=list)
    records: list[dict[str, str]] = Field(default_factory=list)


class ImportReport(FrozenModel):
    import_id: str | None
    source_ref: str
    kind: str
    version: str
    status: ImportStatus
    duplicate: bool
    row_count: int
    accepted_count: int
    error_counts: dict[ErrorCode, int]
    errors: list[RowError]


def load_manifest(path: Path) -> Manifest:
    try:
        root = os.path.realpath(os.environ.get('DATAPACK_ROOT', os.getcwd()))
        candidate = os.path.realpath(os.path.join(root, os.fspath(path)))
        if candidate != root and not candidate.startswith(root + os.sep):
            raise ManifestInvalid()
        with open(candidate, 'rb') as manifest_file:
            return Manifest.model_validate_json(manifest_file.read())
    except (OSError, ValueError, ValidationError):
        raise ManifestInvalid() from None


def load_source_registry(path: Path = SOURCES_PATH) -> SourceRegistry:
    try:
        return SourceRegistry.model_validate_json(path.read_bytes())
    except (OSError, ValueError, ValidationError, re.error):
        raise RegistryError() from None


def _normalize(value: str) -> str:
    return unicodedata.normalize('NFC', value).strip()


def validate_file(registry: SourceRegistry, forbidden: frozenset[str],
                  entry: FileEntry, pack_root: Path) -> ValidationResult:
    def failure(code, status=ImportStatus.REJECTED, content_hash=None, row_count=0):
        return ValidationResult(status=status, content_hash=content_hash, row_count=row_count,
                                errors=[RowError(code=code)])

    source = registry.sources.get(entry.source_ref)
    if source is None:
        return failure(ErrorCode.SOURCE_UNREGISTERED, ImportStatus.QUARANTINED)
    if source.kind != entry.kind:
        return failure(ErrorCode.KIND_MISMATCH, ImportStatus.QUARANTINED)
    try:
        relative = Path(unicodedata.normalize('NFC', entry.path))
        root = pack_root.resolve()
        path = (root / relative).resolve()
        if relative.is_absolute() or not path.is_relative_to(root):
            return failure(ErrorCode.PATH_OUTSIDE_PACK)
        if not path.is_file():
            return failure(ErrorCode.FILE_MISSING)
        if path.stat().st_size > registry.limits.max_bytes:
            return failure(ErrorCode.FILE_TOO_LARGE)
        # Bound the read too, in case the file grew since stat().
        with path.open('rb') as file:
            raw = file.read(registry.limits.max_bytes + 1)
    except (OSError, ValueError, RuntimeError):
        return failure(ErrorCode.FILE_MISSING)
    if len(raw) > registry.limits.max_bytes:
        return failure(ErrorCode.FILE_TOO_LARGE)
    content_hash = hashlib.sha256(raw).hexdigest()
    try:
        rows = list(csv.reader(io.StringIO(raw.decode('utf-8-sig'), newline=''), strict=True))
    except (UnicodeError, csv.Error):
        return failure(ErrorCode.ENCODING_INVALID, content_hash=content_hash)
    row_count = max(0, len(rows) - 1)
    if row_count > registry.limits.max_rows:
        return failure(ErrorCode.FILE_TOO_LARGE, content_hash=content_hash, row_count=row_count)
    headers = [_normalize(header) for header in rows[0]] if rows else []
    kind = registry.kinds[entry.kind]
    blocked = {h.lower() for h in forbidden} | {_normalize(h).lower() for h in registry.forbidden_header_aliases}
    errors = [RowError(code=ErrorCode.HEADER_FORBIDDEN) for header in headers if header.lower() in blocked]
    if errors:
        return ValidationResult(status=ImportStatus.QUARANTINED, content_hash=content_hash,
                                row_count=row_count, errors=errors)
    errors.extend(RowError(code=ErrorCode.HEADER_UNKNOWN) for header in headers if header not in kind.columns)
    keys = [kind.columns.get(header) for header in headers]
    errors.extend(RowError(code=ErrorCode.HEADER_MISSING, column_key=key)
                  for key in kind.required if key not in keys)
    seen_headers = set()
    for header in headers:
        if header in seen_headers:
            errors.append(RowError(code=ErrorCode.HEADER_DUPLICATE))
        seen_headers.add(header)
    if errors:
        return ValidationResult(status=ImportStatus.REJECTED, content_hash=content_hash,
                                row_count=row_count, errors=errors)
    if any(len(row) != len(headers) for row in rows[1:]):
        return failure(ErrorCode.ENCODING_INVALID, content_hash=content_hash, row_count=row_count)
    records = []
    seen_ids = set()
    patterns = [re.compile(pattern) for pattern in registry.sensitive_value_patterns.values()]
    for number, row in enumerate(rows[1:], start=2):
        payload = dict(zip(keys, (cell.strip() for cell in row)))
        def error(code, key):
            errors.append(RowError(row=number, code=code, column_key=key))
        for key in kind.required:
            if not payload[key]:
                error(ErrorCode.REQUIRED_MISSING, key)
        record_id = payload[kind.id_key]
        if re.fullmatch(kind.id_pattern, record_id) is None:
            error(ErrorCode.ID_INVALID, kind.id_key)
        if record_id in seen_ids:
            error(ErrorCode.ID_DUPLICATE, kind.id_key)
        seen_ids.add(record_id)
        for key in kind.execution_state:
            if payload.get(key):
                error(ErrorCode.EXECUTION_STATE_PRESENT, key)
        for key, value in payload.items():
            if any(pattern.search(value) for pattern in patterns):
                error(ErrorCode.SENSITIVE_VALUE, key)
        records.append({key: value for key, value in payload.items() if key not in kind.execution_state})
    status = ImportStatus.ACCEPTED
    if errors:
        status = (ImportStatus.QUARANTINED if any(e.code == ErrorCode.SENSITIVE_VALUE for e in errors)
                  else ImportStatus.REJECTED)
    return ValidationResult(status=status, content_hash=content_hash, row_count=row_count,
                            errors=errors, records=records if not errors else [])


def _report(stored: DatapackImport, duplicate: bool) -> ImportReport:
    return ImportReport(import_id=stored.id, source_ref=stored.source_ref, kind=stored.kind,
                        version=stored.version, status=stored.status, duplicate=duplicate,
                        row_count=stored.row_count, accepted_count=stored.accepted_count,
                        error_counts=stored.error_counts, errors=stored.errors)


def import_pack(session: Session, tenant_id: str, actor: str, manifest_path: Path,
                now: datetime) -> list[ImportReport]:
    reports = []
    try:
        if re.fullmatch(IDENTIFIER, tenant_id) is None or re.fullmatch(IDENTIFIER, actor) is None:
            raise ManifestInvalid()
        manifest = load_manifest(manifest_path)
        manifest_root = os.path.realpath(os.environ.get('DATAPACK_ROOT', os.getcwd()))
        manifest_path = Path(os.path.realpath(os.path.join(manifest_root, os.fspath(manifest_path))))
        registry = load_source_registry()
        try:
            classification = json.loads(CLASSIFICATION_PATH.read_text(encoding='utf-8'))
            forbidden = classification['forbidden']
            if not isinstance(forbidden, list) or not all(isinstance(key, str) for key in forbidden):
                raise ValueError('invalid forbidden keys')
        except (OSError, ValueError, KeyError, TypeError):
            raise RegistryError() from None
        for entry in manifest.files:
            result = validate_file(registry, frozenset(forbidden), entry, manifest_path.parent)
            query = select(DatapackImport).where(DatapackImport.tenant_id == tenant_id,
                                                 DatapackImport.source_ref == entry.source_ref,
                                                 DatapackImport.version == entry.version)
            previous = session.scalars(query).all()
            if any(item.status == ImportStatus.ACCEPTED and item.content_hash != result.content_hash
                   for item in previous):
                raise VersionConflict()
            duplicate = next((item for item in previous if result.content_hash is not None
                              and item.content_hash == result.content_hash), None)
            if duplicate is not None:
                reports.append(_report(duplicate, True))
                continue
            stored = DatapackImport(id=str(uuid4()), tenant_id=tenant_id, pack_id=manifest.pack_id,
                                    source_ref=entry.source_ref, kind=entry.kind, version=entry.version,
                                    content_hash=result.content_hash, status=result.status.value,
                                    row_count=result.row_count, accepted_count=len(result.records),
                                    error_counts=dict(Counter(e.code.value for e in result.errors)),
                                    errors=[e.model_dump(mode='json') for e in result.errors],
                                    actor=actor, imported_at=now)
            session.add(stored)
            session.flush()
            id_key = registry.kinds[entry.kind].id_key if result.records else None
            session.add_all([DatapackRecord(id=str(uuid4()), tenant_id=tenant_id, import_id=stored.id,
                                           record_key=record[id_key], payload=record)
                             for record in result.records])
            session.flush()
            reports.append(_report(stored, False))
        session.commit()
    except IntegrityError:
        session.rollback()
        raise VersionConflict() from None
    except Exception:
        session.rollback()
        raise
    for report in reports:
        logger.info('datapack_import %s', json.dumps(report.model_dump(mode='json', include={
            'import_id', 'status', 'row_count', 'accepted_count', 'error_counts'})))
    return reports


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description='Import a registered datapack manifest')
    parser.add_argument('manifest', type=Path)
    parser.add_argument('--tenant', required=True)
    parser.add_argument('--actor', default='operator')
    args = parser.parse_args(argv)
    engine = None
    try:
        engine, sessions = database()
        with sessions() as session:
            reports = import_pack(session, args.tenant, args.actor, args.manifest,
                                  datetime.now().astimezone())
        print(json.dumps([report.model_dump(mode='json') for report in reports]))
        return 0 if all(report.status == ImportStatus.ACCEPTED for report in reports) else 2
    except (ManifestInvalid, VersionConflict, RegistryError, ConfigError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    except Exception:
        # DB/driver exceptions may include statement parameters; never print them.
        print('IMPORT_FAILED', file=sys.stderr)
        return 1
    finally:
        if engine is not None:
            engine.dispose()


if __name__ == '__main__':
    raise SystemExit(main())
