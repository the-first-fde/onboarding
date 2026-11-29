import os
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from sqlalchemy import select, update, or_, and_
from .persistence import database, Outbox, MockReceipt

MAX_ATTEMPTS = 5
LEASE_SECONDS = 60
BACKOFF_BASE_SECONDS = 2
BACKOFF_CAP_SECONDS = 300

@dataclass(frozen=True)
class Claim:
    outbox_id: str
    idempotency_key: str
    attempts: int

def backoff_seconds(attempts: int) -> int:
    return min(BACKOFF_CAP_SECONDS, BACKOFF_BASE_SECONDS * 2 ** (attempts - 1))

def claim(factory, now: datetime, limit: int) -> list[Claim]:
    with factory.begin() as session:
        rows = session.scalars(select(Outbox).where(or_(
            and_(Outbox.status.in_(["pending", "failed"]), or_(Outbox.next_attempt_at.is_(None), Outbox.next_attempt_at <= now)),
            and_(Outbox.status == "processing", Outbox.lease_until < now),
        )).order_by(Outbox.created_at, Outbox.id).limit(limit).with_for_update(skip_locked=True)).all()
        result = []
        for item in rows:
            if item.status == "processing" and item.attempts >= MAX_ATTEMPTS:
                item.status = "dead"
                item.last_error = "LeaseExpired"
                item.lease_until = None
                continue
            item.status = "processing"
            item.attempts += 1
            item.lease_until = now + timedelta(seconds=LEASE_SECONDS)
            result.append(Claim(item.id, item.idempotency_key, item.attempts))
        return result

def deliver_mock(session, item: Claim) -> None:
    if session.scalar(select(MockReceipt).where(MockReceipt.idempotency_key == item.idempotency_key)) is None:
        session.add(MockReceipt(outbox_id=item.outbox_id, idempotency_key=item.idempotency_key))

def complete(factory, item: Claim, now: datetime) -> bool:
    with factory.begin() as session:
        deliver_mock(session, item)
        session.flush()
        result = session.execute(update(Outbox).where(Outbox.id == item.outbox_id, Outbox.status == "processing", Outbox.attempts == item.attempts).values(status="succeeded", lease_until=None))
        if result.rowcount == 0:
            session.rollback()
            return False
    return True

def fail(factory, item: Claim, now: datetime, error_code: str) -> None:
    values = {"status": "dead" if item.attempts >= MAX_ATTEMPTS else "failed", "lease_until": None, "last_error": error_code}
    values["next_attempt_at"] = None if item.attempts >= MAX_ATTEMPTS else now + timedelta(seconds=backoff_seconds(item.attempts))
    with factory.begin() as session:
        session.execute(update(Outbox).where(Outbox.id == item.outbox_id, Outbox.status == "processing", Outbox.attempts == item.attempts).values(**values))

def tick(factory, mode: str = "mock", *, now: datetime | None = None, limit: int = 100) -> int:
    if mode != "mock":
        raise RuntimeError("real adapters are not implemented")
    now = now or datetime.now(timezone.utc)
    count = 0
    for item in claim(factory, now, limit):
        try:
            count += complete(factory, item, now)
        except Exception as exc:
            fail(factory, item, now, type(exc).__name__)
    return count

if __name__ == "__main__":
    from sqlalchemy.exc import DBAPIError

    from .settings import ConfigError

    try:
        engine, factory = database()
    except ConfigError as exc:
        print(str(exc), file=sys.stderr)
        sys.exit(1)
    while True:
        try:
            processed = tick(factory, os.getenv("ADAPTER_MODE", "mock"))
        except DBAPIError:
            print("worker failed: database unavailable or schema not initialized; run alembic upgrade head", file=sys.stderr)
            sys.exit(1)
        print(f"worker processed={processed}", flush=True)
        if "--loop" not in sys.argv:
            break
        time.sleep(2)
