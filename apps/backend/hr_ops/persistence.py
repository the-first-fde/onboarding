import os
from datetime import date, datetime, timezone
from sqlalchemy import JSON, String, ForeignKey, UniqueConstraint, DateTime, Date, Integer, Index, create_engine, text
from sqlalchemy.exc import ArgumentError
from .settings import ConfigError, require_database_url
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

class Base(DeclarativeBase):
    pass

class HandoffEvent(Base):
    __tablename__ = "handoff_event"
    tenant_id: Mapped[str] = mapped_column(String(80))
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    payload_hash: Mapped[str] = mapped_column(String(64))
    payload: Mapped[dict] = mapped_column(JSON)

class OnboardingCase(Base):
    __tablename__ = "onboarding_case"
    tenant_id: Mapped[str] = mapped_column(String(80))
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    candidate_id: Mapped[str] = mapped_column(String(80), unique=True)
    employee_id: Mapped[str] = mapped_column(String(80), unique=True)
    event_id: Mapped[str] = mapped_column(ForeignKey("handoff_event.id"), unique=True)

class TaskInstance(Base):
    __tablename__ = "task_instance"
    __table_args__ = (UniqueConstraint("case_id", "template_id", "policy_version"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(80))
    case_id: Mapped[str] = mapped_column(ForeignKey("onboarding_case.id"))
    template_id: Mapped[str] = mapped_column(String(80))
    policy_version: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(20))
    due_on: Mapped[date | None] = mapped_column(Date)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_reason: Mapped[str | None] = mapped_column(String(40))
    hold_from_status: Mapped[str | None] = mapped_column(String(20))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

class Outbox(Base):
    __tablename__ = "outbox"
    __table_args__ = (Index("ix_outbox_status_next_attempt_at", "status", "next_attempt_at"),)
    tenant_id: Mapped[str] = mapped_column(String(80))
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("onboarding_case.id"))
    action_type: Mapped[str] = mapped_column(String(80))
    idempotency_key: Mapped[str] = mapped_column(String(200), unique=True)
    approval_id: Mapped[str | None] = mapped_column(String(36))
    status: Mapped[str] = mapped_column(String(20), default="pending")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

class MockReceipt(Base):
    __tablename__ = "mock_receipt"
    outbox_id: Mapped[str] = mapped_column(ForeignKey("outbox.id"), primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(200), unique=True)
    result: Mapped[str] = mapped_column(String(100), default="mock-recorded-no-external-write")

class AuditRecord(Base):
    __tablename__ = "audit_record"
    tenant_id: Mapped[str] = mapped_column(String(80))
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("onboarding_case.id"))
    actor: Mapped[str] = mapped_column(String(80))
    actor_role: Mapped[str] = mapped_column(String(20))
    payload_hash: Mapped[str] = mapped_column(String(64))
    from_status: Mapped[str | None] = mapped_column(String(20))
    to_status: Mapped[str | None] = mapped_column(String(20))
    policy_version: Mapped[str | None] = mapped_column(String(80))
    target_type: Mapped[str | None] = mapped_column(String(40))
    target_id: Mapped[str | None] = mapped_column(String(36))
    recorded_at: Mapped[str] = mapped_column(String(40), default=lambda: datetime.now(timezone.utc).isoformat())

class CaseAccess(Base):
    __tablename__ = "case_access"
    __table_args__ = (UniqueConstraint("case_id", "subject_id", "role"),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(80))
    case_id: Mapped[str] = mapped_column(ForeignKey("onboarding_case.id"))
    subject_id: Mapped[str] = mapped_column(String(80))
    role: Mapped[str] = mapped_column(String(20))

def database(url: str | None = None):
    target = url if url is not None else require_database_url(os.environ)
    options = {"connect_args": {"check_same_thread": False}} if target.startswith("sqlite") else {}
    try:
        engine = create_engine(target, **options)
    except ArgumentError:
        raise ConfigError("invalid DATABASE_URL") from None
    return engine, sessionmaker(engine, expire_on_commit=False)

class DatapackImport(Base):
    __tablename__ = 'datapack_import'
    __table_args__ = (
        UniqueConstraint('tenant_id', 'source_ref', 'version', 'content_hash', name='uq_datapack_import_content'),
        Index('uq_datapack_import_accepted', 'tenant_id', 'source_ref', 'version', unique=True,
              sqlite_where=text("status = 'ACCEPTED'"),
              postgresql_where=text("status = 'ACCEPTED'")),
    )
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(80))
    pack_id: Mapped[str] = mapped_column(String(80))
    source_ref: Mapped[str] = mapped_column(String(80))
    kind: Mapped[str] = mapped_column(String(80))
    version: Mapped[str] = mapped_column(String(40))
    content_hash: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20))
    row_count: Mapped[int] = mapped_column(Integer)
    accepted_count: Mapped[int] = mapped_column(Integer)
    error_counts: Mapped[dict] = mapped_column(JSON)
    errors: Mapped[list] = mapped_column(JSON)
    actor: Mapped[str] = mapped_column(String(80))
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

class DatapackRecord(Base):
    __tablename__ = 'datapack_record'
    __table_args__ = (UniqueConstraint('import_id', 'record_key', name='uq_datapack_record_key'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(80))
    import_id: Mapped[str] = mapped_column(ForeignKey('datapack_import.id'))
    record_key: Mapped[str] = mapped_column(String(80))
    payload: Mapped[dict] = mapped_column(JSON)

class SourceIdentity(Base):
    __tablename__ = 'source_identity'
    __table_args__ = (UniqueConstraint('tenant_id', 'source_system', 'source_id', name='uq_source_identity_key'),
                      Index('ix_source_identity_tenant_id_canonical_id', 'tenant_id', 'canonical_id'))
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(80))
    source_system: Mapped[str] = mapped_column(String(20))
    source_id: Mapped[str] = mapped_column(String(80))
    canonical_id: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

class CanonicalEvent(Base):
    __tablename__ = 'canonical_event'
    __table_args__ = (Index('ix_canonical_event_subject_type_date', 'tenant_id', 'canonical_subject_id', 'event_type', 'occurred_on'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(80))
    canonical_subject_id: Mapped[str] = mapped_column(String(36))
    event_type: Mapped[str] = mapped_column(String(40))
    occurred_on: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20))
    review_reason: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

class SourceEvent(Base):
    __tablename__ = 'source_event'
    __table_args__ = (UniqueConstraint('tenant_id', 'source_system', 'source_event_id', name='uq_source_event_key'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(80))
    source_system: Mapped[str] = mapped_column(String(20))
    source_event_id: Mapped[str] = mapped_column(String(80))
    event_type: Mapped[str] = mapped_column(String(40))
    subject_source_id: Mapped[str] = mapped_column(String(80))
    channel_ref: Mapped[str | None] = mapped_column(String(80))
    occurred_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    source_ref: Mapped[str] = mapped_column(String(80))
    payload_hash: Mapped[str] = mapped_column(String(64))
    canonical_event_id: Mapped[str] = mapped_column(ForeignKey('canonical_event.id'))
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))

class SourceEventAlias(Base):
    __tablename__ = 'source_event_alias'
    __table_args__ = (UniqueConstraint('tenant_id', 'source_system', 'source_event_id', name='uq_source_event_alias_key'),)
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(80))
    source_system: Mapped[str] = mapped_column(String(20))
    source_event_id: Mapped[str] = mapped_column(String(80))
    canonical_event_id: Mapped[str] = mapped_column(ForeignKey('canonical_event.id'))
