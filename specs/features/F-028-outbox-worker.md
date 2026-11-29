# F-028. Transactional outbox·worker 내구성

## Metadata
- Feature ID: F-028
- GitHub Issue: #44 `[FEAT-028] Transactional outbox·worker 내구성`
- Parent Epic: #24 `[EPIC-03] Workflow & Event Engine`
- Priority: P0
- Milestone: M1 · Core Engine
- Track: Core

## Objective
case·event·outbox·audit의 원자적 저장을 유지하고, outbox worker에 lease·잠금·지수 backoff·DLQ(`dead`)·수신처 idempotency key를 더한다. 재시작·중복·실패에도 mock receipt가 outbox당 하나만 남게 한다.

## Why
PRD 요구 5: case+event+outbox+audit를 원자적으로 만들고 worker가 준비 요청을 처리한다. 저장 성공과 외부 실행 누락 사이의 틈을 막는다(원칙 9). 현행 worker는 `pending → succeeded` 단발 처리뿐이라 crash·실패·동시 처리에 대한 보장이 없다.

## Requirements
- THE SYSTEM SHALL outbox 상태 전이를 계약 §2.6(`pending → processing → succeeded | failed`, `failed → processing`, `failed → dead`, lease 만료 `processing` 재획득)으로만 수행한다.
- THE SYSTEM SHALL 모든 outbox에 유일한 `idempotency_key`를 두고 수신처(mock receipt)에 그대로 전달한다.
- THE SYSTEM SHALL worker의 처리 시각을 주입 가능하게 하여 lease·backoff 판정을 결정론적으로 검증할 수 있게 한다.
- WHILE `ADAPTER_MODE`가 `mock`이 아니면 THE SYSTEM SHALL 실행을 거부한다(fail-closed).
- THE SYSTEM SHALL 실패 사유로 예외 종류만 저장하고 payload·메시지 원문을 저장하지 않는다.

## Acceptance Criteria
- F-028-AC-01: WHEN case/event/outbox/audit 커밋 전에 실패하면 THE SYSTEM SHALL 전부 롤백한다. worker 처리 중 receipt 기록이 실패하면 receipt와 성공 상태를 함께 롤백한다.
- F-028-AC-02: WHEN worker가 재시작·중복 처리되면 THE SYSTEM SHALL idempotency key·잠금·lease·backoff·DLQ로 receipt 중복 0건과 재처리를 보장한다.
- F-028-AC-03: WHEN 정상·거부·중복·실패 경계를 합성 fixture로 검증하면 THE SYSTEM SHALL 예상/실제 결과와 PASS/FAIL/NOT RUN을 기록하고 미검증 결과를 성공으로 표시하지 않는다.

## Do Not Touch
- `.github/`, `.git/`, `compose.yaml`, `apps/frontend/`
- 실제 HR 원본, 실제 외부 시스템, `.env`·비밀값

## Out of Scope
- approval 재확인·`REVOKED` 처리(F-012), worker 상태 전이 audit와 audit 전이 필드(F-043), 실제 adapter(F-045), scheduler(F-029), 장애·복구 평가(F-055)
- `dead` 행 수동 재처리 API·UI
- tenant별 worker 분리(F-022 R3 유지)

## Dependencies
- 선행 Feature·Issue: F-001(#34), F-020(#33) Closed. 0002(F-022) 머지 완료
- 외부 조건: PostgreSQL 잠금 검증은 로컬 Docker 필요. 없으면 NOT RUN

## Verification
| AC | 검증 방법 | 기대 결과 |
|---|---|---|
| F-028-AC-01 | integration(SQLite): 저장 경로 INSERT별 실패 주입, receipt INSERT 실패 주입 | 5개 테이블 0건 / receipt 0, outbox `failed` |
| F-028-AC-02 | integration(SQLite): 재시작·lease 만료·stale worker·backoff·DLQ·수신처 idempotency·migration. PostgreSQL: SKIP LOCKED | receipt 항상 ≤1, 재처리 성공, `dead` 이후 미처리 |
| F-028-AC-03 | `docs/verification.md` 표 | 실행 결과별 PASS/FAIL/NOT RUN, skip은 NOT RUN |

## Open Questions
- Q1: 재시도 한도(5회)·backoff(2초 기준, 300초 상한)·lease(60초)의 업무 근거가 없다. 기술 기본값으로 두고 실연동(F-045) 때 다시 정한다.
- Q2: worker 상태 전이를 audit에 남기는 시점과 형식은 F-043에서 정한다.

## References
- `specs/prd.md` 요구 5, `specs/architecture.md`(worker 절), `specs/adr/0002-outbox-and-approval.md`
- `specs/contracts/domain-contracts.md` §2.6, §4(0003)
- legacy: `LF-011-AC1` → F-028-AC-02, `LF-011-AC2` → F-028-AC-01(`docs/feature-id-map.md`)
