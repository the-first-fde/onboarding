import hashlib
import json
from datetime import datetime, timezone
from enum import StrEnum
from typing import Annotated, Literal
from uuid import uuid4
from zoneinfo import ZoneInfo

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .persistence import CanonicalEvent, SourceEvent, SourceEventAlias, SourceIdentity


class SourceSystem(StrEnum):
    ATS = 'ATS'
    NOTION = 'NOTION'
    MAIL = 'MAIL'
    MOCK = 'MOCK'


class SourceEventType(StrEnum):
    APPLICATION_SUBMITTED = 'APPLICATION_SUBMITTED'
    FINAL_RESULT_NOTIFIED = 'FINAL_RESULT_NOTIFIED'
    OFFER_REPLY_RECEIVED = 'OFFER_REPLY_RECEIVED'


class CanonicalEventStatus(StrEnum):
    NORMALIZED = 'NORMALIZED'
    NEEDS_REVIEW = 'NEEDS_REVIEW'


class ReviewReason(StrEnum):
    IDENTITY_CONFLICT = 'IDENTITY_CONFLICT'
    POSSIBLE_DUPLICATE = 'POSSIBLE_DUPLICATE'
    LINK_MISMATCH = 'LINK_MISMATCH'


OpaqueId = Annotated[str, Field(pattern=r'^[A-Za-z0-9-]{1,80}$')]


class SourceKey(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True, hide_input_in_errors=True)
    source_system: SourceSystem
    source_id: OpaqueId


class SourceObservation(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True, hide_input_in_errors=True)
    schema_version: Literal['1']
    source_system: SourceSystem
    source_event_id: OpaqueId
    event_type: SourceEventType
    subject_source_id: OpaqueId
    channel_ref: OpaqueId | None = None
    occurred_at: AwareDatetime | None = None
    observed_at: AwareDatetime
    source_ref: OpaqueId
    subject_links: tuple[SourceKey, ...] = Field(default=(), max_length=10)
    same_as: tuple[SourceKey, ...] = Field(default=(), max_length=10)

    @model_validator(mode='after')
    def validate_links(self):
        for links in (self.subject_links, self.same_as):
            if len(set(links)) != len(links) or any(k.source_system == self.source_system for k in links):
                raise ValueError('INVALID_LINKS')
        return self


class NormalizationResult(BaseModel):
    model_config = ConfigDict(extra='forbid', frozen=True)
    source_event_id: str
    canonical_event_id: str
    canonical_subject_id: str
    status: CanonicalEventStatus
    review_reason: ReviewReason | None
    duplicate: bool


class SourceEventConflict(Exception):
    def __init__(self):
        super().__init__('SOURCE_EVENT_CONFLICT')


def _id():
    return str(uuid4())


def _now():
    return datetime.now(timezone.utc)


def _find_existing(session, tenant_id, observation, payload_hash):
    row = session.scalar(select(SourceEvent).where(SourceEvent.tenant_id == tenant_id,
        SourceEvent.source_system == observation.source_system, SourceEvent.source_event_id == observation.source_event_id))
    if row is None:
        return None
    if row.payload_hash != payload_hash:
        raise SourceEventConflict()
    event = session.scalar(select(CanonicalEvent).where(CanonicalEvent.tenant_id == tenant_id, CanonicalEvent.id == row.canonical_event_id))
    return _result(row, event, True)


def _result(row, event, duplicate):
    return NormalizationResult(source_event_id=row.id, canonical_event_id=event.id,
        canonical_subject_id=event.canonical_subject_id, status=event.status,
        review_reason=event.review_reason, duplicate=duplicate)


def _resolve_subject(session, tenant_id, observation):
    own = SourceKey(source_system=observation.source_system, source_id=observation.subject_source_id)
    keys = (own, *observation.subject_links)
    mappings = {}
    for key in keys:
        row = session.scalar(select(SourceIdentity).where(SourceIdentity.tenant_id == tenant_id,
            SourceIdentity.source_system == key.source_system, SourceIdentity.source_id == key.source_id))
        if row is not None:
            mappings[key] = row.canonical_id
    ids = set(mappings.values())
    conflict = len(ids) > 1
    canonical_id = (mappings.get(own) or _id()) if conflict else (next(iter(ids)) if ids else _id())
    for key in ((own,) if conflict else keys):
        if key not in mappings:
            session.add(SourceIdentity(id=_id(), tenant_id=tenant_id, source_system=key.source_system,
                source_id=key.source_id, canonical_id=canonical_id, created_at=_now()))
    return canonical_id, conflict


def _lookup_event_id(session, model, tenant_id, key):
    return session.scalar(select(model.canonical_event_id).where(model.tenant_id == tenant_id,
        model.source_system == key.source_system, model.source_event_id == key.source_id))


def _resolve_event(session, tenant_id, observation, canonical_subject_id, identity_conflict):
    occurred_on = observation.occurred_at.astimezone(ZoneInfo('Asia/Seoul')).date() if observation.occurred_at else None
    reason = ReviewReason.IDENTITY_CONFLICT if identity_conflict else None
    event = None
    if not identity_conflict:
        own = SourceKey(source_system=observation.source_system, source_id=observation.source_event_id)
        candidates = set()
        alias_id = _lookup_event_id(session, SourceEventAlias, tenant_id, own)
        if alias_id:
            candidates.add(alias_id)
        for key in observation.same_as:
            for model in (SourceEvent, SourceEventAlias):
                found = _lookup_event_id(session, model, tenant_id, key)
                if found:
                    candidates.add(found)
        if len(candidates) == 1:
            candidate = session.scalar(select(CanonicalEvent).where(CanonicalEvent.tenant_id == tenant_id, CanonicalEvent.id == next(iter(candidates))))
            if candidate and candidate.canonical_subject_id == canonical_subject_id and candidate.event_type == observation.event_type:
                event = candidate
            else:
                reason = ReviewReason.LINK_MISMATCH
        elif candidates:
            reason = ReviewReason.LINK_MISMATCH
        elif occurred_on is not None:
            existing = session.scalar(select(CanonicalEvent.id).join(SourceEvent, SourceEvent.canonical_event_id == CanonicalEvent.id).where(
                CanonicalEvent.tenant_id == tenant_id, SourceEvent.tenant_id == tenant_id,
                CanonicalEvent.canonical_subject_id == canonical_subject_id, CanonicalEvent.event_type == observation.event_type,
                CanonicalEvent.occurred_on == occurred_on, SourceEvent.source_system != observation.source_system).limit(1))
            if existing:
                reason = ReviewReason.POSSIBLE_DUPLICATE
    if event is None:
        event = CanonicalEvent(id=_id(), tenant_id=tenant_id, canonical_subject_id=canonical_subject_id,
            event_type=observation.event_type, occurred_on=occurred_on,
            status=CanonicalEventStatus.NEEDS_REVIEW if reason else CanonicalEventStatus.NORMALIZED,
            review_reason=reason, created_at=_now())
        session.add(event)
    if not identity_conflict:
        for key in observation.same_as:
            if not any(_lookup_event_id(session, model, tenant_id, key) for model in (SourceEvent, SourceEventAlias)):
                session.add(SourceEventAlias(id=_id(), tenant_id=tenant_id, source_system=key.source_system,
                    source_event_id=key.source_id, canonical_event_id=event.id))
    return event


def normalize_observation(session: Session, tenant_id: str, observation: SourceObservation) -> NormalizationResult:
    payload_hash = hashlib.sha256(json.dumps(observation.model_dump(mode='json', exclude={'observed_at'}), sort_keys=True).encode()).hexdigest()
    try:
        existing = _find_existing(session, tenant_id, observation, payload_hash)
        if existing is not None:
            return existing
        subject_id, conflict = _resolve_subject(session, tenant_id, observation)
        event = _resolve_event(session, tenant_id, observation, subject_id, conflict)
        row = SourceEvent(id=_id(), tenant_id=tenant_id, source_system=observation.source_system,
            source_event_id=observation.source_event_id, event_type=observation.event_type,
            subject_source_id=observation.subject_source_id, channel_ref=observation.channel_ref,
            occurred_at=observation.occurred_at, observed_at=observation.observed_at,
            source_ref=observation.source_ref, payload_hash=payload_hash, canonical_event_id=event.id, recorded_at=_now())
        session.add(row)
        session.commit()
        return _result(row, event, False)
    except IntegrityError:
        session.rollback()
        existing = _find_existing(session, tenant_id, observation, payload_hash)
        if existing is not None:
            return existing
        raise
    except Exception:
        session.rollback()
        raise
